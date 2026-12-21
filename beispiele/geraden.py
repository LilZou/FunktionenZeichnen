"""Beispiel: Punkte, Steigungsdreieck, Steigungswinkel, Schnittwinkel zweier Geraden."""

from pathlib import Path

from funktionen_zeichnen import Achse, Diagramm

AUSGABE = Path(__file__).resolve().parent.parent / "ausgabe"

d = Diagramm(
    x=Achse(-3, 6, schritt=1, subschritt=0.5),
    y=Achse(-2, 6, schritt=1, subschritt=0.5, beschriftung="$y$"),
)
g = d.funktion("0.5x + 1", id="g", beschriftung="$g$", beschriftung_x=5)
h = d.funktion("-x + 4", id="h", beschriftung="$h$", beschriftung_x=5)

d.steigungsdreieck(g, 4, 6)                           # Steigung 1/2: Kästchen 2 nach rechts, 1 nach oben
d.steigungswinkel(g, beschriftung=r"$\alpha$")        # Schnittwinkel mit der x-Achse
d.schnittwinkel(g, h, beschriftung=r"$\gamma$", farbe="#7d3c98")
d.punkt(2, auf=h, name="S", koordinaten=True, position="links")
d.punkt(0, 1, name="P", position="oben links", stil="offen")

print(d.speichern(AUSGABE / "geraden"))            # ohne Endung: SVG
print(d.speichern(AUSGABE / "geraden.png"))
print(d.als_toml(Path(__file__).with_suffix(".toml")))  # Definition zum Weiterbearbeiten
