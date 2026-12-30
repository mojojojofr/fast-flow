import json
from pathlib import Path
import subprocess as sp
import threading
from streaming import Meter

ROOT = Path(__file__).resolve().parent


class Engine:
    process = None

    def warm(self):
        if self.process is not None and self.process.poll() is not None:
            self.close()
        if self.process is None:
            self.process = sp.Popen([ROOT / ".venv/bin/python", ROOT / "engine.py"],
                                    stdin=sp.PIPE, stdout=sp.PIPE)

    def decode(self, pcm, channels=1):
        # The UI watchdog cannot see a blocked model pipe. Retry the same
        # in-memory audio once in a fresh worker, without duplicating a paste.
        timeout = max(20, len(pcm) / (32000 * channels) + 10)
        for attempt in range(2):
            self.warm()
            p = self.process
            timer = threading.Timer(timeout, p.kill)
            timer.daemon = True
            timer.start()
            try:
                p.stdin.write(f"{len(pcm)} {channels}\n".encode())
                p.stdin.write(pcm)
                p.stdin.flush()
                reply = p.stdout.readline()
            except BrokenPipeError:
                reply = b""
            finally:
                timer.cancel()
            if reply.endswith(b"\n"):
                break
            self.close()
        else:
            raise RuntimeError("Speech worker failed twice. Check the installed models.")
        data = json.loads(reply)
        if "error" in data:
            raise RuntimeError(data["error"])
        self.raw = data["raw"]
        self.silent = data["silent"]
        return data["text"]

    def close(self):
        if self.process:
            if self.process.poll() is None:
                self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except sp.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            try:
                self.process.stdin.close()
            except BrokenPipeError:
                pass
            self.process.stdout.close()
            self.process = None


class Capture:
    level = 0

    def __init__(self, device=None, channels=1, rolling=None):
        self.rolling = rolling
        self.meter = Meter()
        self.channels = channels
        self.data = bytearray()
        self.process = sp.Popen([
            "parec", "--raw", "--rate=16000", f"--channels={channels}",
            *([f"--device={device}"] if device else []),
            "--format=s16le", "--latency-msec=20", "--client-name=Fast Flow"
        ], stdout=sp.PIPE, stderr=sp.PIPE)
        self.reader = threading.Thread(target=self.read, daemon=True)
        self.reader.start()

    def read(self):
        while chunk := self.process.stdout.read(640*self.channels):
            self.data.extend(chunk)
            self.level = self.meter.update(chunk)
            if self.rolling:
                self.rolling.add(self.data, self.meter)

    def stop(self):
        p = self.process
        p.terminate()
        try:
            p.wait(timeout=1)
        except sp.TimeoutExpired:
            p.kill()
            p.wait()
        self.reader.join()
        p.stdout.close()
        p.stderr.close()
        return self.data


def paste():
    """Ask the local compositor for a single Ctrl+V. No screen or audio streams."""
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    name = "org.gnome.Mutter.RemoteDesktop"

    def call(path, interface, method, args=None):
        return bus.call_sync(name, path, interface, method, args, None,
                             Gio.DBusCallFlags.NONE, 1500, None)

    path = call("/org/gnome/Mutter/RemoteDesktop", name, "CreateSession").unpack()[0]
    interface = name + ".Session"
    try:
        call(path, interface, "Start")
        for key, down in [(65507, True), (118, True), (118, False), (65507, False)]:
            call(path, interface, "NotifyKeyboardKeysym", GLib.Variant("(ub)", (key, down)))
    finally:
        call(path, interface, "Stop")

class Overlay:
    process = None

    def send(self, mode, level=0, text=""):
        if not self.process or self.process.poll() is not None:
            self.process = sp.Popen(["/usr/bin/python3", ROOT / "indicator.py"],
                                    stdin=sp.PIPE, text=True, bufsize=1)
        try:
            self.process.stdin.write(json.dumps([mode, round(level,3), text]) + "\n")
        except BrokenPipeError:
            self.process = None

    def close(self):
        if self.process:
            self.process.stdin.close()


def sources():
    try:
        raw = sp.check_output(["pactl", "-f", "json", "list", "sources"], timeout=2)
        return {s["name"]:s["description"] for s in json.loads(raw)
                if not s["name"].endswith(".monitor")}
    except (OSError, sp.SubprocessError, ValueError):
        return {}
