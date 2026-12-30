"""Build GitHub Pages from the three published runs without contacting Ollama."""

import json
from pathlib import Path

from ocr_eval.benchmark import CORE, replay
from ocr_eval.report import render
from ocr_eval.review import read_reviews

OFFICE = Path("benchmarks/office/manifest.json")
REPORTS = {
    "Office documents": (
        "",
        "windows-office",
        OFFICE,
        "OCR accuracy on real documents",
        "Compare how accurately models read amounts, dates and fine print on receipts, bank statements and contracts.",
    ),
    "Synthetic pages": (
        "controls/",
        "m1",
        CORE,
        "OCR accuracy on synthetic pages",
        "Compare how models handle faded print, rotated labels and multi-column layouts on eight controlled examples.",
    ),
    "Qwen retest": (
        "repetition/",
        "windows-repetition",
        OFFICE,
        "Qwen3-VL repetition test",
        "A higher repetition penalty stopped Qwen3-VL from inventing line numbers on the consent decree. The purchase order still failed.",
    ),
}


def build(destination: Path) -> None:
    for route, example, manifest, heading, description in REPORTS.values():
        source = Path("examples") / example
        run, suite = replay(source / "run.json", manifest)
        reviews = read_reviews(source / "reviews.json", run)
        root = "../" if route else ""
        links = {
            title: "./" if other == route else root + other
            for title, (other, *_) in REPORTS.items()
        }
        scores = render(
            run,
            suite,
            destination / route,
            reviews,
            navigation=links,
            heading=heading,
            description=description,
        )
        expected = json.loads((source / "scores.json").read_text(encoding="utf-8"))
        if scores != expected:
            raise ValueError(f"Replayed scores differ from {source}/scores.json")


if __name__ == "__main__":
    build(Path("dist/site"))
