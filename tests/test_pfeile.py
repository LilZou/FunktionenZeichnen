"""Pfeilspitzen an Strecken und Vektoren."""

import math
import tomllib

import pytest
from matplotlib.colors import to_rgba
from matplotlib.patches import Polygon

from funktionen_zeichnen import Achse, DateiFehler, Diagramm
from funktionen_zeichnen.datei import aus_dict, toml_text
from funktionen_zeichnen.diagramm import vektor_formel


def spitzen(d, farbe="#ff0000"):
    ax = d.zeichne().axes[0]
    return [p.get_xy() for p in ax.patches if isinstance(p, Polygon) and p.get_facecolor() == to_rgba(farbe)]


@pytest.mark.parametrize("pfeil, enden", [("keine", []), ("anfang", [(-2, 1)]), ("ende", [(3, 2)]),
                                          ("beide", [(-2, 1), (3, 2)])])
def test_strecke_mit_pfeilspitzen(pfeil, enden):
    d = Diagramm()
    d.strecke(punkt1=(-2, 1), punkt2=(3, 2), pfeil=pfeil, farbe="#ff0000")
    assert [tuple(e[0]) for e in spitzen(d)] == [pytest.approx(p) for p in enden]


def test_spitze_auf_dem_papier_gleich_gross_und_in_richtung_der_linie():
    d = Diagramm(x=Achse(0, 100, schritt=10), y=Achse(0, 5))  # Achsen verschieden eingeteilt
    d.vektor(30, 4, (10, 0.5), farbe="#ff0000")
    (ecken,) = spitzen(d)
    mm = [(x * d._mm_pro_x(), y * d._mm_pro_y()) for x, y in ecken[:3]]
    fuss = ((mm[1][0] + mm[2][0]) / 2, (mm[1][1] + mm[2][1]) / 2)
    achse = (mm[0][0] - fuss[0], mm[0][1] - fuss[1])
    assert (achse[0] ** 2 + achse[1] ** 2) ** 0.5 == pytest.approx(3.0)
    assert achse[1] / achse[0] == pytest.approx(4 * d._mm_pro_y() / (30 * d._mm_pro_x()))
    quer = (mm[1][0] - mm[2][0], mm[1][1] - mm[2][1])
    assert quer[0] * achse[0] + quer[1] * achse[1] == pytest.approx(0, abs=1e-9)


def test_sonderfaelle_nullvektor_kurz_und_ausserhalb():
    d = Diagramm()
    d.vektor(0, 0, (1, 1), farbe="#ff0000", name="o")
    assert spitzen(d) == []
    d.vektor(0.1, 0, (1, 1), farbe="#ff0000")               # kürzer als die Spitze: Spitze wird kleiner
    (ecken,) = spitzen(d)
    assert ecken[:, 0].min() >= 1
    d.vektoren[1].dx = 100                                  # Spitze weit außerhalb des Bildes
    assert spitzen(d) == []
    d.bild_bytes("svg")


def test_vektor_am_punkt_und_toml():
    d = Diagramm()
    P = d.punkt(1, 2, name="P")
    v = d.vektor(2, -1, bezug=P, name="F_G")
    assert d.vektor_punkte(v) == ((1, 2), (3, 1))
    P.x = 0
    assert d.vektor_punkte(v) == ((0, 2), (2, 1))
    d.vektor(1, 1, (3, 0), name="AB", name_anzeigen=False)
    d.strecke(punkt1=(0, 0), punkt2=(1, 1), pfeil="beide", pfeil_mm=4.0)
    text = toml_text(d)
    neu = aus_dict(tomllib.loads(text))
    assert toml_text(neu) == text
    assert neu.vektoren[0].bezug is neu.punkte[0] and neu.vektoren[1].anfang == (3, 0)
    assert neu.strecken[0].pfeil == "beide"
    neu.bild_bytes("png", dpi=30)
    with pytest.raises(DateiFehler, match="pfeil"):
        aus_dict({"strecke": [{"punkt1": [0, 0], "punkt2": [1, 1], "pfeil": "links"}]})


def test_pfeil_ueber_dem_namen():
    assert vektor_formel("a") == r"$\vec{a}$"
    assert vektor_formel("F_G") == r"$\vec{F}_G$"
    assert vektor_formel(r"\omega") == r"$\vec{\omega}$"
    assert vektor_formel("AB") == r"$\overset{\longrightarrow}{AB}$"
    assert vektor_formel(r"$\vec{a}+\vec{b}$") == r"$\vec{a}+\vec{b}$"


def test_offene_spitze_endet_genau_im_endpunkt():
    d = Diagramm()
    v = d.vektor(3, 0, (0, 1), farbe="#ff0000", pfeil_stil="offen")
    assert spitzen(d) == []                                     # kein gefülltes Dreieck
    linien = [z for z in d.zeichne().axes[0].lines if z.get_color() == "#ff0000"]
    winkel = next(z for z in linien if len(z.get_xdata()) == 3)
    (x0, xs, _), (y0, ys, _) = winkel.get_xdata(), winkel.get_ydata()
    halb = math.atan2(abs(y0 - ys) * d._mm_pro_y(), (xs - x0) * d._mm_pro_x())
    # Mittellinie der Striche + halbe Strichdicke an der Ecke = Endpunkt
    ueber = v.staerke_pt * 25.4 / 72 / 2 / math.sin(halb)
    assert xs * d._mm_pro_x() + ueber == pytest.approx(3 * d._mm_pro_x(), abs=1e-6)


def test_vektoren_haengen_aneinander_auch_in_der_datei():
    d = Diagramm()
    b = d.vektor(-1, 2, name="b")
    a = d.vektor(3, 1, name="a")
    b.bezug = a                                                 # verweist auf ein späteres Element
    d.vektor(0, 0, bezug=a, bezug_teil="anfang", ende_bezug=b, pfeil_stil="offen")
    d.vektor(1, 1, ende_bezug=a, anfang_aus_ende=True)
    lagen = [d.vektor_punkte(v) for v in d.vektoren]
    assert lagen[2] == ((0, 0), (2, 3)) and lagen[3] == ((2, 0), (3, 1))
    text = toml_text(d)
    neu = aus_dict(tomllib.loads(text))
    assert toml_text(neu) == text and [neu.vektor_punkte(v) for v in neu.vektoren] == lagen


def test_vektoren_im_kreis_und_unbekannter_bezug():
    with pytest.raises(DateiFehler, match="im Kreis"):
        aus_dict({"vektor": [{"id": "v", "bezug": "w"}, {"id": "w", "bezug": "v"}]})
    with pytest.raises(DateiFehler, match="keinen Punkt oder Vektor"):
        aus_dict({"vektor": [{"id": "v", "bezug": "x"}]})


def test_vektor_an_undefinierter_stelle_stoert_nicht():
    d = Diagramm()
    P = d.punkt(-1, auf=d.funktion("sqrt(x)"), name="P")
    v = d.vektor(1, 1, bezug=P, name="a")
    d.bild_bytes("svg")
    d.vektor_loesen(v, [P])
    toml_text(d)
