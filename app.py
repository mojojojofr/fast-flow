import math
import os
import sys
import threading
import time
from pathlib import Path

# XWayland lets the background app own the clipboard without taking focus.
os.environ["GDK_BACKEND"] = "x11"
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk
from shortcuts import Shortcut, DEST, has_hold_support

HOLD_PATH = "/io/local/FastFlow/Holds"
HOLD_IFACE = "io.local.FastFlow.Holds"
from backend import Capture, Engine, Overlay, sources
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from streaming import Rolling, combine

PREF = Path.home() / ".config/fast-flow/auto-paste"
SHORTCUT = "Ctrl + Alt + Space"
GLib.set_application_name("Fast Flow")


class Flow(Adw.Application):
    capture = None
    busy = False
    auto = False
    held = False
    down = None
    mouse_seen = 0
    locked = False

    def __init__(self):
        super().__init__(application_id="io.local.FastFlow",
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.engine = Engine()
        self.overlay = Overlay()
        self.jobs = deque()
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.generation = 0
        self.tail = None
        self.raw_text = ""

    def do_startup(self):
        Adw.Application.do_startup(self)
        self.hold()
        self.engine.warm()
        self.get_dbus_connection().signal_subscribe(
            "org.gnome.Shell", HOLD_IFACE, "Input", HOLD_PATH, None, 0, self.shell_input)
        self.get_dbus_connection().signal_subscribe(
            "org.gnome.ScreenSaver", "org.gnome.ScreenSaver", "ActiveChanged",
            "/org/gnome/ScreenSaver", None, Gio.DBusSignalFlags.NONE, self.lock_changed)
        self.overlay.send("off")
        self.window = Adw.ApplicationWindow(application=self, title="Fast Flow",
                                            default_width=460, default_height=540,
                                            hide_on_close=True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.window.set_content(box)
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(title="Fast Flow"))
        box.append(header)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14,
                       margin_start=26, margin_end=26, margin_bottom=24)
        box.append(body)
        body.append(Gtk.Label(label="English   ·   Parakeet + GECToR   ·   On device",
                              css_classes=["dim-label", "caption"]))
        self.wave = Gtk.DrawingArea(content_height=66)
        self.wave.set_draw_func(self.draw)
        self.levels = [0.] * 51
        body.append(self.wave)
        self.status = Gtk.Label(label="Ready to dictate", css_classes=["title-2"],
                                wrap=True, justify=Gtk.Justification.CENTER)
        body.append(self.status)
        actions = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        self.button = Gtk.Button()
        self.button.connect("clicked", lambda *_: self.toggle(False))
        actions.append(self.button)
        self.cancel = Gtk.Button(label="Discard", css_classes=["pill"])
        self.cancel.connect("clicked", lambda *_: self.stop(True))
        actions.append(self.cancel)
        body.append(actions)
        self.hotkey = Gtk.Label(label="Connecting shortcut…", css_classes=["heading"], wrap=True)
        body.append(self.hotkey)
        body.append(Gtk.Label(label=SHORTCUT + "    ·    Toggle recording",
                              css_classes=["dim-label"]))
        group = Adw.PreferencesGroup()
        self.mic_path = PREF.with_name("microphone")
        self.devices = [None]
        self.mic = Adw.ComboRow(title="Microphone")
        self.refresh_devices()
        self.mic.connect("notify::selected", self.device_changed)
        group.add(self.mic)
        self.switch = Adw.SwitchRow(title="Paste after toggle dictation",
                                    subtitle="Hold-to-talk pastes automatically. If no app takes the text, you can copy it.",
                                    active=PREF.exists())
        self.switch.connect("notify::active", self.preference)
        group.add(self.switch)
        self.verbatim = PREF.with_name("verbatim")
        cleanup = Adw.SwitchRow(title="Clean up speech",
                                subtitle="Fix grammar, trim fillers and resolve clear corrections.",
                                active=not self.verbatim.exists())
        cleanup.connect("notify::active", self.cleanup_changed)
        group.add(cleanup)
        body.append(group)
        row = Gtk.Box(spacing=6)
        row.append(Gtk.Label(label="Latest transcript", css_classes=["heading"],
                             hexpand=True, xalign=0))
        self.copy = Gtk.Button(icon_name="edit-copy-symbolic", tooltip_text="Copy",
                               css_classes=["flat"], sensitive=False)
        self.copy.connect("clicked", lambda *_: self.copy_text())
        self.original = Gtk.ToggleButton(label="Original", sensitive=False,
                                         tooltip_text="Show the transcript before cleanup")
        self.original.connect("toggled", self.compare)
        row.append(self.original)
        row.append(self.copy)
        clear = Gtk.Button(icon_name="edit-clear-all-symbolic", tooltip_text="Clear transcript",
                           css_classes=["flat"])
        clear.connect("clicked", lambda *_: self.set_text("", ""))
        row.append(clear)
        body.append(row)
        scroll = Gtk.ScrolledWindow(vexpand=True, min_content_height=100,
                                    css_classes=["card"])
        self.view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=14,
                                 right_margin=14, top_margin=12, bottom_margin=12)
        self.view.get_buffer().connect("changed", lambda b: self.copy.set_sensitive(
            b.get_char_count() > 0))
        scroll.set_child(self.view)
        body.append(scroll)
        self.controls()
        self.window.connect("notify::is-active", self.focus_changed)

        self.shortcut = None
        self.retry = None
        self.check = None
        if has_hold_support():
            self.watch = Gio.bus_watch_name_on_connection(
                self.get_dbus_connection(), DEST, Gio.BusNameWatcherFlags.AUTO_START,
                lambda *_: self.connect_shortcut(), lambda *_: self.shortcut_lost())
        else:
            self.hotkey.set_label("Use the toggle shortcut on this desktop")
        if os.environ.get("WATCHDOG_USEC"):
            GLib.timeout_add_seconds(10, self.heartbeat)

    def heartbeat(self):
        import socket
        address = os.environ["NOTIFY_SOCKET"]
        if address.startswith("@"):
            address = "\0" + address[1:]
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
            sock.setblocking(False)
            try:
                sock.sendto(b"WATCHDOG=1", address)
            except OSError as error:
                print(error, file=sys.stderr)
        return True

    def connect_shortcut(self):
        if self.retry:
            GLib.source_remove(self.retry)
            self.retry = None
        if self.shortcut:
            return
        try:
            self.shortcut = Shortcut(self.hold_key, self.shortcut_status)
            self.check = GLib.timeout_add_seconds(25, self.shortcut_lost)
        except GLib.Error as error:
            print(error, file=sys.stderr)
            self.shortcut_lost()

    def shortcut_status(self, message):
        if not message.startswith("Hold ") or message == "Hold shortcut unavailable":
            self.shortcut_lost()
            return
        if self.check:
            GLib.source_remove(self.check)
            self.check = None
        self.hotkey.set_label(message)
        print(message)

    def shortcut_lost(self):
        if self.check:
            GLib.source_remove(self.check)
            self.check = None
        if self.shortcut:
            self.shortcut.bus.close(None, None, None)
            self.shortcut = None
        if self.down == "key":
            self.hold_key(False)
        self.hotkey.set_label("Reconnecting shortcut…")
        if not self.retry:
            self.retry = GLib.timeout_add_seconds(10, self.connect_shortcut)

    def refresh_devices(self):
        self.refreshing = True
        available = sources()
        self.devices = [None, *available]
        selected = self.mic_path.read_text().strip() if self.mic_path.exists() else None
        self.mic.set_model(Gtk.StringList.new(["System default", *available.values()]))
        self.mic.set_selected(self.devices.index(selected) if selected in self.devices else 0)
        self.refreshing = False

    def device_changed(self, row, *_):
        if self.refreshing:
            return
        selected = self.devices[row.get_selected()]
        self.mic_path.parent.mkdir(parents=True, exist_ok=True)
        if selected:
            self.mic_path.write_text(selected)
        else:
            self.mic_path.unlink(missing_ok=True)

    def cleanup_changed(self, row, *_):
        self.verbatim.parent.mkdir(parents=True, exist_ok=True)
        if row.get_active():
            self.verbatim.unlink(missing_ok=True)
        else:
            self.verbatim.touch()

    def shell_input(self, connection, sender, path, interface, signal, params):
        action, = params.unpack()
        if action == "key-up":
            self.hold_key(False)
        elif action == "mouse-alive" and self.down == "mouse":
            self.mouse_seen = time.monotonic()
        elif action in ("mouse-down", "mouse-up"):
            self.hold_key(action == "mouse-down", "mouse")

    def watch_keys(self, active):
        self.get_dbus_connection().emit_signal(
            "org.gnome.Shell", HOLD_PATH, HOLD_IFACE, "Watch", GLib.Variant("(b)", (active,)))

    def hold_key(self, down, source="key"):
        if down:
            if self.locked or self.down or (self.capture and not self.tail):
                return
            if self.tail:
                self.stop(False)
            self.down = source
            if source == "key":
                self.watch_keys(True)
            else:
                self.mouse_seen = time.monotonic()
            self.toggle(True, held=True)
            if not self.capture:
                self.reset_hold()
        elif self.down == source:
            self.reset_hold()
            if self.capture and self.held:
                # Drain the final microphone samples once, even if both the
                # shell and the portal report the same release.
                self.tail = GLib.timeout_add(100, self.end_hold)

    def reset_hold(self):
        if self.down == "key":
            self.watch_keys(False)
        self.down = None

    def end_hold(self):
        self.tail = None
        if self.capture and self.held:
            self.stop(False)


    def lock_changed(self, connection, sender, path, interface, signal, params):
        self.locked = params.unpack()[0]
        if self.locked:
            self.generation += 1
            self.jobs.clear()
            self.overlay.send("off")
            self.reset_hold()
            self.auto = False
            if self.capture:
                self.stop(True)

    def focus_changed(self, *_):
        if self.window.is_active():
            self.generation += 1
            self.auto = False

    def preference(self, row, *_):
        if row.get_active():
            PREF.parent.mkdir(parents=True, exist_ok=True)
            PREF.touch()
        else:
            PREF.unlink(missing_ok=True)
            self.auto = False

    def draw(self, area, cr, width, height):
        cr.set_line_width(4)
        cr.set_line_cap(1)
        cr.set_source_rgb(*((.91,.28,.28) if self.capture else (.17,.61,.52)))
        for i, level in enumerate(self.levels):
            x = width/2 + (i-25)*7
            amp = level * 27 if self.capture else (2+15*math.sin(i*1.7)**2)*math.exp(-((i-25)/13)**2)
            cr.move_to(x, height/2-amp)
            cr.line_to(x, height/2+amp+.5)
            cr.stroke()

    def controls(self):
        on = bool(self.capture)
        self.button.set_label("Stop and copy" if on else "Start dictation")
        self.button.set_css_classes(["pill", "destructive-action" if on else "suggested-action"])
        self.mic.set_sensitive(not on)
        self.cancel.set_visible(on)
        self.wave.queue_draw()

    def do_command_line(self, line):
        args = line.get_arguments()[1:]
        if args == ["toggle"]:
            self.toggle(True)
        elif args == ["cancel"] and self.capture:
            self.stop(True)
        elif args == ["quit"]:
            self.quit()
        elif not args:
            self.refresh_devices()
            self.window.present()
        return 0

    def report(self, message, mode=None):
        self.status.set_label(message)
        if mode:
            self.overlay.send(mode)

    def do_activate(self):
        self.window.present()

    def toggle(self, shortcut, held=False):
        if self.capture:
            self.auto &= shortcut
            self.stop(False)
            return
        self.held = held
        self.auto = shortcut and (held or self.switch.get_active()) and not self.window.is_active()
        try:
            device = self.devices[self.mic.get_selected()]
            if device and device not in sources():
                self.refresh_devices()
                device = None
            self.rolling = Rolling(self.pool, self.engine)
            self.capture = Capture(device, channels=2, rolling=self.rolling)
        except OSError as error:
            self.report(str(error), "mic")
            return
        self.start = time.monotonic()
        self.controls()
        self.report("Listening…", "listen")
        self.timer = GLib.timeout_add(40, self.tick)

    def tick(self):
        if self.capture.process.poll() is not None:
            self.stop(True)
            self.report("Microphone unavailable. Choose another input.", "mic")
            return False
        seconds = int(time.monotonic() - self.start)
        if self.down == "mouse" and time.monotonic() - self.mouse_seen > 1:
            self.hold_key(False, "mouse")
        if self.held and seconds >= 300:
            self.reset_hold()
            self.auto = False
            self.stop(False)
            return False
        self.status.set_label(f"Listening   {seconds//60:02}:{seconds%60:02}")
        level = self.capture.level
        self.overlay.send("listen", level)
        self.levels = self.levels[1:] + [level]
        self.wave.queue_draw()
        return True

    def stop(self, discard):
        self.reset_hold()
        if self.tail:
            GLib.source_remove(self.tail)
            self.tail = None
        GLib.source_remove(self.timer)
        pcm = self.capture.stop()
        self.capture = None
        self.held = False
        self.levels = [0.] * 51
        self.controls()
        if discard or len(pcm) < 6400:
            self.rolling.cancel()
            self.report("Discarded" if discard else "Recording too short",
                        "off" if discard else "empty")
            return
        self.jobs.append((self.rolling.finish(pcm), self.auto, self.generation))
        self.rolling = None
        self.report("Transcribing…", "work")
        self.next_job()

    def next_job(self):
        if self.busy or not self.jobs:
            return
        self.busy = True
        parts, self.paste_requested, self.job_generation = self.jobs.popleft()
        threading.Thread(target=self.transcribe, args=(parts,), daemon=True).start()

    def transcribe(self, parts):
        try:
            GLib.idle_add(self.finish, *combine(parts), None)
        except Exception as error:
            GLib.idle_add(self.finish, "", "", False, str(error))

    def compare(self, button):
        buf = self.view.get_buffer()
        if button.get_active():
            self.edited = buf.props.text
            buf.set_text(self.raw_text)
        else:
            buf.set_text(self.edited)
        self.view.set_editable(not button.get_active())

    def set_text(self, text, raw):
        self.original.set_active(False)
        self.original.set_sensitive(bool(raw))
        self.raw_text = raw
        self.view.get_buffer().set_text(text)

    def copy_text(self):
        buf = self.view.get_buffer()
        self.window.get_clipboard().set(buf.props.text)
        Gdk.Display.get_default().flush()
        if not self.capture:
            self.status.set_label("Copied to clipboard")

    def finish(self, text, raw, silent, error):
        if text:
            self.set_text(text, raw)
            if self.paste_requested and self.job_generation == self.generation:
                GLib.timeout_add(20, self.send_paste, text)
                return
            self.copy_text()
            if not self.capture:
                self.overlay.send("done")
        elif not self.capture:
            if error:
                self.report(error, "error")
            elif silent:
                self.report("No mic signal. Check the selected input.", "mic")
            else:
                self.report("Audio received, but no words recognized.", "empty")
        self.complete()

    def send_paste(self, text):
        if self.down or self.capture:
            return True
        if self.job_generation == self.generation:
            self.overlay.send("deliver", text=text)
            if not self.capture:
                self.status.set_label("Dictation ready")
            GLib.timeout_add(200, self.complete)
            return False
        elif not self.capture:
            self.overlay.send("off")
        self.complete()
        return False

    def complete(self):
        self.busy = False
        if self.jobs and not self.capture:
            self.report("Transcribing…", "work")
        self.next_job()

    def do_shutdown(self):
        if self.capture:
            self.capture.stop()
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.overlay.close()
        self.engine.close()
        Adw.Application.do_shutdown(self)


if __name__ == "__main__":
    sys.exit(Flow().run(sys.argv))
