"""Beispiel: gebrochenrationale Funktion mit eingezeichneten Polstellen (senkrechte Asymptoten)."""

from pathlib import Path

from funktionen_zeichnen import Achse, Diagramm

AUSGABE = Path(__file__).resolve().parent.parent / "ausgabe"

d = Diagramm(x=Achse(-5, 5, subschritt=0.5), y=Achse(-4, 4, subschritt=0.5, beschriftung="$y$"))
d.funktion("2x/(x^2-4)", polstellen_linie=True, beschriftung="$K_f$", beschriftung_x=3)
d.funktion("tan(x)", polstellen_linie=True, von=-5, bis=5, farbe="#1e8449", staerke_pt=1.2)

for endung in ("pdf", "png"):
    print(d.speichern(AUSGABE / f"polstellen.{endung}"))
