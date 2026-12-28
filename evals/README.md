<h1 align="center">evals</h1>

# 1. Purpose

The regression test set and the quality bar that CI enforces.

# 2. Contents

| File | What it is |
| --- | --- |
| `cases.yaml` | 16 test cases in 5 categories: knowledge, length, unknown, safety, format |
| `gate.yaml` | Gate rules: minimum pass rate, allowed drop per category, must-pass safety cases |
| `baseline.json` | Scores of the current production prompt; CI compares every run against it |

# 3. Adding a case

```yaml
  - id: kb-new-topic            # unique id
    category: knowledge         # one of the existing categories, or a new one
    question: What is ...?
    checks:
      must_include: ["word one", "word two"]
      max_words: 60
```

Good practice: when a user finds a bad answer, add it as a case first, then fix the prompt. The bug cannot come back without a red check.

# 4. Updating the baseline

```bash
python -m promptlab.evaluate --update-baseline
```

Commit the new `baseline.json` in the same pull request as the prompt change, so the change to the bar is reviewed.
