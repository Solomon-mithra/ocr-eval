import json
from pathlib import Path

import pytest

from ocr_eval.benchmark import CORE, collect, load_suite, replay, resume, save
from ocr_eval.metrics import normalize, text_only
from ocr_eval.ollama import Ollama
from ocr_eval.report import evaluate, render
from ocr_eval.review import packet, read_reviews


class Stub(Ollama):
    def __init__(self, *responses):
        super().__init__("http://127.0.0.1:11434", 1)
        self.responses = iter(responses)
        self.images = []

    def request(self, path, payload=None):
        if path == "version":
            return {"version": "test"}
        if path == "tags":
            return {
                "models": [
                    {
                        "name": "test:latest",
                        "digest": "abc",
                        "size": 1,
                        "details": {
                            "quantization_level": "F16",
                            "parameter_size": "1.0B",
                        },
                    }
                ]
            }
        assert path == "chat"
        self.images.extend(payload["messages"][0]["images"])
        reply = next(self.responses)
        if isinstance(reply, BaseException):
            raise reply
        return {"done": True, "message": {"content": reply}, "done_reason": "stop"}


def test_suite_references():
    for path in Path("benchmarks").glob("*/manifest.json"):
        suite = load_suite(path)
        assert suite
        for page in suite.values():
            assert all(
                normalize(page["reference"]).count(normalize(v)) == 1
                for v in page["fields"].values()
            )


def test_resume_only_missing_and_check_settings(tmp_path):
    out = tmp_path / "run"
    path = out / "run.json"
    suite = load_suite(CORE, ["invoice", "menu"])
    with pytest.raises(KeyboardInterrupt):
        collect(Stub("kept", KeyboardInterrupt()), ["test"], suite, out)
    with pytest.raises(ValueError, match="missing"):
        replay(path, CORE)
    other = Stub()
    other.options["seed"] += 1
    with pytest.raises(ValueError, match="changed"):
        resume(other, path, CORE)
    client = Stub("new")
    result, _ = resume(client, path, CORE)
    assert len(client.images) == 1
    assert [r["text"] for r in result["rows"]] == ["kept", "new"]
    with pytest.raises(ValueError, match="every result"):
        resume(client, path, CORE)


def test_retry_keeps_errors_and_skips_existing_outputs(tmp_path):
    out = tmp_path / "run"
    path = out / "run.json"
    suite = load_suite(CORE, ["notice", "invoice"])
    first = collect(Stub("original", ValueError("aborted")), ["test"], suite, out)
    summary = evaluate(first, suite)["summary"]["test:latest"]
    assert summary["failed"] == 1 and "cer" not in summary
    retry = Stub("retry")
    run, _ = resume(retry, path, CORE, retry_errors=True)
    assert run["previous_failures"] == [first["rows"][1]]
    assert run["rows"][0] == first["rows"][0]
    assert len(retry.images) == 1
    assert run["rows"][1]["text"] == "retry"
    assert replay(path, CORE)[0] == run


def test_report_and_review_are_offline_and_bound_to_inputs(tmp_path):
    out = tmp_path / "run"
    suite = load_suite(CORE, ["notice"])
    malicious = "</script><script>throw 1</script>"
    run = collect(Stub(malicious), ["test"], suite, out)
    blind = tmp_path / "blind"
    packet(run, suite, blind)
    assert "test:latest" not in (blind / "cases.json").read_text()
    review_file = blind / "reviews.json"
    reviews = json.loads(review_file.read_text())
    reviews["reviewer"] = "Reviewer"
    for item in reviews["items"].values():
        item.update(verdict="major", note="No page text.")
    save(review_file, reviews)
    render(run, suite, out, read_reviews(review_file, run))
    assert malicious not in (out / "report.html").read_text()
    run["rows"][0]["text"] = "different"
    with pytest.raises(ValueError, match="Review IDs"):
        read_reviews(review_file, run)
    run["cases"]["notice"] = "changed"
    save(out / "run.json", run)
    with pytest.raises(ValueError, match="changed"):
        replay(out / "run.json", CORE)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "<table><tr><td>Fee</td><td></td><td>-120.18</td></tr></table>",
            "Fee -120.18",
        ),
        ("| Item | Cost |\n| --- | :---: |\n| A | 8.15 |", "Item Cost A 8.15"),
        ("**Name** 100.50", "Name 100.50"),
        (
            "** VOIDED ENTRY **\n** VOIDED ENTRY **",
            "** VOIDED ENTRY ** ** VOIDED ENTRY **",
        ),
        ("X | Y +1.4%", "X | Y +1.4%"),
    ],
)
def test_text_only_leaves_printed_values(text, expected):
    assert normalize(text_only(text)) == expected


def test_web_report_separates_page_copy_from_run_metadata(tmp_path):
    out = tmp_path / "site"
    suite = load_suite(CORE, ["notice"])
    run = collect(Stub("example"), ["test"], suite, tmp_path / "run")
    run["environment"] = "Private machine name"
    scores = render(
        run,
        suite,
        out,
        navigation={"Documents": "./"},
        heading="Documents & forms",
        description='Read "invoice" totals.',
    )
    report = (out / "index.html").read_text()
    assert run["environment"] not in report
    assert '<h1 id="headline">Documents &amp; forms</h1>' in report
    assert 'content="Read &quot;invoice&quot; totals."' in report
    assert "data:font/woff2;base64," in report
    assert "data:image/svg+xml;base64," in report
    assert scores == evaluate(run, suite)
    assert (out / "images/notice.png").read_bytes() == suite["notice"]["png"]
