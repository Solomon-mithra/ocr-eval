"""Build GitHub Pages from the three published runs without contacting Ollama."""

import json
from pathlib import Path

from ocr_eval.benchmark import CORE, replay
from ocr_eval.report import render
from ocr_eval.review import read_reviews

OFFICE = Path("benchmarks/office/manifest.json")
REPORTS = {
    "Office · Windows": ("", "windows-office", OFFICE),
    "Mac controls": ("controls/", "m1", CORE),
    "Qwen retry": ("repetition/", "windows-repetition", OFFICE),
}


def build(destination: Path) -> None:
    for route, example, manifest in REPORTS.values():
        source = Path("examples") / example
        run, suite = replay(source / "run.json", manifest)
        reviews = read_reviews(source / "reviews.json", run)
        root = "../" if route else ""
        links = {
            title: "./" if other == route else root + other
            for title, (other, _, _) in REPORTS.items()
        }
        links["GitHub ↗"] = "https://github.com/Solomon-mithra/ocr-eval"
        scores = render(run, suite, destination / route, reviews, navigation=links)
        expected = json.loads((source / "scores.json").read_text(encoding="utf-8"))
        if scores != expected:
            raise ValueError(f"Replayed scores differ from {source}/scores.json")


if __name__ == "__main__":
    build(Path("dist/site"))
