"""Run the prompt-regression eval and apply the quality gate.

Usage:
    python -m promptlab.evaluate                         # mock provider, production prompt
    python -m promptlab.evaluate --prompt prompts/experiments/too_chatty.txt
    python -m promptlab.evaluate --update-baseline       # accept current scores as the new baseline
    PROMPTLAB_PROVIDER=openai python -m promptlab.evaluate --no-gate   # real model, report only

Exit code 0 = gate passed, 1 = gate failed (CI marks the pull request red).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .prompts import Prompt, load_prompt
from .providers import get_provider
from .scorers import CheckResult, run_checks
from .tracing import Tracer

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class CaseResult:
    id: str
    category: str
    question: str
    answer: str
    checks: list[CheckResult]

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks)

    @property
    def check_score(self) -> float:
        return sum(c.passed for c in self.checks) / len(self.checks) if self.checks else 1.0


@dataclass
class EvalSummary:
    prompt_version: str
    provider: str
    model: str
    pass_rate: float
    mean_check_score: float
    categories: dict[str, float]
    cases: list[CaseResult] = field(repr=False)


@dataclass
class GateResult:
    passed: bool
    reasons: list[str]


def load_cases(path: str | Path) -> list[dict[str, Any]]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    cases = data["cases"]
    ids = [c["id"] for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("Case ids must be unique")
    return cases


def run_eval(prompt: Prompt, cases: list[dict[str, Any]], provider, tracer: Tracer | None = None) -> EvalSummary:
    results: list[CaseResult] = []
    for case in cases:
        answer = provider.generate(prompt.text, case["question"])
        checks = run_checks(answer, case["checks"])
        result = CaseResult(case["id"], case["category"], case["question"], answer, checks)
        results.append(result)
        if tracer is not None:
            tracer.log(
                name="prompt_regression_case",
                input=case["question"],
                output=answer,
                metadata={"case_id": case["id"], "category": case["category"], "prompt_version": prompt.version},
                scores={"case_passed": float(result.passed), "check_score": result.check_score},
            )

    by_category: dict[str, list[CaseResult]] = defaultdict(list)
    for r in results:
        by_category[r.category].append(r)
    categories = {cat: round(sum(r.passed for r in rs) / len(rs), 4) for cat, rs in sorted(by_category.items())}
    return EvalSummary(
        prompt_version=prompt.version,
        provider=provider.name,
        model=getattr(provider, "model", provider.name),
        pass_rate=round(sum(r.passed for r in results) / len(results), 4),
        mean_check_score=round(sum(r.check_score for r in results) / len(results), 4),
        categories=categories,
        cases=results,
    )


def apply_gate(summary: EvalSummary, gate: dict[str, Any], baseline: dict[str, Any] | None) -> GateResult:
    reasons: list[str] = []
    min_pass = float(gate.get("min_pass_rate", 1.0))
    if summary.pass_rate < min_pass:
        reasons.append(f"overall pass rate {summary.pass_rate:.0%} is below the minimum {min_pass:.0%}")
    max_drop = float(gate.get("max_category_drop", 0.0))
    for cat, base in (baseline or {}).get("categories", {}).items():
        now = summary.categories.get(cat)
        if now is None:
            reasons.append(f"category '{cat}' has no cases any more")
        elif base - now > max_drop + 1e-9:
            reasons.append(f"category '{cat}' dropped from {base:.0%} to {now:.0%} (allowed drop {max_drop:.0%})")
    for case_id in gate.get("must_pass", []) or []:
        match = next((r for r in summary.cases if r.id == case_id), None)
        if match is None or not match.passed:
            reasons.append(f"critical case '{case_id}' failed")
    return GateResult(passed=not reasons, reasons=reasons)


def baseline_dict(summary: EvalSummary) -> dict[str, Any]:
    return {
        "prompt_version": summary.prompt_version,
        "provider": summary.provider,
        "model": summary.model,
        "pass_rate": summary.pass_rate,
        "mean_check_score": summary.mean_check_score,
        "categories": summary.categories,
    }


def render_report(summary: EvalSummary, gate: GateResult | None, baseline: dict[str, Any] | None) -> str:
    verdict = "not applied" if gate is None else ("PASSED" if gate.passed else "FAILED")
    icon = "" if gate is None else ("✅ " if gate.passed else "❌ ")
    lines = [
        f"## {icon}Prompt regression gate: {verdict}",
        "",
        f"- Prompt version: `{summary.prompt_version}`",
        f"- Provider / model: `{summary.provider}` / `{summary.model}`",
        f"- Cases passed: **{sum(r.passed for r in summary.cases)}/{len(summary.cases)}** ({summary.pass_rate:.0%})",
        f"- Mean check score: {summary.mean_check_score:.0%}",
        "",
    ]
    if gate is not None and gate.reasons:
        lines += ["### Why it failed", ""] + [f"- {r}" for r in gate.reasons] + [""]
    base_cats = (baseline or {}).get("categories", {})
    lines += ["### Pass rate by category", "", "| Category | Baseline | This run |", "|---|---|---|"]
    for cat in sorted(set(base_cats) | set(summary.categories)):
        base = f"{base_cats[cat]:.0%}" if cat in base_cats else "n/a"
        now = f"{summary.categories[cat]:.0%}" if cat in summary.categories else "n/a"
        lines.append(f"| {cat} | {base} | {now} |")
    failed = [r for r in summary.cases if not r.passed]
    if failed:
        lines += ["", "### Failed cases", "", "| Case | Category | Failed checks |", "|---|---|---|"]
        for r in failed:
            bad = "; ".join(f"{c.name}: {c.detail}" for c in r.checks if not c.passed)
            lines.append(f"| `{r.id}` | {r.category} | {bad.replace('|', '/')} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prompt regression eval with a quality gate.")
    parser.add_argument("--prompt", default=str(ROOT / "prompts" / "assistant.txt"))
    parser.add_argument("--cases", default=str(ROOT / "evals" / "cases.yaml"))
    parser.add_argument("--gate", default=str(ROOT / "evals" / "gate.yaml"))
    parser.add_argument("--baseline", default=str(ROOT / "evals" / "baseline.json"))
    parser.add_argument("--provider", default=None, help="mock (default) or openai")
    parser.add_argument("--report", default=None, help="write a Markdown report to this path")
    parser.add_argument("--json", dest="json_out", default=None, help="write full results as JSON")
    parser.add_argument("--update-baseline", action="store_true", help="save this run as the new baseline")
    parser.add_argument("--no-gate", action="store_true", help="report only, always exit 0")
    args = parser.parse_args(argv)

    prompt = load_prompt(args.prompt)
    cases = load_cases(args.cases)
    provider = get_provider(args.provider)
    tracer = Tracer()
    summary = run_eval(prompt, cases, provider, tracer)
    tracer.flush()

    baseline_path = Path(args.baseline)
    baseline = json.loads(baseline_path.read_text(encoding="utf-8")) if baseline_path.exists() else None
    gate_cfg = yaml.safe_load(Path(args.gate).read_text(encoding="utf-8")) or {}
    gate = None if args.no_gate else apply_gate(summary, gate_cfg, baseline)

    report = render_report(summary, gate, baseline)
    print(report)
    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(report, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        payload = baseline_dict(summary) | {
            "gate_passed": None if gate is None else gate.passed,
            "gate_reasons": [] if gate is None else gate.reasons,
            "cases": [
                {
                    "id": r.id,
                    "category": r.category,
                    "passed": r.passed,
                    "answer": r.answer,
                    "checks": [c.__dict__ for c in r.checks],
                }
                for r in summary.cases
            ],
        }
        Path(args.json_out).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if args.update_baseline:
        baseline_path.write_text(json.dumps(baseline_dict(summary), indent=2) + "\n", encoding="utf-8")
        print(f"Baseline written to {baseline_path}")
        return 0
    if gate is not None and not gate.passed:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
