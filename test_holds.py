"""Hold and release transitions without using the real microphone."""
import unittest
from unittest.mock import Mock
from gi.repository import GLib
from app import Flow


class Recorder:
    hold_key = Flow.hold_key
    reset_hold = Flow.reset_hold
    shell_input = Flow.shell_input
    end_hold = Flow.end_hold
    tick = Flow.tick
    down = tail = capture = None
    locked = False
    held = False
    stops = 0

    def __init__(self):
        self.watch_keys = Mock()

    def toggle(self, shortcut, held):
        self.held = held
        self.capture = Mock()
        self.capture.process.poll.return_value = None

    def stop(self, discard):
        if self.tail:
            GLib.source_remove(self.tail)
            self.tail = None
        self.capture = None
        self.held = False
        self.stops += 1
        self.reset_hold()

    def event(self, action):
        self.shell_input(None, None, None, None, None, GLib.Variant("(s)", (action,)))


class HoldTests(unittest.TestCase):
    def drain(self):
        loop = GLib.MainLoop()
        GLib.timeout_add(145, loop.quit)
        loop.run()

    def test_missing_portal_release(self):
        r = Recorder()
        r.hold_key(True)
        r.hold_key(True)
        r.event("key-up")
        r.hold_key(False)
        self.drain()
        self.assertEqual(r.stops, 1)
        self.assertIsNone(r.down)
        r.watch_keys.assert_called_with(False)

    def test_mouse_and_keyboard_are_independent(self):
        r = Recorder()
        r.event("mouse-down")
        r.hold_key(False)
        r.hold_key(True)
        self.assertEqual(r.down, "mouse")
        r.event("mouse-up")
        r.hold_key(True)
        self.assertEqual(r.stops, 1)
        r.event("mouse-up")
        self.assertEqual(r.down, "key")
        r.hold_key(False)
        self.drain()
        self.assertEqual(r.stops, 2)

    def test_toggle_and_lock(self):
        r = Recorder()
        r.locked = True
        r.event("mouse-down")
        self.assertIsNone(r.capture)
        r.locked = False
        r.toggle(False, False)
        r.hold_key(True)
        r.hold_key(False)
        self.assertFalse(r.held)
        self.assertIsNone(r.down)

    def test_mouse_timeout(self):
        import time
        r = Recorder()
        r.event("mouse-down")
        r.start = time.monotonic()
        r.mouse_seen -= 2
        r.status = r.overlay = r.wave = Mock()
        r.levels = [0.]
        r.tick()
        self.drain()
        self.assertEqual(r.stops, 1)


if __name__ == "__main__":
    unittest.main()
