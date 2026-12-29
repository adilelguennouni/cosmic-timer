"""Unit tests for duration parsing/formatting and alarm WAV generation."""

import sys
import tempfile
import unittest
import wave
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

from audio import generate_default_alarm  # noqa: E402
from duration import format_duration, parse_duration  # noqa: E402


class TestDuration(unittest.TestCase):
    def test_bare_integer_is_minutes(self) -> None:
        self.assertEqual(parse_duration("10"), 600)
        self.assertEqual(parse_duration("1"), 60)

    def test_units(self) -> None:
        self.assertEqual(parse_duration("90s"), 90)
        self.assertEqual(parse_duration("5m"), 300)
        self.assertEqual(parse_duration("2h"), 7200)
        self.assertEqual(parse_duration("1h30m"), 5400)
        self.assertEqual(parse_duration("1h 5m 10s"), 3910)
        self.assertEqual(parse_duration("1h30"), 5400)

    def test_clock_formats(self) -> None:
        self.assertEqual(parse_duration("2:30"), 150)
        self.assertEqual(parse_duration("1:02:03"), 3723)

    def test_invalid_inputs(self) -> None:
        for bad in ("", "0", "0s", "abc", "1:75", "10x", "5m foo"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    parse_duration(bad)

    def test_format(self) -> None:
        self.assertEqual(format_duration(0), "00:00")
        self.assertEqual(format_duration(65), "01:05")
        self.assertEqual(format_duration(3661), "01:01:01")
        self.assertEqual(format_duration(-5), "00:00")


class TestAudio(unittest.TestCase):
    def test_generate_default_alarm_valid_wav(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "alarm.wav"
            result = generate_default_alarm(wav_path)
            self.assertTrue(result.is_file())
            self.assertGreater(result.stat().st_size, 10_000)
            with wave.open(str(result), "rb") as wf:
                self.assertEqual(wf.getnchannels(), 1)
                self.assertEqual(wf.getsampwidth(), 2)
                self.assertEqual(wf.getframerate(), 44100)
                self.assertGreater(wf.getnframes(), 44100)


if __name__ == "__main__":
    unittest.main()
