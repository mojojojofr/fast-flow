import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from fetch_models import download


class DownloadTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.target = Path(directory.name) / "model"
        self.expected = hashlib.sha256(b"whole").hexdigest()
        self.part = self.target.with_name(f".model.{self.expected}.part")

    def run_download(self):
        download(self.target, "https://example.invalid/model", self.expected)

    @patch("fetch_models.subprocess.run")
    def test_interruption_then_resume(self, run):
        def curl(command, **kwargs):
            if "--continue-at" not in command:
                self.part.write_bytes(b"wh")
                raise subprocess.CalledProcessError(18, command)
            self.assertEqual(self.part.read_bytes(), b"wh")
            self.part.write_bytes(b"whole")
            return subprocess.CompletedProcess(command, 0)
        run.side_effect = curl
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_download()
        self.assertFalse(self.target.exists())
        self.run_download()
        self.assertEqual(self.target.read_bytes(), b"whole")

    @patch("fetch_models.subprocess.run")
    def test_corrupt_prefix_and_bad_download(self, run):
        self.target.write_bytes(b"old")
        self.part.write_bytes(b"bad")
        run.return_value = subprocess.CompletedProcess([], 33)
        with self.assertRaises(ValueError):
            self.run_download()
        self.assertEqual(run.call_count, 2)
        self.assertFalse(self.part.exists())
        self.assertEqual(self.target.read_bytes(), b"old")


if __name__ == "__main__":
    unittest.main()
