"""Minimal, dark, high-contrast GTK 3.0 GUI for cosmic-timer."""

from __future__ import annotations

import math
import time
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from audio import AlarmPlayer  # noqa: E402
from duration import format_duration, parse_duration  # noqa: E402
from notifier import send_notification  # noqa: E402

CSS = b"""
window {
    background-color: #16181e;
    color: #f3f4f6;
    font-family: "Inter", "Fira Sans", "Cantarell", sans-serif;
}

window.ringing {
    background-color: #361316;
}

.title-label {
    font-size: 13px;
    font-weight: 600;
    color: #9ca3af;
    letter-spacing: 0.04em;
}

.time-display {
    font-size: 56px;
    font-weight: 700;
    color: #f9fafb;
    font-feature-settings: "tnum";
    letter-spacing: 0.03em;
}

.time-display.paused {
    color: #fbbf24;
}

.time-display.ringing {
    color: #ff6b6b;
}

.status-label {
    font-size: 12px;
    color: #9ca3af;
}

.error-label {
    font-size: 12px;
    color: #f87171;
}

entry {
    background-color: #222630;
    color: #f9fafb;
    border: 1px solid #353b4a;
    border-radius: 8px;
    padding: 7px 10px;
    font-size: 13px;
    caret-color: #ff7a33;
}

entry:focus {
    border-color: #ff7a33;
}

button {
    background-image: none;
    background-color: #252a35;
    color: #e5e7eb;
    border: 1px solid #353b4a;
    border-radius: 8px;
    padding: 7px 12px;
    font-size: 13px;
    font-weight: 600;
    box-shadow: none;
}

button:hover {
    background-color: #303746;
}

button.preset-btn {
    padding: 5px 8px;
    font-size: 12px;
}

button.primary-btn {
    background-color: #ff7a33;
    border-color: #ff7a33;
    color: #111318;
}

button.primary-btn:hover {
    background-color: #ff8f52;
}

button.stop-btn {
    background-color: #ef4444;
    border-color: #ef4444;
    color: #ffffff;
    font-size: 15px;
    padding: 10px 18px;
}

button.stop-btn:hover {
    background-color: #f87171;
}

button.snooze-btn {
    background-color: #f59e0b;
    border-color: #f59e0b;
    color: #111318;
    font-size: 15px;
    padding: 10px 18px;
}

button.snooze-btn:hover {
    background-color: #fbbf24;
}

progressbar trough {
    background-color: #252a35;
    border-radius: 4px;
    min-height: 6px;
}

progressbar progress {
    background-color: #ff7a33;
    border-radius: 4px;
    min-height: 6px;
}

progressbar.ringing progress {
    background-color: #ef4444;
}
"""

PRESETS = ("1m", "5m", "10m", "15m", "25m", "45m")


