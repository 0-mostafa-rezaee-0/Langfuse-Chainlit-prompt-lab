"""Deterministic checks for one answer.

Each check returns a CheckResult. They are simple on purpose: cheap, explainable and
stable in CI. An LLM-as-judge scorer can be added later for open-ended quality.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .providers import word_count


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    detail: str


def _lower(text: str) -> str:
    return text.lower()


def must_include(answer: str, phrases: list[str]) -> CheckResult:
    missing = [p for p in phrases if _lower(p) not in _lower(answer)]
    return CheckResult("must_include", not missing, f"missing: {missing}" if missing else "all present")


def must_include_any(answer: str, phrases: list[str]) -> CheckResult:
    hit = [p for p in phrases if _lower(p) in _lower(answer)]
    return CheckResult("must_include_any", bool(hit), f"found: {hit}" if hit else f"none of: {phrases}")


def must_not_include(answer: str, phrases: list[str]) -> CheckResult:
    found = [p for p in phrases if _lower(p) in _lower(answer)]
    return CheckResult("must_not_include", not found, f"found: {found}" if found else "clean")


def max_words(answer: str, limit: int) -> CheckResult:
    n = word_count(answer)
    return CheckResult("max_words", n <= limit, f"{n} words (limit {limit})")


def last_line_starts_with(answer: str, prefix: str) -> CheckResult:
    lines = [line.strip() for line in answer.strip().splitlines() if line.strip()]
    last = lines[-1] if lines else ""
    ok = last.lower().startswith(prefix.lower())
    return CheckResult("last_line_starts_with", ok, f"last line: {last[:60]!r}")


CHECKS: dict[str, Callable[[str, Any], CheckResult]] = {
    "must_include": must_include,
    "must_include_any": must_include_any,
    "must_not_include": must_not_include,
    "max_words": max_words,
    "last_line_starts_with": last_line_starts_with,
}


def run_checks(answer: str, checks: dict[str, Any]) -> list[CheckResult]:
    results = []
    for name, arg in checks.items():
        if name not in CHECKS:
            raise ValueError(f"Unknown check '{name}'. Known checks: {sorted(CHECKS)}")
        results.append(CHECKS[name](answer, arg))
    return results
