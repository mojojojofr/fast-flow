import os
import subprocess as sp
import time
import unittest
from unittest.mock import patch, Mock
from backend import Capture, Engine
from engine import clean
from streaming import Rolling, Meter, combine
from concurrent.futures import ThreadPoolExecutor
from cleanup import tidy


class Tests(unittest.TestCase):
    def test_cleanup(self):
        cases = [
            ("Um, I I want to, I want to go.", "I want to go."),
            ("Uh, send the the report.", "Send the report."),
            ("Meet on Monday, sorry, Tuesday.", "Meet on Tuesday."),
            ("I had had a very very long day.", "I had had a very very long day."),
            ("Um, uh.", ""),
            ("The code is 4 4 7.", "The code is 4 4 7."),
        ]
        for before, after in cases:
            self.assertEqual(tidy(before), after)

    def test_audio_meter(self):
        meter = Meter()
        self.assertEqual(meter.update(bytes(1280)),0)
        self.assertGreater(meter.update(b"\x00\x10"*640),.5)
        self.assertEqual(meter.update(bytes(1280)),0)

    def test_background_batches(self):
        engine = Mock(raw="raw",silent=False)
        engine.decode.return_value = "words"
        data = bytearray()
        meter = Meter()
        with ThreadPoolExecutor(1) as pool:
            rolling = Rolling(pool, engine)
            for i in range(1250):
                frame = (i+100).to_bytes(2,"little")*640 if not 270<i<310 else bytes(1280)
                data.extend(frame)
                meter.update(frame)
                rolling.add(data,meter)
            self.assertGreaterEqual(len(rolling.parts),2)
            parts = rolling.finish(data)
            self.assertEqual(combine(parts)[0].split(),["words"]*len(parts))
            reconstructed = b"".join(call.args[0] for call in engine.decode.call_args_list)
            self.assertEqual(data,reconstructed)

    def test_worker_recovery(self):
        broken, healthy = Mock(), Mock()
        broken.stdout.readline.return_value = b""
        healthy.stdout.readline.return_value = b'{"text":"Recovered","raw":"Recovered","silent":false}\n'
        broken.poll.return_value = healthy.poll.return_value = None
        engine = Engine()
        with patch("backend.sp.Popen", side_effect=[broken,healthy]):
            self.assertEqual(engine.decode(b"1234"), "Recovered")
            self.assertEqual(broken.stdin.write.call_args_list, healthy.stdin.write.call_args_list)
            broken.terminate.assert_called_once()
            engine.close()

    def test_dictionary(self):
        self.assertEqual(clean("  Fast   flow is flowing. ", {"fast flow": "Fast Flow", "flow": "Flow"}),
                         "Fast Flow is flowing.")
        self.assertEqual(clean("space spacecraft", {"space":"room"}), "room spacecraft")

    @unittest.skipUnless(os.environ.get("FLOW_AUDIO_TEST"), "requires model and PulseAudio")
    def test_virtual_mic(self):
        name = "fast_flow_test_" + str(os.getpid())
        module = sp.check_output(["pactl", "load-module", "module-null-sink",
                                  "sink_name=" + name], text=True).strip()
        engine = Engine()
        try:
            with patch.dict(os.environ, PULSE_SOURCE=name + ".monitor"):
                capture = Capture(channels=2)
            try:
                time.sleep(.4)
                wav = sp.check_output(["espeak-ng", "--stdout", "-s", "145",
                                       "Please send the meeting notes tomorrow morning."])
                sp.run(["paplay", "--device=" + name], input=wav, check=True)
                time.sleep(.5)
            finally:
                pcm = capture.stop()
            self.assertGreater(len(pcm), 32000)
            start = time.monotonic()
            transcript = engine.decode(pcm, channels=2)
            print(f"{len(pcm)/64000:.1f}s audio, {time.monotonic()-start:.2f}s cold decode", transcript)
            self.assertIn("tomorrow", transcript.lower())
            start = time.monotonic()
            self.assertEqual(engine.decode(pcm, channels=2), transcript)
            print(f"{time.monotonic()-start:.2f}s warm decode")
            self.assertEqual(engine.decode(bytes(64000)), "")
        finally:
            engine.close()
            sp.run(["pactl", "unload-module", module], check=True)


if __name__ == "__main__":
    unittest.main()
