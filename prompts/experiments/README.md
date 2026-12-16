<h1 align="center">prompts/experiments</h1>

# 1. Purpose

Prompt drafts to compare against the production prompt before promoting them. They are not loaded by the app.

# 2. Contents

| File | What it is |
| --- | --- |
| `too_chatty.txt` | A "friendlier" prompt that drops the rules; the gate rejects it (8/16 cases, 50%) |

# 3. Usage

```bash
python -m promptlab.evaluate --prompt prompts/experiments/too_chatty.txt
```
