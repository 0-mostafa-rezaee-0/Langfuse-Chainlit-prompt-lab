<h1 align="center">tests</h1>

# 1. Purpose

Unit tests for the checks and the gate. They run in CI before the eval.

# 2. Contents

| File | What it tests |
| --- | --- |
| `test_scorers.py` | Each check function, including case-insensitivity and unknown-check errors |
| `test_gate.py` | The production prompt passes; the experiment prompt fails; removing any single rule from the prompt is caught; the mock provider is deterministic |

# 3. Usage

```bash
pip install -r requirements-eval.txt
pytest -q
```
