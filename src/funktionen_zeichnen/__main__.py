"""Kommandozeile: python -m funktionen_zeichnen diagramm.toml [-o bild.svg]"""

import argparse
import sys
from pathlib import Path

from .datei import DateiFehler, laden


def main() -> int:
    parser = argparse.ArgumentParser(prog="funktionen-zeichnen",
                                     description="Zeichnet ein Diagramm aus einer TOML-Datei.")
    parser.add_argument("datei", type=Path, help="Diagramm-Datei (.toml)")
    parser.add_argument("-o", "--ausgabe", type=Path,
                        help="Bilddatei (.svg, .pdf oder .png); Standard: gleicher Name als .svg")
    args = parser.parse_args()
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