class TimerWindow(Gtk.Window):
    """Compact floating countdown timer window."""

    def __init__(
        self,
        initial_seconds: int | None = None,
        label_text: str = "",
        sound_path: Path | None = None,
        snooze_minutes: int = 5,
    ) -> None:
        super().__init__(title="cosmic-timer")
        self.set_default_size(340, 290)
        self.set_resizable(False)
        self.set_border_width(18)
        self.set_position(Gtk.WindowPosition.CENTER)

        self.player = AlarmPlayer(sound_path=sound_path)
        self.label_text = label_text.strip()
        self.snooze_seconds = max(60, int(snooze_minutes) * 60)

        self.total_seconds = initial_seconds or 300
        self.remaining = float(self.total_seconds)
        self.state = "idle"  # idle | running | paused | ringing
        self._end_monotonic: float | None = None
        self._flash_on = False
        self._tick_id: int | None = None

        self._apply_css()
        self._build_ui()
        self._bind_events()

        if initial_seconds is not None:
            self.start_timer(initial_seconds)
        else:
            self._refresh_ui()

        self._tick_id = GLib.timeout_add(120, self._on_tick)

    def _apply_css(self) -> None:
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        screen = Gdk.Screen.get_default()
        if screen is not None:
            Gtk.StyleContext.add_provider_for_screen(
                screen,
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )

    def _build_ui(self) -> None:
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.add(root)

        # Header / label
        header_text = self.label_text.upper() if self.label_text else "COSMIC TIMER"
        self.header_label = Gtk.Label(label=header_text)
        self.header_label.get_style_context().add_class("title-label")
        root.pack_start(self.header_label, False, False, 0)

        # Big countdown readout
        self.time_label = Gtk.Label(label=format_duration(self.total_seconds))
        self.time_label.get_style_context().add_class("time-display")
        root.pack_start(self.time_label, False, False, 2)

        # Progress bar
        self.progress = Gtk.ProgressBar()
        self.progress.set_fraction(1.0)
        root.pack_start(self.progress, False, False, 0)

        # Status / error
        self.status_label = Gtk.Label(label=f"Sound: {self.player.sound_path.name}")
        self.status_label.get_style_context().add_class("status-label")
        root.pack_start(self.status_label, False, False, 0)

        # Controls stack: normal vs ringing
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)
        root.pack_start(self.stack, False, False, 0)

        # Page 1: Normal controls
        normal_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        entry_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.duration_entry = Gtk.Entry()
        self.duration_entry.set_placeholder_text("10m, 1h30, 90s, 2:30")
        self.duration_entry.connect("activate", self._on_entry_activate)
        entry_row.pack_start(self.duration_entry, True, True, 0)

        self.start_btn = Gtk.Button(label="Start")
        self.start_btn.get_style_context().add_class("primary-btn")
        self.start_btn.connect("clicked", self._on_start_pause_clicked)
        entry_row.pack_start(self.start_btn, False, False, 0)

        self.reset_btn = Gtk.Button(label="Reset")
        self.reset_btn.connect("clicked", self._on_reset_clicked)
        entry_row.pack_start(self.reset_btn, False, False, 0)
        normal_box.pack_start(entry_row, False, False, 0)

        # Preset row
        preset_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        preset_box.set_homogeneous(True)
        for preset in PRESETS:
            btn = Gtk.Button(label=preset)
            btn.get_style_context().add_class("preset-btn")
            btn.connect("clicked", self._on_preset_clicked, preset)
            preset_box.pack_start(btn, True, True, 0)
        normal_box.pack_start(preset_box, False, False, 0)

        self.stack.add_named(normal_box, "normal")

        # Page 2: Ringing controls
        ring_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        ring_box.set_homogeneous(True)

        self.stop_btn = Gtk.Button(label="STOP")
        self.stop_btn.get_style_context().add_class("stop-btn")
        self.stop_btn.connect("clicked", self._on_stop_alarm)
        ring_box.pack_start(self.stop_btn, True, True, 0)

        snooze_min = self.snooze_seconds // 60
        self.snooze_btn = Gtk.Button(label=f"+{snooze_min} min")
        self.snooze_btn.get_style_context().add_class("snooze-btn")
        self.snooze_btn.connect("clicked", self._on_snooze_alarm)
        ring_box.pack_start(self.snooze_btn, True, True, 0)

        self.stack.add_named(ring_box, "ringing")

    def _bind_events(self) -> None:
        self.connect("destroy", self._on_destroy)
        self.connect("key-press-event", self._on_key_press)

    def _on_key_press(self, _widget: Gtk.Widget, event: Gdk.EventKey) -> bool:
        if self.duration_entry.has_focus() and event.keyval == Gdk.KEY_space:
            return False

        if event.keyval == Gdk.KEY_Escape:
            if self.state == "ringing":
                self._on_stop_alarm(None)
                return True
            self.destroy()
            return True

        if event.keyval == Gdk.KEY_space:
            if self.state == "ringing":
                self._on_stop_alarm(None)
            elif self.state in ("running", "paused", "idle"):
                self._on_start_pause_clicked(None)
            return True

        return False

    def _on_preset_clicked(self, _btn: Gtk.Button, preset: str) -> None:
        seconds = parse_duration(preset)
        self.duration_entry.set_text("")
        self.start_timer(seconds)

    def _on_entry_activate(self, _entry: Gtk.Entry) -> None:
        raw = self.duration_entry.get_text().strip()
        if not raw:
            self._on_start_pause_clicked(None)
            return
        try:
            seconds = parse_duration(raw)
        except ValueError as exc:
            self._set_error(str(exc))
            return
        self.duration_entry.set_text("")
        self.start_timer(seconds)

    def _on_start_pause_clicked(self, _btn: Gtk.Button | None) -> None:
        raw = self.duration_entry.get_text().strip()
        if raw and self.state in ("idle", "paused"):
            try:
                seconds = parse_duration(raw)
            except ValueError as exc:
                self._set_error(str(exc))
                return
            self.duration_entry.set_text("")
            self.start_timer(seconds)
            return

        if self.state == "running":
            self.pause_timer()
        elif self.state == "paused":
            self.resume_timer()
        elif self.state == "idle":
            self.start_timer(self.total_seconds)

    def _on_reset_clicked(self, _btn: Gtk.Button) -> None:
        self.player.stop()
        self.state = "idle"
        self.remaining = float(self.total_seconds)
        self._end_monotonic = None
        self._refresh_ui()

    def _on_stop_alarm(self, _btn: Gtk.Button | None) -> None:
        self.player.stop()
        self.state = "idle"
        self.remaining = float(self.total_seconds)
        self._end_monotonic = None
        self.set_keep_above(False)
        self._refresh_ui()

    def _on_snooze_alarm(self, _btn: Gtk.Button) -> None:
        self.player.stop()
        self.set_keep_above(False)
        self.start_timer(self.snooze_seconds)

    def start_timer(self, seconds: int) -> None:
        self.player.stop()
        self.total_seconds = max(1, int(seconds))
        self.remaining = float(self.total_seconds)
        self._end_monotonic = time.monotonic() + self.remaining
        self.state = "running"
        self.set_keep_above(False)
        self._refresh_ui()

    def pause_timer(self) -> None:
        if self._end_monotonic is not None:
            self.remaining = max(0.0, self._end_monotonic - time.monotonic())
        self._end_monotonic = None
        self.state = "paused"
        self._refresh_ui()

    def resume_timer(self) -> None:
        self._end_monotonic = time.monotonic() + self.remaining
        self.state = "running"
        self._refresh_ui()

    def _trigger_alarm(self) -> None:
        self.state = "ringing"
        self.remaining = 0.0
        self._end_monotonic = None
        self._flash_on = True
        self.player.start()
        self.set_keep_above(True)
        self.present()
        title = self.label_text or "Time is up!"
        send_notification(title, "cosmic-timer alarm is ringing.", urgency="critical")
        self._refresh_ui()

    def _on_tick(self) -> bool:
        if self.state == "running" and self._end_monotonic is not None:
            self.remaining = max(0.0, self._end_monotonic - time.monotonic())
            if self.remaining <= 0.0:
                self._trigger_alarm()
            else:
                self._refresh_ui()
        elif self.state == "ringing":
            self._flash_on = not self._flash_on
            win_ctx = self.get_style_context()
            if self._flash_on:
                win_ctx.add_class("ringing")
            else:
                win_ctx.remove_class("ringing")
        return True

    def _set_error(self, message: str) -> None:
        ctx = self.status_label.get_style_context()
        ctx.remove_class("status-label")
        ctx.add_class("error-label")
        self.status_label.set_text(message)

    def _refresh_ui(self) -> None:
        display_secs = int(math.ceil(self.remaining))
        self.time_label.set_text(format_duration(display_secs))

        frac = 0.0 if self.total_seconds <= 0 else max(0.0, min(1.0, self.remaining / self.total_seconds))
        self.progress.set_fraction(frac)

        win_ctx = self.get_style_context()
        time_ctx = self.time_label.get_style_context()
        bar_ctx = self.progress.get_style_context()
        status_ctx = self.status_label.get_style_context()

        status_ctx.remove_class("error-label")
        status_ctx.add_class("status-label")
        time_ctx.remove_class("paused")
        time_ctx.remove_class("ringing")
        bar_ctx.remove_class("ringing")

        if self.state == "ringing":
            win_ctx.add_class("ringing")
            time_ctx.add_class("ringing")
            bar_ctx.add_class("ringing")
            self.status_label.set_text("ALARM RINGING")
            self.stack.set_visible_child_name("ringing")
        else:
            win_ctx.remove_class("ringing")
            self.stack.set_visible_child_name("normal")
            if self.state == "running":
                self.start_btn.set_label("Pause")
                self.status_label.set_text("Running...  (Space: pause)")
            elif self.state == "paused":
                self.start_btn.set_label("Resume")
                time_ctx.add_class("paused")
                self.status_label.set_text("Paused  (Space: resume)")
            else:
                self.start_btn.set_label("Start")
                self.status_label.set_text(f"Sound: {self.player.sound_path.name}")

    def _on_destroy(self, _widget: Gtk.Widget) -> None:
        if self._tick_id is not None:
            GLib.source_remove(self._tick_id)
            self._tick_id = None
        self.player.stop()
        Gtk.main_quit()


def run_gui(
    initial_seconds: int | None = None,
    label_text: str = "",
    sound_path: Path | None = None,
    snooze_minutes: int = 5,
) -> int:
    """Launch the GTK 3 cosmic-timer window."""
    win = TimerWindow(
        initial_seconds=initial_seconds,
        label_text=label_text,
        sound_path=sound_path,
        snooze_minutes=snooze_minutes,
    )
    win.show_all()
    Gtk.main()
    return 0
