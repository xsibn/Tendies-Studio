"""Paths shared by the source checkout and the packaged application."""
from pathlib import Path
import sys

ROOT = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[1]))
ASSETS = ROOT / 'assets'
DOCS = ROOT / 'docs'
