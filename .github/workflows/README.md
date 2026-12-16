<h1 align="center">.github/workflows</h1>

# 1. Purpose

GitHub Actions workflows for this repository.

# 2. Contents

| File | What it does |
| --- | --- |
| `prompt-regression.yml` | On every pull request and push to `main`: installs `requirements-eval.txt`, runs `pytest`, runs `python -m promptlab.evaluate` with the mock provider, adds the report to the run summary and uploads it as the `prompt-eval-report` artifact. The check fails if the gate fails. |

# 3. Notes

- No secrets are needed, because the eval uses the offline mock provider.
- To require a green gate before merging, add the **Prompt regression gate / eval** check to a branch protection rule for `main` (Settings → Branches).
