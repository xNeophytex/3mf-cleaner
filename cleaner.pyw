"""Startskript ohne Konsolenfenster: Doppelklick öffnet das Fenster (Windows: läuft mit pythonw)."""
import sys

from threemf_cleaner.cli import main

if __name__ == "__main__":
    sys.exit(main())
