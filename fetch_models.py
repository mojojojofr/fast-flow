"""Fetch the exact public model revisions and check every file before use."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys


def verify(path, expected):
    if not path.is_file():
        return False
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest() == expected


def download(target, url, expected):
    # Preserve interrupted transfers. Never expose partial data to the engine.
    part = target.with_name(f".{target.name}.{expected}.part")
    if not verify(part, expected):
        resume = part.exists() and part.stat().st_size > 0
        command = ["curl", "--proto", "=https", "--proto-redir", "=https",
                   "-fsSL", "--connect-timeout", "30", "--speed-limit", "512",
                   "--speed-time", "120", "--retry", "4", url, "-o", str(part)]
        print(f"Downloading {target.name}", flush=True)
        if resume:
            result = subprocess.run(command + ["--continue-at", "-"])
            # A server may reject Range, or the saved prefix may be corrupt.
            if result.returncode not in (0, 22, 33, 36):
                result.check_returncode()
        if not resume or not verify(part, expected):
            part.unlink(missing_ok=True)
            subprocess.run(command, check=True)
        if not verify(part, expected):
            part.unlink(missing_ok=True)
            raise ValueError(f"Checksum mismatch for {target}")
    part.replace(target)


def fetch(root, item):
    group, name, url, expected = item
    target = root / group / Path(name).name
    target.parent.mkdir(parents=True, exist_ok=True)
    if not verify(target, expected):
        download(target, url, expected)
    print(f"Verified {group}/{target.name}", flush=True)


if __name__ == "__main__":
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "models")
    files = json.loads(Path(__file__).with_name("models.lock").read_text())
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda item: fetch(root, item), files))
