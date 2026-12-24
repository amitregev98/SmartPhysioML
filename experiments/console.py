"""Console encoding for the command-line tools (INT-001, AUD-002 B-05/B-06, INT-001 review R-4).

On Windows, when stdout or stderr is a pipe or a file, Python uses the legacy code page (for example
cp1255 or cp1252). Help texts, reports and output paths can contain characters outside that code page
(the arrow and en dash in help texts, the Hebrew project path), so printing them raised
`UnicodeEncodeError` and the tool exited with status 1 before doing anything.

`use_utf8_output()` switches both streams to UTF-8, with `errors="replace"` as a last resort, before
any output is written. Streams that are already UTF-8 (an interactive console, pytest's capture) and
streams that are not `io.TextIOWrapper` objects are left as they are. ASCII output is byte-identical
in every encoding, so the default outputs of the experiments do not change.
"""

from __future__ import annotations

import io
import sys

__all__ = ["use_utf8_output"]


def _is_utf8(encoding: str | None) -> bool:
    return (encoding or "").lower().replace("-", "").replace("_", "") in {"utf8", "utf8sig"}


def use_utf8_output() -> None:
    """Make `sys.stdout` and `sys.stderr` encode as UTF-8 (no effect if they already do)."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper) and not _is_utf8(stream.encoding):
            stream.reconfigure(encoding="utf-8", errors="replace")
