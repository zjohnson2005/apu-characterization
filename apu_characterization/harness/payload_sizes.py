"""Payload size distributions for mock LLM / tool result envelopes.

Defaults are self-contained in this package. Earlier drafts optionally
scanned sibling-repo trace JSON; that path dependency is removed so this
subtree runs without anything outside apu_characterization/.
"""

from __future__ import annotations

DEFAULTS = {
    "llm_response_bytes": (512, 4096),
    "tool_result_bytes": (1024, 102_400),
}


def load_payload_defaults() -> dict[str, tuple[int, int]]:
    return dict(DEFAULTS)
