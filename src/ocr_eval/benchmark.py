"""Validate a suite, freeze its inputs and collect repeatable run records."""

import json
import re
from datetime import UTC, datetime
from hashlib import sha256
from http.client import HTTPException
from pathlib import Path

from .metrics import score
from .ollama import Ollama

CORE = Path("benchmarks/core/manifest.json")


def digest(value: object) -> str:
    return sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def save(path: Path, value: object) -> None:
    temp = path.with_suffix(".tmp")
    temp.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temp.replace(path)


def load_suite(manifest: Path, selected: list[str] | None = None) -> dict:
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(entries, list) or not entries:
        raise ValueError("Expected a nonempty array of cases")
    suite = {}
    for p in entries:
        keys = ("id", "title", "challenge", "reference", "image")
        if not isinstance(p, dict) or not all(
            isinstance(p.get(k), str) and p[k].strip() for k in keys
        ):
            raise ValueError(f"Each page needs nonempty strings for {', '.join(keys)}")
        slug = p["id"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", slug) or slug in suite:
            raise ValueError(f"Invalid or duplicate case id {slug!r}")
        fields = p.get("fields")
        if (
            not isinstance(fields, dict)
            or not fields
            or not all(key.strip() and isinstance(v, str) for key, v in fields.items())
        ):
            raise ValueError(f"Expected named text fields for {slug}")
        score(p["reference"], p["reference"], fields)
        path = (manifest.parent / p["image"]).resolve()
        if not path.is_relative_to(manifest.parent.resolve()):
            raise ValueError(f"Image for {slug} is outside the suite")
        image = path.read_bytes()
        if not image.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError(f"Expected a PNG image for {slug}")
        suite[slug] = {**p, "sha256": sha256(image).hexdigest(), "png": image}
    if selected:
        unknown = set(selected) - suite.keys()
        if unknown:
            raise ValueError(f"Unknown cases {sorted(unknown)}")
        suite = {k: v for k, v in suite.items() if k in selected}
    return suite


def fingerprints(suite: dict) -> dict:
    return {
        k: digest({key: v for key, v in p.items() if key != "png"})
        for k, p in suite.items()
    }


def collect(client: Ollama, models: list[str], suite: dict, out: Path) -> dict:
    """Checkpoint each attempt. A transport failure is never a zero-error page."""
    run = {
        "schema": 1,
        "started": datetime.now(UTC).isoformat(timespec="seconds"),
        "ollama": client.request("version")["version"],
        "options": client.options,
        "models": client.inventory(models),
        "cases": fingerprints(suite),
        "rows": [],
    }
    out.mkdir(parents=True, exist_ok=False)
    save(out / "run.json", run)
    return _collect_remaining(client, run, suite, out / "run.json")


def resume(
    client: Ollama, path: Path, manifest: Path, *, retry_errors: bool = False
) -> tuple[dict, dict]:
    """Continue an interrupted run only with matching data and inference settings."""
    run, suite = replay(path, manifest, allow_partial=True)
    failures = [row for row in run["rows"] if "error" in row] if retry_errors else []
    if not failures and len(run["rows"]) == len(run["models"]) * len(suite):
        raise ValueError("This run already has every result")
    if (
        run["options"] != client.options
        or run["ollama"] != client.request("version")["version"]
        or run["models"] != client.inventory(list(run["models"]))
    ):
        raise ValueError("Ollama version, model, prompt or inference settings changed")
    run.setdefault("resumptions", []).append(
        {
            "started": datetime.now(UTC).isoformat(timespec="seconds"),
            "after_rows": len(run["rows"]),
        }
    )
    if failures:
        run.setdefault("previous_failures", []).extend(failures)
        run["rows"] = [r for r in run["rows"] if "error" not in r]
    return _collect_remaining(client, run, suite, path), suite


def _collect_remaining(client: Ollama, run: dict, suite: dict, path: Path) -> dict:
    recorded = {(r["model"], r["case"]) for r in run["rows"]}
    for model, profile in run["models"].items():
        for slug, page in suite.items():
            if (model, slug) in recorded:
                continue
            print(f"{model} / {slug}", end="   ", flush=True)
            row = {"model": model, "case": slug}
            try:
                row.update(client.transcribe(model, profile["prompt"], page["png"]))
                print(f"{row['seconds']:.1f}s   {row['reason']}", flush=True)
            except (OSError, ValueError, HTTPException) as exc:
                row["error"] = str(exc) or type(exc).__name__
                print(f"Failed   {row['error']}", flush=True)
            run["rows"].append(row)
            save(path, run)
    return run


def replay(
    path: Path, manifest: Path, *, allow_partial: bool = False
) -> tuple[dict, dict]:
    run = json.loads(path.read_text(encoding="utf-8"))
    if run["schema"] != 1:
        raise ValueError("Unsupported run schema")
    suite = load_suite(manifest, list(run["cases"]))
    if fingerprints(suite) != run["cases"]:
        raise ValueError("Image or reference data has changed since inference")
    expected = {(model, slug) for model in run["models"] for slug in suite}
    found = {(row["model"], row["case"]) for row in run["rows"]}
    if (
        not expected
        or not found <= expected
        or len(found) != len(run["rows"])
        or (not allow_partial and expected != found)
    ):
        raise ValueError("Run includes duplicate, missing or unexpected predictions")
    return run, suite
