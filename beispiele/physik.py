"""Beispiel Physik: v-t-Diagramm, abschnittsweise, unterschiedliche Achsenskalierung.

x-Achse in 1er-Schritten, y-Achse in 10er-Schritten – das Gitter bleibt trotzdem quadratisch.
"""

from pathlib import Path

from funktionen_zeichnen import Achse, Diagramm

AUSGABE = Path(__file__).resolve().parent.parent / "ausgabe"

d = Diagramm(
    x=Achse(0, 10, schritt=1, subschritt=0.5, beschriftung="$t$ in s"),
    y=Achse(0, 40, schritt=10, subschritt=5, beschriftung=r"$v$ in $\frac{\mathrm{m}}{\mathrm{s}}$"),
)
farbe = "#c0392b"
# Abschnittsweise: beschleunigen, gleichförmig fahren, bremsen
d.funktion("10x", von=0, bis=3, farbe=farbe)
d.funktion("30", von=3, bis=7, farbe=farbe)
d.funktion("30 - 15(x-7)", von=7, bis=9, farbe=farbe)

for endung in ("svg", "png"):
    print(d.speichern(AUSGABE / f"physik.{endung}"))
