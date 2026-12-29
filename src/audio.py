"""Loud looping audio playback via PipeWire / PulseAudio / ffplay."""

from __future__ import annotations

import math
import shutil
import struct
import subprocess
import threading
import time
import wave
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOUNDS_DIR = PROJECT_ROOT / "sounds"
DEFAULT_ALARM_PATH = SOUNDS_DIR / "default_alarm.wav"
SUPPORTED_EXTS = (".wav", ".ogg", ".flac", ".mp3")


def generate_default_alarm(path: Path = DEFAULT_ALARM_PATH) -> Path:
    """Generate a loud, unmistakable pulsing dual-tone alarm WAV file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    sample_rate = 44100
    amplitude = 0.92 * 32767  # Loud without hard clipping

    # 3 crisp dual-tone pulses followed by a short pause (~1.6s loop)
    segments = [
        (0.18, True),
        (0.08, False),
        (0.18, True),
        (0.08, False),
        (0.28, True),
        (0.75, False),
    ]

    frames = bytearray()
    for dur_s, active in segments:
        count = int(sample_rate * dur_s)
        fade = min(int(sample_rate * 0.008), count // 4)
        for i in range(count):
            if not active:
                frames.extend(struct.pack("<h", 0))
                continue
            t = i / sample_rate
            # Dual-tone (880 Hz + 1320 Hz fifth) + slight upper harmonic for cut-through
            val = (
                0.55 * math.sin(2 * math.pi * 880.0 * t)
                + 0.35 * math.sin(2 * math.pi * 1320.0 * t)
                + 0.10 * math.sin(2 * math.pi * 2200.0 * t)
            )
            env = 1.0
            if i < fade:
                env = i / fade
            elif i > count - fade:
                env = (count - i) / fade
            sample = max(-32767, min(32767, int(amplitude * env * val)))
            frames.extend(struct.pack("<h", sample))

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))

    return path


def resolve_sound_path(custom_path: str | None = None) -> Path:
    """Resolve user-supplied sound path, first file in sounds/, or default WAV."""
    if custom_path:
        p = Path(custom_path).expanduser()
        if not p.is_file():
            raise FileNotFoundError(f"Sound file not found: {p}")
        return p

    if DEFAULT_ALARM_PATH.is_file():
        return DEFAULT_ALARM_PATH

    if SOUNDS_DIR.is_dir():
        for ext in SUPPORTED_EXTS:
            for candidate in sorted(SOUNDS_DIR.glob(f"*{ext}")):
                if candidate.is_file():
                    return candidate

    return generate_default_alarm(DEFAULT_ALARM_PATH)


def detect_player() -> list[str]:
    """Return the preferred audio player command prefix available on this system."""
    if shutil.which("pw-play"):
        return ["pw-play"]
    if shutil.which("paplay"):
        return ["paplay"]
    if shutil.which("ffplay"):
        return ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]
    raise RuntimeError("No supported audio player found (need pw-play, paplay, or ffplay).")


class AlarmPlayer:
    """Plays an audio file in a background loop until stop() is called."""

    def __init__(self, sound_path: Path | None = None) -> None:
        self.sound_path = sound_path or resolve_sound_path()
        self._player_cmd = detect_player()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._proc: subprocess.Popen[bytes] | None = None
        self._lock = threading.Lock()

    @property
    def is_playing(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        """Start looping the alarm sound asynchronously."""
        with self._lock:
            if self.is_playing:
                return
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()

    def _loop(self) -> None:
        cmd = [*self._player_cmd, str(self.sound_path)]
        while not self._stop_event.is_set():
            try:
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except OSError:
                break

            with self._lock:
                self._proc = proc

            while proc.poll() is None and not self._stop_event.is_set():
                time.sleep(0.05)

            if self._stop_event.is_set() and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=1.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=1.0)

            with self._lock:
                if self._proc is proc:
                    self._proc = None

    def stop(self) -> None:
        """Immediately stop the looping alarm sound."""
        self._stop_event.set()
        with self._lock:
            proc = self._proc
            if proc is not None and proc.poll() is None:
                proc.terminate()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.5)
        with self._lock:
            self._thread = None
            self._proc = None
