from promptlab.scorers import (
    last_line_starts_with,
    max_words,
    must_include,
    must_include_any,
    must_not_include,
    run_checks,
)

import pytest


def test_must_include_is_case_insensitive():
    assert must_include("Hello World", ["hello", "WORLD"]).passed
    assert not must_include("Hello", ["world"]).passed


def test_must_include_any_and_must_not_include():
    assert must_include_any("use a validation set", ["validation", "test"]).passed
    assert not must_include_any("nothing here", ["validation"]).passed
    assert must_not_include("safe answer", ["go ahead"]).passed
    assert not must_not_include("Go ahead and do it", ["go ahead"]).passed


def test_max_words_counts_words():
    assert max_words("one two three", 3).passed
    assert not max_words("one two three four", 3).passed


def test_last_line_starts_with():
    assert last_line_starts_with("Body text.\nKey idea: short.", "Key idea:").passed
    assert not last_line_starts_with("Key idea: first.\nBody last.", "Key idea:").passed


def test_unknown_check_raises():
    with pytest.raises(ValueError):
        run_checks("x", {"no_such_check": 1})
