"""Fetch the exact public model revisions and check every file before use."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile


def verify(path, expected):
    if not path.is_file():
        return False
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest() == expected


def fetch(root, item):
    group, name, url, expected = item
    target = root / group / Path(name).name
    target.parent.mkdir(parents=True, exist_ok=True)
    if not verify(target, expected):
        with tempfile.TemporaryDirectory(dir=target.parent) as directory:
            part = Path(directory) / "download"
            subprocess.run(["curl", "--proto", "=https", "--proto-redir", "=https",
                            "-fsSL", "--retry", "4", url, "-o", part], check=True)
            if not verify(part, expected):
                raise ValueError(f"Checksum mismatch for {target}")
            part.replace(target)
    print(f"Verified {group}/{target.name}", flush=True)


if __name__ == "__main__":
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "models")
    files = json.loads(Path(__file__).with_name("models.lock").read_text())
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda item: fetch(root, item), files))
