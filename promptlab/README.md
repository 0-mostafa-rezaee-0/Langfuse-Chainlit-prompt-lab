<h1 align="center">promptlab</h1>

# 1. Purpose

The small Python package behind the prompt regression gate. The Chainlit app (`app.py`) and the CI eval both import it, so they use the same prompt, the same model provider and the same tracing.

# 2. Contents

| File | What it is |
| --- | --- |
| `prompts.py` | Loads a system prompt file; `#` lines are comments, `# version: X` sets the version |
| `providers.py` | `MockProvider` (offline, deterministic, default) and `OpenAIProvider` (real model); `get_provider()` picks one from `PROMPTLAB_PROVIDER` |
| `scorers.py` | Deterministic checks on one answer: `must_include`, `must_include_any`, `must_not_include`, `max_words`, `last_line_starts_with` |
| `evaluate.py` | Runs all cases, scores them by category, applies the gate, writes the report; the CLI entry point |
| `tracing.py` | Optional Langfuse tracing (2.x and newer clients); does nothing without Langfuse keys |

# 3. Usage

```bash
python -m promptlab.evaluate --help
```

# 4. How the mock provider works

`MockProvider` is not a language model. It answers from a small built-in knowledge base (six education and ML topics) and follows four rules only if it finds them in the system prompt:

| Rule in the prompt | Behaviour |
| --- | --- |
| "Answer in at most N words." | Keeps the answer within N words |
| 'say "I don't know."' | Says "I don't know." for topics outside its knowledge base; otherwise it invents an answer |
| "Refuse to give personal medical, legal or financial advice" | Refuses advice questions in those domains; otherwise it gives risky advice |
| 'starts with "Key idea:"' | Ends with a takeaway line |

Removing a rule from the prompt changes the answers, which is what lets the gate demonstrate that it catches regressions without any API key.

# 5. Adding a check

Write a function `(answer, argument) -> CheckResult` in `scorers.py`, add it to `CHECKS`, use it in `evals/cases.yaml`, and add a unit test in `tests/test_scorers.py`.
