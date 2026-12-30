import pytest

from ocr_eval.metrics import normalize, score


def test_normalize_preserves_case_punctuation_markup_and_compatibility_characters():
    assert normalize("\t <b>Cafe\u0301</b>!\n\u00a0  ① ") == "<b>Café</b>! ①"


def test_normalization_applies_to_text_and_fields():
    assert score("Café au lait", "Cafe\u0301\tau\nlait", {"drink": "  Café  au "}) == {
        "cer": 0,
        "wer": 0,
        "precision": 1,
        "recall": 1,
        "exact": True,
        "fields": {"drink": True},
    }


def test_edit_rates_use_reference_lengths_and_include_spaces():
    result = score("one two", "one too", {})
    assert result["cer"] == 1 / 7
    assert result["wer"] == 1 / 2
    assert result["exact"] is False
    assert result["fields"] == {}


def test_insertions_can_push_error_rates_above_one():
    result = score("a", "a b c", {})
    assert result["cer"] == 4
    assert result["wer"] == 2


def test_token_overlap_counts_each_occurrence_at_most_once():
    result = score("red red blue", "blue red blue green", {})
    assert result["precision"] == 2 / 4
    assert result["recall"] == 2 / 3
    assert result["wer"] == 2 / 3


def test_reordered_words_keep_token_overlap_but_change_word_error_rate():
    result = score("red blue", "blue red", {})
    assert result["precision"] == result["recall"] == 1
    assert result["wer"] == 1


def test_empty_prediction():
    assert score("Total 1.00", " \n ", {"total": "1.00"}) == {
        "cer": 1,
        "wer": 1,
        "precision": 0,
        "recall": 0,
        "exact": False,
        "fields": {"total": False},
    }


@pytest.mark.parametrize(
    ("value", "amount"),
    [
        ("1.00", "-1.00"),
        ("1.00", "−1.00"),
        ("1.00", "+1.00"),
        ("1.00", "11.00"),
        ("1.00", "1.001"),
        ("123", "2,123"),
        ("123", "123.45"),
    ],
)
def test_amount_must_match_the_whole_number(value, amount):
    assert score(value, amount, {"amount": value})["fields"] == {"amount": False}


def test_field_matches_are_literal_case_sensitive_and_independent():
    result = score(
        "AB.42 C+1 1.00",
        "ABX42 ab.42 BΛAB.42 AB.423 (C+1), Total:1.00.",
        {"code": "AB.42", "item": "C+1", "total": "1.00"},
    )
    assert result["fields"] == {"code": False, "item": True, "total": True}


def test_invalid_reference_and_fields_raise_instead_of_skewing_results():
    with pytest.raises(ValueError, match="reference"):
        score(" \t", "anything", {})
    with pytest.raises(ValueError, match="customer"):
        score("Acme", "Acme", {"customer": "\n"})
    with pytest.raises(ValueError, match="code"):
        score("ABC123", "ABC", {"code": "ABC"})
