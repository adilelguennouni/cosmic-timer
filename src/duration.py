"""Duration parsing and formatting utilities for cosmic-timer."""

from __future__ import annotations

import re

_CLOCK_RE = re.compile(r"^\s*(\d+):(\d{1,2})(?::(\d{1,2}))?\s*$")
_UNIT_RE = re.compile(r"(\d+)\s*(h|hr|hrs|hour|hours|m|min|mins|minute|minutes|s|sec|secs|second|seconds)", re.IGNORECASE)
_HOURS_MIN_RE = re.compile(r"^\s*(\d+)\s*h\s*(\d{1,2})\s*$", re.IGNORECASE)


def parse_duration(raw: str) -> int:
    """Parse a human duration string into total seconds (> 0).

    Supported formats:
      - Bare number: "10" -> 10 minutes (600 s)
      - Units: "90s", "10m", "1h30m", "1h 5m 10s", "1h30"
      - Clock: "2:30" (MM:SS), "1:02:03" (HH:MM:SS)
    """
    text = raw.strip()
    if not text:
        raise ValueError("Duration cannot be empty.")

    if text.isdigit():
        seconds = int(text) * 60
        if seconds <= 0:
            raise ValueError("Duration must be greater than zero.")
        return seconds

    match = _CLOCK_RE.match(text)
    if match:
        a = int(match.group(1))
        b = int(match.group(2))
        c = match.group(3)
        if c is None:
            if b >= 60:
                raise ValueError("Seconds must be < 60 in MM:SS format.")
            seconds = a * 60 + b
        else:
            c_int = int(c)
            if b >= 60 or c_int >= 60:
                raise ValueError("Minutes and seconds must be < 60 in HH:MM:SS format.")
            seconds = a * 3600 + b * 60 + c_int
        if seconds <= 0:
            raise ValueError("Duration must be greater than zero.")
        return seconds

    match = _HOURS_MIN_RE.match(text)
    if match:
        hours = int(match.group(1))
        minutes = int(match.group(2))
        seconds = hours * 3600 + minutes * 60
        if seconds <= 0:
            raise ValueError("Duration must be greater than zero.")
        return seconds

    parts = list(_UNIT_RE.finditer(text))
    if not parts:
        raise ValueError(f"Unrecognized duration format: {raw!r}")

    # Ensure no unexpected stray characters outside matched units/whitespace
    reconstructed = _UNIT_RE.sub("", text).strip()
    if reconstructed:
        raise ValueError(f"Unrecognized duration format: {raw!r}")

    total = 0
    for m in parts:
        val = int(m.group(1))
        unit = m.group(2).lower()
        if unit.startswith("h"):
            total += val * 3600
        elif unit.startswith("m"):
            total += val * 60
        else:
            total += val

    if total <= 0:
        raise ValueError("Duration must be greater than zero.")
    return total


def format_duration(total_seconds: int) -> str:
    """Format seconds as HH:MM:SS (if >= 1h) or MM:SS."""
    secs = max(0, int(total_seconds))
    hours, rem = divmod(secs, 3600)
    minutes, seconds = divmod(rem, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"
