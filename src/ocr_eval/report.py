"""Rebuild the scores and offline inspection view from the original responses."""

import base64
import json
from html import escape
from pathlib import Path
from statistics import mean, median

from rapidfuzz.distance import Levenshtein

from .benchmark import save
from .metrics import normalize, score, text_only
from .review import candidate

ASSETS = Path(__file__).with_name("assets")


def embed(path: Path, media_type: str) -> str:
    return f"data:{media_type};base64," + base64.b64encode(path.read_bytes()).decode()


def evaluate(
    run: dict, suite: dict, reviews: dict | None = None, *, strip_markup: bool = False
) -> dict:
    rows, summary = [], {}
    for raw in run["rows"]:
        page = suite[raw["case"]]
        row = {"case": raw["case"], "model": raw["model"]}
        if "error" in raw:
            row["error"] = raw["error"]
        else:
            prediction = text_only(raw["text"]) if strip_markup else raw["text"]
            row.update(score(page["reference"], prediction, page["fields"]))
            row["seconds"] = raw["seconds"]
            row["truncated"] = raw.get("reason") == "length"
            if reviews:
                row["review"] = reviews["items"][candidate(run, raw)]
        rows.append(row)

    for name in run["models"]:
        valid = [r for r in rows if r["model"] == name and "error" not in r]
        info = {"succeeded": len(valid), "failed": len(suite) - len(valid)}
        summary[name] = info
        # Failed requests earn no hits. Keep the same field and page denominators.
        info.update(
            fields=sum(sum(r["fields"].values()) for r in valid),
            field_count=sum(len(p["fields"]) for p in suite.values()),
            exact=sum(r["exact"] for r in valid),
            truncated=sum(r["truncated"] for r in valid),
        )
        # Do not compare error rates or latency on a subset of easier pages.
        if not info["failed"]:
            for key in ["cer", "wer", "precision", "recall"]:
                info[key] = mean(r[key] for r in valid)
            info["median_seconds"] = median(r["seconds"] for r in valid)
        if reviews:
            info["verdicts"] = {
                label: sum(r["review"]["verdict"] == label for r in valid)
                for label in ("complete", "minor", "major")
            }
    return {
        "reviewer": reviews["reviewer"] if reviews else None,
        "summary": summary,
        "rows": rows,
    }


def difference(reference: str, text: str) -> list:
    """Return aligned runs of unchanged, missing and inserted characters."""
    a, b = normalize(reference), normalize(text)
    spans = []
    for op, i, j, k, m in Levenshtein.opcodes(a, b):
        if op == "equal":
            spans.append(["same", a[i:j]])
        else:
            if i != j:
                spans.append(["missing", a[i:j]])
            if k != m:
                spans.append(["added", b[k:m]])
    return spans


def render(
    run: dict,
    suite: dict,
    out: Path,
    reviews: dict | None = None,
    *,
    navigation: dict[str, str] | None = None,
    heading: str = "OCR model comparison",
    description: str = "Compare document transcriptions with the reference text, field by field and page by page.",
) -> dict:
    """Embed images offline or write separate PNGs for linked web reports."""
    scores = evaluate(run, suite, reviews)

    def with_diffs(results: dict, strip_markup: bool) -> list:
        rows = []
        for raw, stats in zip(run["rows"], results["rows"], strict=True):
            row = {**raw, **stats}
            if "error" not in row:
                prediction = text_only(raw["text"]) if strip_markup else raw["text"]
                row["diff"] = difference(suite[row["case"]]["reference"], prediction)
            rows.append(row)
        return rows

    out.mkdir(parents=True, exist_ok=True)
    if navigation:
        (out / "images").mkdir(exist_ok=True)
    pages = []
    for page in suite.values():
        if navigation:
            src = f"images/{page['id']}.png"
            (out / src).write_bytes(page["png"])
        else:
            src = "data:image/png;base64," + base64.b64encode(page["png"]).decode(
                "ascii"
            )
        pages.append({**page, "png": src})
    payload = {**run, **scores, "cases": pages, "rows": with_diffs(scores, False)}
    payload.pop("environment", None)
    payload["navigation"] = navigation
    payload["logos"] = {
        logo.stem: embed(logo, "image/svg+xml") for logo in sorted(ASSETS.glob("*.svg"))
    }
    if any(
        "text" in row and normalize(row["text"]) != normalize(text_only(row["text"]))
        for row in run["rows"]
    ):
        plain = evaluate(run, suite, reviews, strip_markup=True)
        scores["text_only"] = plain
        payload["text_only"] = {**plain, "rows": with_diffs(plain, True)}
    encoded = json.dumps(payload, ensure_ascii=False).replace("<", r"\u003c")
    template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    licenses = "\n".join(
        path.read_text(encoding="utf-8") for path in sorted(ASSETS.glob("*.txt"))
    )
    report = out / ("index.html" if navigation else "report.html")
    report.write_text(
        template.replace("{{TITLE}}", escape(heading))
        .replace("{{DESCRIPTION}}", escape(description))
        .replace("{{FONT}}", embed(ASSETS / "geist-latin.woff2", "font/woff2"))
        .replace("{{LICENSES}}", escape(licenses))
        .replace("{{DATA}}", encoded),
        encoding="utf-8",
    )
    save(out / "scores.json", scores)
    for name, s in scores["summary"].items():
        if s["failed"]:
            print(f"{name}   incomplete ({s['failed']} failed)")
        else:
            print(
                f"{name}   CER {s['cer']:.2%}   WER {s['wer']:.2%}   "
                f"fields {s['fields']}/{s['field_count']}   exact {s['exact']}/{len(suite)}   "
                f"median {s['median_seconds']:.1f}s"
            )
    print(report)
    return scores
