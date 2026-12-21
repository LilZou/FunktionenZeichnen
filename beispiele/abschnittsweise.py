"""Beispiel: abschnittsweise definierte Funktion mit Sprungstelle (voller/offener Randpunkt)."""

from pathlib import Path

from funktionen_zeichnen import Achse, Diagramm, Gitter

AUSGABE = Path(__file__).resolve().parent.parent / "ausgabe"

d = Diagramm(
    x=Achse(-3, 4, schritt=1, beschriftung="$x$"),
    y=Achse(-2, 5, schritt=1, beschriftung="$y$"),
    gitter=Gitter(sub_anzeigen=False),
)
farbe = "#1f4e9c"
d.funktion("x + 1", bis=1, farbe=farbe, rand_rechts="offen")
d.funktion("0.5x^2", von=1, farbe=farbe, rand_links="voll", beschriftung="$K_f$")

for endung in ("svg", "png"):
    print(d.speichern(AUSGABE / f"abschnittsweise.{endung}"))
