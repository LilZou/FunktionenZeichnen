"""Beispiel: Sinus am Einheitskreis.

x-Achse in Vielfachen von π/2 (dazu π/4), Skala und Gitter nur rechts vom Ursprung.
Der Einheitskreis links von der y-Achse bleibt rund, obwohl x und y verschieden skaliert sind:
Sein Radius ist „1 Einheit der y-Achse“.
"""

import math
from pathlib import Path

from funktionen_zeichnen import Achse, Diagramm

AUSGABE = Path(__file__).resolve().parent.parent / "ausgabe"
PI = math.pi

d = Diagramm(
    x=Achse(-5 * PI / 2, 3 * PI, schritt=PI / 2, subschritt=PI / 4, cm_pro_schritt=1.5,
            pi_einheit=True, skala_von=0, zusatzwerte=(PI / 4,), gitter_nur_in_skala=True),
    y=Achse(-1, 1, schritt=0.5, subschritt=0.25, cm_pro_schritt=1.5),
)
f = d.funktion("sin(x)", id="f", von=0, beschriftung="$\\sin$", beschriftung_x=5 * PI / 2)
k = d.kreis(radius=1, links_an_y_achse=True, id="k")
d.kreiswinkel(k, 60, beschriftung="$\\alpha$", radius_mm=7)
d.strecke(art1="mitte", kreis1=k, art2="kreis", kreis2=k, winkel2=60)                  # Radius
d.strecke(art1="kreis", kreis1=k, winkel1=60, art2="lot", farbe="#c0392b", staerke_pt=1.6)  # sin α
d.strecke(art1="kreis", kreis1=k, winkel1=60, art2="funktion", funktion2=f, x2=PI / 3,
          linienstil="--", staerke_pt=0.8)                                                   # hinüber zum Graphen
d.strecke(art1="funktion", funktion1=f, x1=PI / 3, art2="lot", farbe="#c0392b", staerke_pt=1.6)
d.punkt(0, kreis=k, winkel=60, name="P")
d.punkt(PI / 3, auf=f)

print(d.speichern(AUSGABE / "einheitskreis"))
print(d.speichern(AUSGABE / "einheitskreis.png"))
print(d.als_toml(Path(__file__).with_suffix(".toml")))
