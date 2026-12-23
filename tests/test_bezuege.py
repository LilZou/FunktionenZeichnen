"""Funktionen, die sich auf andere Funktionen beziehen: g(x) = f(x-2)."""

import numpy as np
import pytest

from funktionen_zeichnen import Diagramm
from funktionen_zeichnen.datei import aus_dict, toml_text
from funktionen_zeichnen.term import auswerter, term_einlesen


def test_verschieben_und_kombinieren():
    funktionen = {"f": "x^2", "g": "f(x-2) + 1", "h": "2g(x) - f(x)"}
    x = np.array([0.0, 1.0, 3.0])
    assert np.allclose(auswerter("f(x-2) + 1", funktionen, "g")(x), (x - 2) ** 2 + 1)
    assert np.allclose(auswerter("2g(x) - f(x)", funktionen, "h")(x), 2 * ((x - 2) ** 2 + 1) - x ** 2)
    assert np.allclose(auswerter("f(2x)", funktionen)(x), 4 * x ** 2)       # Streckung in x-Richtung
    assert np.allclose(auswerter("-f(x)", funktionen)(x), -x ** 2)         # Spiegelung


@pytest.mark.parametrize("term, meldung", [
    ("f(x-1)", "Kreisbezug"),          # f bezieht sich auf sich selbst
    ("q(x)", "eine Funktion 'q' gibt es nicht"),
    ("f + 1", "fehlt die Klammer"),
    ("f(x; 2)", "genau ein Argument"),
])
def test_fehler(term, meldung):
    with pytest.raises(ValueError, match=meldung):
        term_einlesen(term, {"f": term, "g": "x"}, name="f")


def test_kreisbezug_ueber_zwei_funktionen():
    with pytest.raises(ValueError, match="Kreisbezug: f → g → f"):
        term_einlesen("g(x)", {"f": "g(x)", "g": "f(x) + 1"}, name="f")


def test_ohne_kontext_unveraendert():
    with pytest.raises(ValueError, match="Unbekannter Name"):
        term_einlesen("f(x-2)")
    with pytest.raises(ValueError, match="Malzeichen"):
        term_einlesen("xsin(x)")


def test_diagramm_zeichnet_und_speichert_bezug():
    d = Diagramm()
    f = d.funktion("x^2", id="f")
    g = d.funktion("f(x-2)", id="g")
    d.punkt(3, auf=g)
    assert d.punkt_lage(d.punkte[0]) == pytest.approx((3, 1))
    d.bild_bytes("png", dpi=30)
    f.term = "x^3"                                  # g folgt automatisch
    assert d.punkt_lage(d.punkte[0]) == pytest.approx((3, 1))
    f.term = "2x"
    assert d.punkt_lage(d.punkte[0]) == pytest.approx((3, 2))
    import tomllib
    neu = aus_dict(tomllib.loads(toml_text(d)))
    assert neu.funktionen[1].term == "f(x-2)"
    assert neu.punkt_lage(neu.punkte[0]) == pytest.approx((3, 2))


def test_polstellen_ueber_bezug():
    d = Diagramm()
    d.funktion("1/x", id="f")
    g = d.funktion("f(x-1)", id="g", polstellen_linie=True)
    from funktionen_zeichnen.term import polstellen
    assert polstellen(g.term, -5, 5, funktionen=d.termkontext(), name="g") == pytest.approx([1.0])


def test_ableitungen():
    k = {"f": "x^3 - 3x"}
    x = np.array([-1.0, 0.0, 2.0])
    assert np.allclose(auswerter("f'(x)", k)(x), 3 * x ** 2 - 3)
    assert np.allclose(auswerter("f''(x)", k)(x), 6 * x)
    assert np.allclose(auswerter("f′′′(x)", k)(x), 6)                      # typografische Striche
    assert np.allclose(auswerter("2f'(x-1)", k)(x), 2 * (3 * (x - 1) ** 2 - 3))
    with pytest.raises(ValueError, match="eine Funktion 'q' gibt es nicht"):
        term_einlesen("q'(x)", k)


def test_stammfunktion_nur_wenn_es_die_kleine_funktion_gibt():
    k = {"f": "x^3 - 3x", "h": "1/x", "g": "e^(x^2)"}
    x = np.array([-2.0, -1.0, 1.0, 2.0])
    assert np.allclose(auswerter("F(x)", k)(x), x ** 4 / 4 - 1.5 * x ** 2)    # C = 0
    assert np.allclose(auswerter("F'(x)", k)(x), x ** 3 - 3 * x)
    assert np.allclose(auswerter("H(x)", k)(x), np.log(np.abs(x)))           # ln|x|, auch für x < 0
    G = auswerter("G(x)", k)(np.array([0.0, 1.0]))                           # nur numerisch lösbar
    assert G == pytest.approx([0.0, 1.4626517], abs=1e-4)
    with pytest.raises(ValueError, match="'K'"):                             # kein k → K unbekannt
        term_einlesen("K(x)", k)


def test_gewinnfunktion_G_ohne_g_ist_normaler_name():
    d = Diagramm()
    d.funktion("-x^2 + 8x - 12", id="G")
    h = d.funktion("G(x) + 1", id="h")
    assert d.werte(h)(np.array([4.0]))[0] == pytest.approx(5.0)


def test_stammfunktion_im_diagramm_und_toml():
    import tomllib

    d = Diagramm()
    d.funktion("2x", id="f")
    F = d.funktion("F(x)", id="F")
    a = d.funktion("f'(x) + f''(x)", id="a")
    assert d.werte(F)(np.array([3.0]))[0] == pytest.approx(9.0)
    assert d.werte(a)(np.array([3.0]))[0] == pytest.approx(2.0)
    d.bild_bytes("png", dpi=30)
    neu = aus_dict(tomllib.loads(toml_text(d)))
    assert [g.term for g in neu.funktionen] == ["2x", "F(x)", "f'(x) + f''(x)"]
