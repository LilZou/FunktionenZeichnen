"""Start: python -m funktionen_zeichnen [diagramm.toml]          → Programmfenster
          python -m funktionen_zeichnen diagramm.toml --export [-o bild.svg]  → nur Bild erzeugen"""

import argparse
import sys
from pathlib import Path

from .datei import DateiFehler, laden


def main() -> int:
    parser = argparse.ArgumentParser(prog="funktionen-zeichnen",
                                     description="Funktionsgraphen für den Unterricht zeichnen.")
    parser.add_argument("datei", type=Path, nargs="?", help="Diagramm-Datei (.toml)")
    parser.add_argument("--export", action="store_true",
                        help="ohne Fenster nur das Bild erzeugen")
    parser.add_argument("-o", "--ausgabe", type=Path,
                        help="Bilddatei (.svg, .pdf oder .png); Standard: gleicher Name als .svg")
    args = parser.parse_args()

    if not (args.export or args.ausgabe):
        from .gui.hauptfenster import main as gui
        return gui([sys.argv[0]] + ([str(args.datei)] if args.datei else []))

    if args.datei is None:
        parser.error("Für --export wird eine Diagramm-Datei gebraucht")
    try:
        diagramm = laden(args.datei)
    except (DateiFehler, OSError) as fehler:
        print(f"Fehler: {fehler}", file=sys.stderr)
        return 1
    ziel = args.ausgabe or args.datei.with_suffix(".svg")
    print(diagramm.speichern(ziel))
    return 0


if __name__ == "__main__":
    sys.exit(main())
