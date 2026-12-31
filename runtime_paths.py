"""Separate Ubuntu package data from a standalone installation."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PACKAGED = ROOT == Path("/usr/lib/fast-flow")
DATA = Path.home() / ".local/share/fast-flow-deb" if PACKAGED else ROOT
