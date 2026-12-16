"""Load versioned system prompts from plain text files.

Lines that start with "#" are comments for humans and are not sent to the model.
A comment line like "# version: 1.0" sets the prompt version shown in reports and traces.
"""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Prompt:
    path: str
    version: str
    text: str


def load_prompt(path: str | Path) -> Prompt:
    path = Path(path)
    version = "unversioned"
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            body = stripped.lstrip("#").strip()
            if body.lower().startswith("version:"):
                version = body.split(":", 1)[1].strip()
            continue
        lines.append(line)
    return Prompt(path=str(path), version=version, text="\n".join(lines).strip())
