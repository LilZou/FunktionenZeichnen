"""Startpunkt für die gepackten Programme (PyInstaller).

Wie `python -m funktionen_zeichnen`: ohne Angaben öffnet sich das Fenster,
mit `datei.toml --export` wird nur das Bild erzeugt.
"""
import sys

from funktionen_zeichnen.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
