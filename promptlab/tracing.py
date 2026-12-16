"""Optional Langfuse tracing.

Tracing turns on only when LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are set,
so CI and local runs without keys work unchanged. It supports both the Langfuse 2.x
client (langfuse.trace) and the newer OpenTelemetry clients (3.x to 5.x); any tracing error
is printed and ignored, because observability must never break the app or the eval.
"""

from __future__ import annotations

import os
from typing import Any


class Tracer:
    def __init__(self) -> None:
        self.client = None
        if not (os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")):
            return
        try:
            from langfuse import Langfuse

            self.client = Langfuse(
                public_key=os.getenv("LANGFUSE_PUBLIC_KEY"),
                secret_key=os.getenv("LANGFUSE_SECRET_KEY"),
                host=os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com"),
            )
        except Exception as exc:  # pragma: no cover - depends on the installed SDK
            print(f"[tracing] Langfuse disabled: {exc}")

    @property
    def enabled(self) -> bool:
        return self.client is not None

    def log(
        self,
        name: str,
        input: str,
        output: str,
        metadata: dict[str, Any] | None = None,
        scores: dict[str, float] | None = None,
    ) -> None:
        if not self.enabled:
            return
        try:
            if hasattr(self.client, "trace"):  # Langfuse 2.x
                trace = self.client.trace(name=name, input=input, output=output, metadata=metadata)
                for score_name, value in (scores or {}).items():
                    trace.score(name=score_name, value=value)
            else:  # Langfuse 3.x and newer (OpenTelemetry based)
                start = getattr(self.client, "start_as_current_observation", None) or getattr(
                    self.client, "start_as_current_span"
                )
                with start(name=name, input=input, output=output, metadata=metadata) as span:
                    for score_name, value in (scores or {}).items():
                        span.score_trace(name=score_name, value=value)
        except Exception as exc:  # pragma: no cover - depends on the installed SDK
            print(f"[tracing] could not log trace: {exc}")

    def flush(self) -> None:
        if self.enabled:
            try:
                self.client.flush()
            except Exception as exc:  # pragma: no cover
                print(f"[tracing] flush failed: {exc}")
