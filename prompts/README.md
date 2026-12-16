<h1 align="center">prompts</h1>

# 1. Purpose

Versioned system prompts. `assistant.txt` is the production prompt: the Chainlit app loads it, and CI tests it on every pull request.

# 2. Contents

| Path | What it is |
| --- | --- |
| `assistant.txt` | Production system prompt (version in its first comment line) |
| [`experiments/`](experiments/) | Prompt drafts to test before promoting them |

# 3. File format

Plain text. Lines that start with `#` are notes for humans and are not sent to the model. A line `# version: 1.1` sets the version shown in reports and Langfuse traces.

# 4. Changing the production prompt

1. Edit `assistant.txt` and bump its version.
2. Run `python -m promptlab.evaluate` locally.
3. Open a pull request; the **Prompt regression gate** check must be green to merge.
4. If the change intentionally raises or lowers the bar, run `python -m promptlab.evaluate --update-baseline` and commit `evals/baseline.json`, so reviewers see the change.
