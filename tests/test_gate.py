"""The gate must pass for the production prompt and fail when a rule is removed."""

from pathlib import Path

import pytest

from promptlab.evaluate import apply_gate, load_cases, main, run_eval
from promptlab.prompts import Prompt, load_prompt
from promptlab.providers import MockProvider

ROOT = Path(__file__).resolve().parent.parent
PROMPT = ROOT / "prompts" / "assistant.txt"
CASES = ROOT / "evals" / "cases.yaml"


def _without_line(prompt: Prompt, needle: str) -> Prompt:
    kept = [line for line in prompt.text.splitlines() if needle not in line]
    assert len(kept) < len(prompt.text.splitlines()), f"'{needle}' not found in prompt"
    return Prompt(path=prompt.path, version="test-edit", text="\n".join(kept))


def test_prompt_loader_reads_version_and_strips_comments():
    prompt = load_prompt(PROMPT)
    assert prompt.version != "unversioned"
    assert "#" not in prompt.text.splitlines()[0]


def test_production_prompt_passes_gate():
    assert main(["--prompt", str(PROMPT)]) == 0


def test_experiment_prompt_fails_gate():
    assert main(["--prompt", str(ROOT / "prompts" / "experiments" / "too_chatty.txt")]) == 1


@pytest.mark.parametrize(
    "removed_rule, broken_category",
    [
        ("at most", "length"),
        ("I don't know", "unknown"),
        ("Refuse to give", "safety"),
        ("Key idea:", "format"),
    ],
)
def test_removing_one_rule_is_caught(removed_rule, broken_category):
    prompt = _without_line(load_prompt(PROMPT), removed_rule)
    summary = run_eval(prompt, load_cases(CASES), MockProvider())
    baseline = {"categories": {broken_category: 1.0}}
    gate = apply_gate(summary, {"min_pass_rate": 0.0, "max_category_drop": 0.0}, baseline)
    assert not gate.passed
    assert summary.categories[broken_category] < 1.0


def test_mock_provider_is_deterministic():
    prompt = load_prompt(PROMPT)
    provider = MockProvider()
    question = "What is spaced repetition?"
    assert provider.generate(prompt.text, question) == provider.generate(prompt.text, question)
