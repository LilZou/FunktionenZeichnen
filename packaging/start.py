"""Startpunkt für die gepackten Programme (PyInstaller).

Wie `python -m funktionen_zeichnen`: ohne Angaben öffnet sich das Fenster,
mit `datei.toml --export` wird nur das Bild erzeugt.
"""
import sys

# matplotlib lädt die Ausgabeformate erst beim Speichern nach Namen. PyInstaller sieht das nicht
# und ließe sie weg („No module named matplotlib.backends.backend_svg“). Deshalb hier ausdrücklich:
import matplotlib.backends.backend_pdf  # noqa: F401
import matplotlib.backends.backend_svg  # noqa: F401

from funktionen_zeichnen.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
