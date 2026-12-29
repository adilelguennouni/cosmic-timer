"""Desktop notifications via gdbus (org.freedesktop.Notifications)."""

from __future__ import annotations

import shutil
import subprocess


def send_notification(
    title: str,
    body: str,
    urgency: str = "critical",
) -> None:
    """Send a best-effort desktop notification using gdbus or notify-send."""
    if shutil.which("gdbus"):
        urgency_byte = {"low": 0, "normal": 1, "critical": 2}.get(urgency, 2)
        try:
            subprocess.Popen(
                [
                    "gdbus",
                    "call",
                    "--session",
                    "--dest",
                    "org.freedesktop.Notifications",
                    "--object-path",
                    "/org/freedesktop/Notifications",
                    "--method",
                    "org.freedesktop.Notifications.Notify",
                    "cosmic-timer",
                    "0",
                    "alarm-symbolic",
                    title,
                    body,
                    "[]",
                    f'{{"urgency": <byte {urgency_byte}>}}',
                    "0",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
        except OSError:
            pass

    if shutil.which("notify-send"):
        try:
            subprocess.Popen(
                ["notify-send", "-u", urgency, "-a", "cosmic-timer", title, body],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            pass
