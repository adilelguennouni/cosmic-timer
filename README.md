# cosmic-timer

Simple, practical, and **loud** desktop timer for Linux (built for COSMIC / Pop!_OS Wayland, works on any PipeWire/PulseAudio desktop).

Zero external Python packages required — uses stdlib + system GTK 3.0 (`PyGObject`), `pw-play` / `paplay` / `ffplay`, and `gdbus` notifications.

## Features

- Compact dark GTK 3.0 window with large countdown display
- Quick presets (`1m`, `5m`, `10m`, `15m`, `25m`, `45m`) and custom input (`10m`, `1h30`, `90s`, `2:30`)
- Loud looping alarm via PipeWire (`pw-play`, fallback `paplay` / `ffplay`)
- Auto-generated loud dual-tone `sounds/default_alarm.wav` (or supply any custom audio file)
- Flashes and raises the window on alarm with **STOP** and **+5 min** (Snooze) buttons
- Keyboard shortcuts: `Space` (pause/resume or stop ringing), `Esc` (stop ringing / quit)
- Optional terminal-only mode (`--cli`)
- Best-effort desktop notification via `gdbus` (`org.freedesktop.Notifications`)

## Usage

```bash
# Open the GUI (ready to pick a preset or enter a duration)
./cosmic-timer

# Start immediately with a duration and optional label
./cosmic-timer 10m --label "Tea"

# Custom alarm sound and snooze duration
./cosmic-timer 25m --sound ~/Music/alarm.ogg --snooze 10

# Terminal-only mode
./cosmic-timer 5m --cli
```

### Install command globally

```bash
ln -sf "$(pwd)/cosmic-timer" ~/.local/bin/cosmic-timer
```

## Structure

```text
cosmic-timer/
├── cosmic-timer        # Launcher script
├── src/
│   ├── cosmic_timer.py # CLI / GUI entry point
│   ├── gui.py          # GTK 3.0 interface
│   ├── audio.py        # PipeWire looping alarm & WAV generator
│   ├── duration.py     # Duration parser & formatter
│   └── notifier.py     # DBus notification helper
├── sounds/             # Custom alarm audio files (default generated on first run)
├── tests/
│   └── test_duration.py
├── LICENSE             # MIT License
└── README.md
```

## Tests

```bash
python3 -m unittest discover -s tests
```

## License

MIT — see [LICENSE](LICENSE).
