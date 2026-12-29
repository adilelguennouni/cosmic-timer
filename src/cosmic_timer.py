#!/usr/bin/env python3
"""CLI and GUI entry point for cosmic-timer."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from audio import AlarmPlayer, resolve_sound_path  # noqa: E402
from duration import format_duration, parse_duration  # noqa: E402
from notifier import send_notification  # noqa: E402


def run_cli(
    seconds: int,
    label_text: str,
    sound_path: Path,
) -> int:
    """Run a countdown in the terminal and loop the loud alarm when done."""
    player = AlarmPlayer(sound_path=sound_path)
    end_time = time.monotonic() + seconds
    prefix = f"[{label_text}] " if label_text else ""

    try:
        while True:
            rem = end_time - time.monotonic()
            if rem <= 0:
                break
            sys.stdout.write(f"\r{prefix}{format_duration(int(rem) + (1 if rem % 1 else 0))}   ")
            sys.stdout.flush()
            time.sleep(0.2)

        sys.stdout.write(f"\r{prefix}00:00  TIME IS UP!\n")
        sys.stdout.flush()
        send_notification(label_text or "Time is up!", "cosmic-timer alarm is ringing.", urgency="critical")
        player.start()
        try:
            input("Press Enter (or Ctrl+C) to stop alarm...")
        except (KeyboardInterrupt, EOFError):
            print()
    except KeyboardInterrupt:
        print("\nCancelled.")
        return 130
    finally:
        player.stop()

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cosmic-timer",
        description="Simple, loud desktop timer for COSMIC / Pop!_OS (PipeWire).",
    )
    parser.add_argument(
        "duration",
        nargs="?",
        help="Countdown duration (e.g. 10m, 1h30, 90s, 2:30). Omit to open GUI idle.",
    )
    parser.add_argument(
        "-l",
        "--label",
        default="",
        help="Optional label displayed in the window and notification.",
    )
    parser.add_argument(
        "-s",
        "--sound",
        default=None,
        help="Path to a custom alarm sound file (.wav, .ogg, .flac, .mp3).",
    )
    parser.add_argument(
        "--snooze",
        type=int,
        default=5,
        help="Snooze duration in minutes (default: 5).",
    )
    parser.add_argument(
        "--cli",
        action="store_true",
        help="Run in terminal-only mode instead of opening the GTK window.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    seconds: int | None = None
    if args.duration is not None:
        try:
            seconds = parse_duration(args.duration)
        except ValueError as exc:
            parser.error(str(exc))

    try:
        sound_path = resolve_sound_path(args.sound)
    except FileNotFoundError as exc:
        parser.error(str(exc))

    if args.cli:
        if seconds is None:
            parser.error("A duration is required when using --cli.")
        return run_cli(seconds, args.label, sound_path)

    from gui import run_gui  # noqa: E402

    return run_gui(
        initial_seconds=seconds,
        label_text=args.label,
        sound_path=sound_path,
        snooze_minutes=args.snooze,
    )


if __name__ == "__main__":
    raise SystemExit(main())
