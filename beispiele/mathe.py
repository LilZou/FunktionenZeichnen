"""Beispiel Mathe: Parabel, Gerade, Hyperbel mit Polstelle."""

from pathlib import Path

from funktionen_zeichnen import Achse, AchsenStil, Diagramm

AUSGABE = Path(__file__).resolve().parent.parent / "ausgabe"

d = Diagramm(
    x=Achse(-4, 5, schritt=1, subschritt=0.5, beschriftung="$x$"),
    y=Achse(-3, 6, schritt=1, subschritt=0.5, beschriftung="$y$"),
)
d.funktion("0.5x^2 - 2", beschriftung="$K_f$", beschriftung_x=3)
d.funktion("-x + 3", beschriftung="$K_g$", beschriftung_x=-2.5)
d.funktion("1/(x-1)", beschriftung="$K_h$", beschriftung_x=1.4, linienstil="--")

for endung in ("pdf", "png"):
    print(d.speichern(AUSGABE / f"mathe.{endung}"))

# Vergleich 1: dieselbe Zeichnung, Zahlen ohne weißen Hintergrund
d.achsen = AchsenStil(zahlen_hintergrund=False)
for endung in ("pdf", "png"):
    print(d.speichern(AUSGABE / f"mathe_ohne_hintergrund.{endung}"))

# Vergleich 2: Zahlen (weiß hinterlegt) vor den Graphen
d.achsen = AchsenStil()
d.nach_vorne("zahlen")
print("Ebenen von oben nach unten:", d.ebenen_uebersicht())
for endung in ("pdf", "png"):
    print(d.speichern(AUSGABE / f"mathe_zahlen_vorne.{endung}"))
