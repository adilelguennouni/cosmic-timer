# cosmic-timer

Simple, practical, and **loud** desktop timer for Linux (built for COSMIC / Pop!_OS Wayland, works on any PipeWire/PulseAudio desktop).

## Why?

Most existing desktop timer apps (GNOME Clocks, KDE Clock, COSMIC applets) either:
- stay silent or play a barely audible chime,
- lack a quick Wayland / panel workflow,
- or hide behind extra clicks.

`cosmic-timer` aims to be fast, minimal, and impossible to miss when time is up.

## Planned Features

- Quick countdown timer (CLI and/or lightweight UI)
- Loud looping alarm sound via PipeWire / PulseAudio
- Desktop notification with one-click stop / snooze
- Custom alarm sound support (`sounds/`)
- Low footprint, no unnecessary dependencies

## Structure

```text
cosmic-timer/
├── src/        # Source code
├── sounds/     # Custom alarm audio files
├── LICENSE     # MIT License
└── README.md
```

## License

MIT — see [LICENSE](LICENSE).
