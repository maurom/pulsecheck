"""Check result type; kept free of heavy imports so the Cloudflare Worker can load it."""

import re
from dataclasses import dataclass

MAX_BODY_BYTES = 1024 * 1024  # 1 MiB cap when inspecting response bodies


@dataclass
class Result:
    ok: bool
    ms: int
    status: int | None = None
    error: str = ""
    ssl_days: int | None = None  # days until the https certificate expires, when ssl_warn_days is set


def _short(text: str, n: int = 40) -> str:
    return text if len(text) <= n else text[: n - 3] + "..."


def check_body(text: str, s) -> str:
    """Return '' when text satisfies s.body_contains and s.body_regex, else a short error."""
    for needle in s.body_contains:
        if needle not in text:
            return f"response body missing {_short(needle)!r}"
    for pattern in s.body_regex:
        if not re.search(pattern, text):
            return f"response body did not match {_short(pattern)!r}"
    return ""


def limit(r: Result, s) -> Result:
    if r.ok and s.max_response_ms and r.ms > s.max_response_ms:
        r.ok, r.error = False, f"response {r.ms}ms > max {s.max_response_ms}ms"
    return r
