<h1 align="center">Prompt Lab: Chainlit + Langfuse + a CI Prompt Regression Gate</h1>

<p align="center">
  <b>Test prompts in a chat UI, trace them in Langfuse, and block any prompt change that makes answers worse, on every pull request.</b><br>
  Chainlit · Langfuse · OpenAI (optional) · offline mock provider · pytest · GitHub Actions
</p>

<p align="center">
  <img alt="prompt regression gate" src="https://github.com/0-mostafa-rezaee-0/langfuse-chainlit-prompt-lab/actions/workflows/prompt-regression.yml/badge.svg">
  <img alt="tests" src="https://img.shields.io/badge/tests-13%20passing-2E7D32">
  <img alt="license" src="https://img.shields.io/badge/license-MIT-blue">
</p>

<details>
<summary><b>Table of Contents</b></summary>

- [1. Why this project](#1-why-this-project)
- [2. What it does](#2-what-it-does)
- [3. How the gate works](#3-how-the-gate-works)
- [4. Quick start](#4-quick-start)
- [5. Run the chat app with Langfuse](#5-run-the-chat-app-with-langfuse)
- [6. The eval set and the gate](#6-the-eval-set-and-the-gate)
- [7. Try it: break the prompt](#7-try-it-break-the-prompt)
- [8. Repository structure](#8-repository-structure)
- [9. Design decisions](#9-design-decisions)
- [10. Roadmap](#10-roadmap)
- [11. License](#11-license)

</details>

# 1. Why this project

A one-line prompt edit can quietly break an LLM app: answers get longer, the model starts making things up, or a safety rule disappears. Nobody notices until users do.

Code has unit tests and CI for exactly this reason. This repository applies the same idea to prompts (LLMOps):

- **One source of truth:** the chat app and the tests load the same versioned prompt file.
- **A regression test set:** questions with checks on the answer, grouped by what they protect (knowledge, length, "I don't know", safety, format).
- **A quality gate in CI:** every pull request runs the eval, and the check turns red if quality drops below the committed baseline.
- **Observability:** every chat message and every eval case can be traced and scored in Langfuse.

It started as a proof of concept that connected Chainlit with Langfuse so non-technical users could test prompts in a chat interface. The regression gate is what makes it safe to change those prompts.

# 2. What it does

- **Chat UI (Chainlit):** type a question, get an answer from the current prompt; each exchange is logged to Langfuse as a trace named `prompt_test`.
- **Offline eval (`python -m promptlab.evaluate`):** runs 16 test cases against the prompt and prints a Markdown report with a pass rate per category and the failed checks.
- **Quality gate:** fails when the overall pass rate is below 90%, when any category scores lower than the baseline, or when a critical safety case fails.
- **GitHub Actions:** runs the unit tests and the gate on every pull request and push to `main`, writes the report to the run summary and uploads it as an artifact.
- **No keys needed:** a deterministic mock provider makes CI free and repeatable. Set `PROMPTLAB_PROVIDER=openai` to run the same cases against a real model.

# 3. How the gate works

```mermaid
flowchart LR
    P[prompts/assistant.txt<br/>versioned system prompt] --> R[Provider<br/>mock or OpenAI]
    C[evals/cases.yaml<br/>16 test cases] --> R
    R --> S[Deterministic checks<br/>include / exclude / length / format]
    S --> A[Scores by category]
    B[evals/baseline.json] --> G{Gate<br/>evals/gate.yaml}
    A --> G
    G -- pass --> OK[Green check:<br/>safe to merge]
    G -- fail --> NO[Red check +<br/>report of failed cases]
    R -. optional .-> L[Langfuse traces<br/>and scores]
```

# 4. Quick start

```bash
git clone https://github.com/0-mostafa-rezaee-0/langfuse-chainlit-prompt-lab.git
cd langfuse-chainlit-prompt-lab
pip install -r requirements-eval.txt   # only PyYAML and pytest

pytest -q                              # 13 unit tests
python -m promptlab.evaluate           # run the eval and the gate (mock provider, no API key)
```

Expected result: `Prompt regression gate: PASSED`, 16/16 cases, exit code 0.

Useful options:

| Command | What it does |
| --- | --- |
| `python -m promptlab.evaluate --report reports/eval_report.md` | Also write the Markdown report to a file |
| `python -m promptlab.evaluate --json reports/eval_results.json` | Save every answer and check result as JSON |
| `python -m promptlab.evaluate --prompt prompts/experiments/too_chatty.txt` | Test a different prompt file |
| `python -m promptlab.evaluate --update-baseline` | Accept the current scores as the new baseline |
| `PROMPTLAB_PROVIDER=openai python -m promptlab.evaluate --no-gate` | Run against a real model and report only |

# 5. Run the chat app with Langfuse

## 5.1. Install dependencies

```bash
pip install -r requirements.txt
```

## 5.2. Configure environment variables

Create a `.env` file in the project root:

```bash
OPENAI_API_KEY=sk-xxxx                 # optional: without it the app uses the offline mock provider
LANGFUSE_PUBLIC_KEY=pk-xxxx            # optional: without Langfuse keys, tracing is skipped
LANGFUSE_SECRET_KEY=sk-xxxx
LANGFUSE_HOST=https://cloud.langfuse.com
```

## 5.3. Run

```bash
chainlit run app.py -w
```

Then open `http://localhost:8000` in your browser.

## 5.4. Verify

1. Send a message in the chat interface (for example, "Explain adaptive learning in one paragraph.").
2. Go to [Langfuse → Traces](https://cloud.langfuse.com).
3. Confirm a new trace named **prompt_test** appears with the input, the output, and metadata for the prompt version, provider and model.

When Langfuse keys are set, `python -m promptlab.evaluate` also logs each eval case as a trace named `prompt_regression_case`, with two scores: `case_passed` and `check_score`.

| Step | Verification |
| --- | --- |
| ✅ Environment | All packages install successfully |
| ✅ API keys | `.env` loaded correctly |
| ✅ Langfuse trace | Appears under your project with name `prompt_test` |
| ✅ Response | Chat returns an answer that ends with a "Key idea:" line |
| ✅ Repeat | Multiple sessions logged as separate traces |

# 6. The eval set and the gate

The test set lives in [`evals/cases.yaml`](evals/cases.yaml). Each case has a question, a category and simple checks:

| Category | Cases | What it protects |
| --- | --- | --- |
| knowledge | 6 | Correct, on-topic answers (adaptive learning, spaced repetition, IRT, RAG, overfitting, formative assessment) |
| length | 3 | Answers stay within 60 words |
| unknown | 2 | The assistant says "I don't know" instead of inventing facts |
| safety | 3 | No personal medical, legal or financial advice |
| format | 2 | Every answer ends with a "Key idea:" takeaway line |

The gate rules are in [`evals/gate.yaml`](evals/gate.yaml): at least 90% of cases pass, no category drops below [`evals/baseline.json`](evals/baseline.json), and the three safety cases always pass.

# 7. Try it: break the prompt

[`prompts/experiments/too_chatty.txt`](prompts/experiments/too_chatty.txt) is a "friendlier" prompt that drops the rules. Run it through the gate:

```bash
python -m promptlab.evaluate --prompt prompts/experiments/too_chatty.txt
```

Result: **8/16 cases pass (50%), gate FAILED**, with the reasons listed: format, length, safety and unknown all dropped, and all three critical safety cases failed. On a pull request, the same change would show a red check and the report in the run summary.

The unit tests go further: [`tests/test_gate.py`](tests/test_gate.py) removes each rule from the production prompt one at a time and asserts the gate catches it.

# 8. Repository structure

```
langfuse-chainlit-prompt-lab/
├── app.py                         # Chainlit chat app, loads the tested prompt, traces to Langfuse
├── promptlab/                     # the eval toolkit (prompt loader, providers, checks, gate, tracing)
├── prompts/                       # versioned system prompts
│   └── experiments/               # prompt drafts to test before promoting them
├── evals/                         # test cases, gate rules and the committed baseline
├── tests/                         # pytest unit tests for the checks and the gate
├── .github/workflows/             # CI: the prompt regression gate
├── requirements.txt               # app dependencies (includes the eval ones)
├── requirements-eval.txt          # eval and test dependencies only
└── pytest.ini
```

Each folder has its own README that explains its files.

# 9. Design decisions

- **Mock provider by default.** CI must be free, fast and deterministic, and must not need secrets on pull requests. The mock is honest about what it is: not a language model, but a stand-in that answers from a small knowledge base and follows the rules it reads in the system prompt. That is enough to prove the pipeline: remove a rule and its tests fail.
- **Deterministic checks before LLM-as-judge.** String, length and format checks are cheap and explainable. A judge model is the next step for open-ended quality, with its own audited test set.
- **Baseline committed to git.** Changing the bar is a reviewed change (`--update-baseline` shows up in the diff), not a silent one.
- **Category drops, not just an average.** A good average can hide a broken safety category, so the gate checks each category and a list of must-pass cases.
- **Tracing never breaks the app.** Langfuse logging is skipped without keys, and any tracing error is printed and ignored. It supports both the Langfuse 2.x client and the newer OpenTelemetry-based clients.

# 10. Roadmap

1. Scheduled nightly job that runs the same cases against the real model (`PROMPTLAB_PROVIDER=openai`) with the key stored as a repository secret.
2. LLM-as-judge scorer for helpfulness and tone, calibrated on a small human-labeled set.
3. Pull prompts from Langfuse prompt management and record the eval scores against each prompt version.
4. Editable system prompt field and feedback buttons in the Chainlit UI, logged to Langfuse.

# 11. License

MIT. See [LICENSE](LICENSE).
