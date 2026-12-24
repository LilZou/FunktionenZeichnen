"""Flächen (Integrale), Namen für Strecken und Kreise, π am Steigungsdreieck."""

import math
import tomllib

import pytest

from funktionen_zeichnen import Achse, Diagramm
from funktionen_zeichnen.datei import aus_dict, toml_text


def test_flaecheninhalt_und_schnittstellen():
    d = Diagramm()
    f = d.funktion("-x^2 + 4", id="f")
    g = d.funktion("x + 2", id="g")
    assert d.schnittstellen(f, None, -5, 5) == pytest.approx([-2, 2])
    assert d.schnittstellen(f, g, -5, 5) == pytest.approx([-2, 1])
    unter = d.flaeche(f, -2, 2, beschriftung="inhalt")
    zwischen = d.flaeche(f, -2, 1, unten=g, beschriftung="integral")
    assert d.flaecheninhalt(unter) == pytest.approx(32 / 3, abs=1e-4)
    assert d.flaecheninhalt(zwischen) == pytest.approx(4.5, abs=1e-4)
    teilweise_unten = d.flaeche(d.funktion("x"), -1, 1)
    assert d.flaecheninhalt(teilweise_unten) == pytest.approx(1.0, abs=1e-4)   # Betrag, nicht 0
    assert "10{,}67" in d.flaechen_beschriftung(unter)
    assert d.flaechen_beschriftung(zwischen) == r"$\int_{−2}^{1} (f(x) - g(x))\,dx$"
    d.bild_bytes("svg")


def test_toml_mit_flaeche_und_namen():
    d = Diagramm()
    f = d.funktion("x^2", id="f")
    d.flaeche(f, 0, "1" and 1.5, beschriftung="Fläche $A$", schraffur=True)
    k = d.kreis((1, 1), 0.5, name="k", name_anzeigen=True)
    d.strecke(punkt1=(0, 0), punkt2=(1, 1), name="s_1", name_anzeigen=True)
    text = toml_text(d)
    neu = aus_dict(tomllib.loads(text))
    assert toml_text(neu) == text
    assert neu.flaechen[0].oben is neu.element("f") and neu.flaechen[0].schraffur
    assert neu.kreise[0].name == "k" and neu.strecken[0].name == "s_1"
    assert k.name_anzeigen
    neu.bild_bytes("png", dpi=30)


def test_steigungsdreieck_beschriftet_in_pi():
    d = Diagramm(x=Achse(0, 2 * math.pi, schritt=math.pi / 2, pi_einheit=True), y=Achse(-2, 2, schritt=0.5))
    g = d.funktion("2x/pi - 1")
    d.steigungsdreieck(g, math.pi / 2, math.pi)
    assert d.zahl_beschriftung(d.x, math.pi / 2) == r"$\dfrac{\pi}{2}$"
    assert d.zahl_beschriftung(d.y, 1.0) == "1"
    svg = d.bild_bytes("svg")
    assert svg.count(b"dfrac{\\pi}{2}") >= 2       # an der Achse und als Δx am Dreieck


def test_strecke_zwischen_punkten_folgt_den_punkten():
    d = Diagramm()
    f = d.funktion("x^2", id="f")
    A = d.punkt(0, 1, name="A")
    B = d.punkt(2, auf=f, name="B")
    s = d.strecke(art1="an_punkt", bezug1=A, art2="an_punkt", bezug2=B, name=r"$\overline{AB}$",
                  name_anzeigen=True, beschriftung_versatz=(1.0, -2.0), beschriftung_groesse_pt=14,
                  beschriftung_hintergrund=True)
    assert d.strecken_punkte(s) == ((0, 1), pytest.approx((2, 4)))
    f.term = "x^3"
    assert d.strecken_punkte(s)[1] == pytest.approx((2, 8))
    text = toml_text(d)
    assert f'bezug1 = "{A.id}"' in text and "beschriftung_versatz = [1, -2]" in text
    neu = aus_dict(tomllib.loads(text))
    assert neu.strecken[0].bezug2 is neu.element(B.id) and neu.strecken[0].beschriftung_versatz == (1.0, -2.0)
    neu.bild_bytes("png", dpi=30)


def test_steigungsdreieck_abgeschnitten_und_gerundet():
    import math

    from funktionen_zeichnen import Achse
    d = Diagramm()
    g = d.funktion("x-1")
    dr = d.steigungsdreieck(g, 3, 5.6)
    assert not d.dreieck_im_bild(dr)
    assert b"<path" in d.bild_bytes("svg")  # wird trotzdem (abgeschnitten) gezeichnet
    assert d.delta_text(d.y, 1 / 3) == "≈ 0,33"
    assert d.delta_text(d.y, 2.5) == d.zahl_beschriftung(d.y, 2.5)
    d2 = Diagramm(x=Achse(0, 2 * math.pi, schritt=math.pi / 3, pi_einheit=True))
    assert "pi" in d2.delta_text(d2.y, math.pi / 3, d2.x)


def test_deckkraft_anzeige_und_schraffur_richtung():
    from funktionen_zeichnen.gui.eingaben import zahl_anzeigen
    assert [zahl_anzeigen(w, 0) for w in (10, 20, 100, 5)] == ["10", "20", "100", "5"]
    assert zahl_anzeigen(2.50) == "2,5"
    d = Diagramm()
    assert d.achsen.zahlen_hintergrund is False
    f = d.funktion("x", id="f")
    d.flaeche(f, 0, 4, schraffur=True, schraffur_umgekehrt=True)
    neu = aus_dict(tomllib.loads(toml_text(d)))
    assert neu.flaechen[0].schraffur_umgekehrt is True
    neu.bild_bytes("png", dpi=30)
