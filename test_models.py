"""Run in .venv with locally installed models. No physical microphone required."""
import subprocess
import unittest
from unittest.mock import patch
import numpy as np
from engine import clean, prepare, transcribe, recognizer, chunks
from editor import Editor
from grammar import Grammar


def spoken(text):
    wav = subprocess.check_output(["espeak-ng", "--stdout", "-s", "145", text])
    samples = subprocess.check_output(["ffmpeg", "-loglevel", "error", "-i", "-",
                                       "-ar", "16000", "-f", "s16le", "-"],input=wav)
    return np.frombuffer(samples,dtype="<i2")


class Speech(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = recognizer()
        cls.editor = Editor()
        cls.grammar = Grammar()
        cls.voice = spoken("Please send the meeting notes tomorrow morning.")

    def test_quiet(self):
        weak = (self.voice / 85).astype("<i2")
        self.assertIn("tomorrow",transcribe(self.model,prepare(weak.tobytes(),1)).lower())

    def test_stereo(self):
        stereo = np.column_stack((self.voice,-self.voice))
        self.assertIn("meeting",transcribe(self.model,prepare(stereo.tobytes(),2)).lower())

    def test_pause(self):
        note = np.concatenate([self.voice, np.zeros(16000*4,dtype="<i2"),
                               spoken("The second part is important.")])
        raw = transcribe(self.model,prepare(note.tobytes(),1)).lower()
        self.assertIn("tomorrow",raw)
        self.assertIn("important",raw)

    def test_short(self):
        self.assertIn("hello",transcribe(self.model,prepare(spoken("Hello.").tobytes(),1)).lower())

    def test_long(self):
        audio = np.tile(self.voice,14)
        self.assertTrue(np.array_equal(np.concatenate(list(chunks(audio.astype("float32")))),audio))

    def test_grammar(self):
        for before,after in [
            ("She go to the office every day.", "She goes to the office every day."),
            ("They was working on this yesterday.", "They were working on this yesterday."),
            ("I didn't went to school yesterday.", "I didn't go to school yesterday."),
            ("My brother have two cat.", "My brother has two cats."),
            ("She have a appointment tomorrow.", "She has an appointment tomorrow."),
            ("I have 45 minutes.", "I have 45 minutes."),
            ("I never said that.", "I never said that."),
            ("Email me at user@example.com.", "Email me at user@example.com."),
        ]:
            with self.subTest(before=before):
                self.assertEqual(self.grammar.correct(before),after)

    def test_edits(self):
        cases = [
            ("I want I you want to fix this.", "You want to fix this."),
            ("I want, I, you want to go.", "You want to go."),
            ("I want to I I need to leave.", "I need to leave."),
            ("I was going to, um, could you please do it?", "Could you please do it?"),
            ("We need we should fix this.", "We should fix this."),
            ("Bad Bad grammar.", "Bad grammar."),
            ("It is like like not working.", "It is not working."),
            ("I want you to change it.", "I want you to change it."),
            ("I hope I can make it.", "I hope I can make it."),
            ("It was like a dream.", "It was like a dream."),
            ("Before we leave, I should think I think we need a map.",
             "Before we leave, I think we need a map."),
            ("I think I think you should change it.", "I think you should change it."),
            ("We should, we should leave.", "We should leave."),
            ("I want to, I need to call him.", "I need to call him."),
            ("I think I should try this.", "I think I should try this."),
            ("If the light is green it means you can go.", "If the light is green, it means you can go."),
            ("I should have told you. I think we can change it.", "I should have told you. I think we can change it."),
            ("I think, um, we should meet tomorrow.", "I think we should meet tomorrow."),
            ("It should be, like, a simple thing.", "It should be a simple thing."),
            ("Please call me at 5, no, 6 PM.", "Please call me at 6 PM."),
            ("Send it to John, sorry, I mean Sarah.", "Send it to Sarah."),
            ("Book a flight to Boston. Actually, make that Denver.", "Book a flight to Denver."),
            ("I do not want to cancel, I want to reschedule.", "I do not want to cancel, I want to reschedule."),
            ("No, I did not say that.", "No, I did not say that."),
            ("I like coffee. I like tea.", "I like coffee. I like tea."),
        ]
        with patch("engine.CONFIG") as config:
            config.with_name.return_value.exists.return_value = False
            for raw, expected in cases:
                with self.subTest(raw=raw):
                    self.assertEqual(clean(raw,{},self.editor,self.grammar),expected)
            config.with_name.return_value.exists.return_value = True
            self.assertEqual(clean(cases[0][0],{},self.editor),cases[0][0])


if __name__ == "__main__":
    unittest.main()
