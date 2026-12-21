import math

import numpy as np
import pytest

from funktionen_zeichnen import Achse, Diagramm, term_einlesen
from funktionen_zeichnen.diagramm import raster, zahl_text
from funktionen_zeichnen.term import auswerter


@pytest.mark.parametrize("text, x, erwartet", [
    ("0.5x^2 - 2", 2, 0),
    ("2sin(x)", math.pi / 2, 2),
    ("e^x", 1, math.e),
    ("ln(x)", math.e, 1),
    ("sqrt(x)", 9, 3),
    ("3", 7, 3),
])
def test_terme(text, x, erwartet):
    assert auswerter(text)(np.array([x]))[0] == pytest.approx(erwartet)


def test_unbekannte_variable():
    with pytest.raises(ValueError):
        term_einlesen("a*x")


def test_ungueltige_stellen_werden_nan():
    y = auswerter("sqrt(x)")(np.array([-1.0, 4.0]))
    assert math.isnan(y[0]) and y[1] == 2


def test_zahl_text_deutsch():
    assert zahl_text(-2.5) == "\u22122,5"
    assert zahl_text(0.1 + 0.2) == "0,3"
    assert zahl_text(10) == "10"


def test_raster_ohne_rundungsfehler():
    assert raster(0, 1, 0.1) == [round(k / 10, 1) for k in range(11)]
    assert raster(-3, 6, 1) == list(range(-3, 7))


def test_quadratisches_gitter_bei_unterschiedlicher_skalierung():
    d = Diagramm(x=Achse(0, 10, schritt=1), y=Achse(0, 40, schritt=10))
    assert d._breite_cm() == 10 and d._hoehe_cm() == 4
    assert d._mm_x(10) == 1 and d._mm_y(10) == 10  # 1 cm = ein Kästchen auf beiden Achsen


def test_speichern(tmp_path):
    d = Diagramm()
    d.funktion("x^2", beschriftung="$f$")
    d.funktion("1/x", von=-2, bis=3)
    for endung in ("pdf", "png", "svg"):
        assert d.speichern(tmp_path / f"test.{endung}").stat().st_size > 0
