import math

import pytest

from funktionen_zeichnen import Achse, DateiFehler, Diagramm
from funktionen_zeichnen.datei import aus_dict, toml_text
from funktionen_zeichnen.diagramm import pi_text

PI = math.pi


@pytest.mark.parametrize("wert, text", [
    (PI, r"$\pi$"), (PI / 2, r"$\dfrac{\pi}{2}$"), (3 * PI / 2, r"$\dfrac{3\pi}{2}$"),
    (2 * PI, r"$2\pi$"), (-PI / 4, r"$-\dfrac{\pi}{4}$"), (0, "0"), (1.0, None),
])
def test_pi_text(wert, text):
    assert pi_text(wert) == text


def einheitskreis() -> Diagramm:
    d = Diagramm(x=Achse(-5 * PI / 2, 3 * PI, schritt=PI / 2, cm_pro_schritt=1.5, pi_einheit=True,
                         skala_von=0, zusatzwerte=(PI / 4,), gitter_nur_in_skala=True),
                 y=Achse(-1, 1, schritt=0.5, cm_pro_schritt=1.5))
    f = d.funktion("sin(x)", id="f", von=0)
    k = d.kreis(radius=1, links_an_y_achse=True, id="k")
    d.kreiswinkel(k, 60)
    d.strecke(art1="kreis", kreis1=k, winkel1=60, art2="lot")
    d.strecke(art1="kreis", kreis1=k, winkel1=60, art2="funktion", funktion2=f, x2=PI / 3)
    d.punkt(0, kreis=k, winkel=60, name="P")
    return d


def test_skala_nur_im_bereich_plus_zusatzwerte():
    d = einheitskreis()
    werte = d._skalenwerte(d.x, d.x.schritt)
    assert min(werte) == 0 and max(werte) == pytest.approx(3 * PI)
    assert any(abs(w - PI / 4) < 1e-9 for w in werte)
    assert d.zahl_beschriftung(d.x, PI / 2) == r"$\dfrac{\pi}{2}$"
    assert d.zahl_beschriftung(d.y, 0.5) == "0,5"


def test_kreis_ist_auf_dem_papier_rund():
    d = einheitskreis()
    k = d.kreise[0]
    cx, cy = d.kreis_mitte(k)
    rechts = d.kreis_punkt(k, 0)
    oben = d.kreis_punkt(k, 90)
    mm_rechts = (rechts[0] - cx) * d._mm_pro_x()
    mm_oben = (oben[1] - cy) * d._mm_pro_y()
    assert mm_rechts == pytest.approx(mm_oben) == pytest.approx(30)   # 1 y-Einheit = 3 cm
    assert oben[1] - cy == pytest.approx(1)                             # Radius 1 auf der y-Achse
    assert cx + (rechts[0] - cx) < 0                                    # ganz links der y-Achse


def test_strecke_trifft_den_graphen_auf_gleicher_hoehe():
    d = einheitskreis()
    lot, hinueber = d.strecken
    (px, py), (fx, fy) = d.strecken_punkte(hinueber)
    assert py == pytest.approx(math.sin(PI / 3)) == pytest.approx(fy)
    (ax_, ay), (bx, by) = d.strecken_punkte(lot)
    assert ax_ == bx and by == 0


def test_toml_rundlauf_mit_pi_und_kreis():
    d = einheitskreis()
    text = toml_text(d)
    assert 'schritt = "pi/2"' in text and 'zusatzwerte = ["pi/4"]' in text and 'kreis = "k"' in text
    import tomllib
    neu = aus_dict(tomllib.loads(text))
    assert toml_text(neu) == text
    assert neu.punkte[0].kreis is neu.element("k")
    assert neu.x.schritt == pytest.approx(PI / 2)


def test_fehler_bei_unbekanntem_kreis():
    with pytest.raises(DateiFehler, match="keinen Kreis"):
        aus_dict({"punkt": [{"x": 0, "kreis": "k"}]})
    with pytest.raises(DateiFehler, match="Lot"):
        aus_dict({"strecke": [{"art1": "lot", "art2": "lot"}]})


def test_bild_wird_nicht_riesig():
    import io

    import matplotlib.image as mpimg
    d = einheitskreis()
    hoehe, breite = mpimg.imread(io.BytesIO(d.bild_bytes("png", dpi=50))).shape[:2]
    erwartet_breite = (d._breite_cm() + 2.5) / 2.54 * 50   # Zeichenbereich + etwas Rand für Beschriftung
    assert breite < erwartet_breite
