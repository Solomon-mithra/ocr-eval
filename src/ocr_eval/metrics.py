"""Text and field metrics for a single OCR prediction."""

import re
import unicodedata
from collections import Counter

from rapidfuzz.distance import Levenshtein


def normalize(text: str) -> str:
    """Apply NFC and collapse whitespace while preserving case and markup."""
    return " ".join(unicodedata.normalize("NFC", text).split())


def _field_pattern(value: str) -> re.Pattern[str]:
    # [^\W_] matches Unicode letters and numbers, excluding underscores.
    left = r"(?<![^\W_])" if value[0].isalnum() else ""
    right = r"(?![^\W_])" if value[-1].isalnum() else ""
    # Keep signs and digit groups attached to their number.
    if value[0].isdecimal():
        left += r"(?<![-+−])(?<!\d[.,])"
    if value[-1].isdecimal():
        right += r"(?![.,]\d)"
    return re.compile(left + re.escape(value) + right)


def score(reference: str, prediction: str, fields: dict[str, str]) -> dict:
    """Compute unrounded error rates, token overlap, and literal field matches."""
    reference = normalize(reference)
    prediction = normalize(prediction)
    if not reference:
        raise ValueError("The reference cannot be empty")

    matches = {}
    for label, raw_value in fields.items():
        value = normalize(raw_value)
        if not value:
            raise ValueError(f"Field {label!r} cannot be empty")
        pattern = _field_pattern(value)
        if not pattern.search(reference):
            raise ValueError(f"Field {label!r} does not match the reference")
        matches[label] = bool(pattern.search(prediction))

    expected = reference.split()
    actual = prediction.split()
    overlap = (Counter(expected) & Counter(actual)).total()
    return {
        "cer": Levenshtein.distance(reference, prediction) / len(reference),
        "wer": Levenshtein.distance(expected, actual) / len(expected),
        "precision": overlap / len(actual) if actual else 0.0,
        "recall": overlap / len(expected),
        "exact": reference == prediction,
        "fields": matches,
    }


def text_only(text: str) -> str:
    """Remove common table and emphasis syntax for a secondary comparison.

    Never infer missing characters or correct a value. Keep the strict score and
    the original text alongside this view. Do not treat untrusted output as HTML.
    """
    if re.search(r"<table\b", text, re.IGNORECASE) and re.search(
        r"</table>", text, re.IGNORECASE
    ):
        text = re.sub(r"</tr\s*>", "\n", text, flags=re.IGNORECASE)
        text = re.sub(
            r"</?(?:table|tr|td|th|tbody|thead|tfoot)\b[^>]*>",
            " ",
            text,
            flags=re.IGNORECASE,
        )
    # Only recognize Markdown table rows next to a real alignment row.
    lines = text.splitlines()
    for i, line in enumerate(lines):
        cells = line.strip().strip("|").split("|")
        if len(cells) < 2 or not all(
            re.fullmatch(r"\s*:?-{3,}:?\s*", x) for x in cells
        ):
            continue
        lines[i] = ""
        for j in [i - 1, *range(i + 1, len(lines))]:
            if j < 0 or "|" not in lines[j]:
                break
            lines[j] = lines[j].replace("|", " ")
    # Preserve printed asterisks around a spaced message such as ** VOID **.
    return re.sub(r"\*\*(\S(?:[^*\n]*?\S)?)\*\*", r"\1", "\n".join(lines))
