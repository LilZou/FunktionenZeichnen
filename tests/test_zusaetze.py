import math

import pytest

from funktionen_zeichnen import Achse, Diagramm
from funktionen_zeichnen.term import polstellen


@pytest.mark.parametrize("term, erwartet", [
    ("1/(x-1)", [1]),
    ("(x^2-1)/(x-1)", []),            # hebbare Lücke, keine Polstelle
    ("x/(x^2-4)", [-2, 2]),
    ("1/x^2", [0]),
    ("tan(x)", [-math.pi / 2, math.pi / 2]),
])
def test_polstellen_sympy(term, erwartet):
    assert polstellen(term, -3, 3) == pytest.approx(erwartet)


def test_polstellen_ohne_sympy():
    assert polstellen(lambda x: 1 / (x - 0.3), -3, 3) == pytest.approx([0.3])


def test_steigungswinkel_und_schnittwinkel(tmp_path):
    d = Diagramm(x=Achse(-3, 6), y=Achse(-2, 6))
    g = d.funktion("0.5x + 1")
    h = d.funktion("-x + 4")
    w = d.steigungswinkel(g)
    assert w.scheitel == (-2.0, 0)
    s = d.schnittwinkel(g, h)
    assert s.scheitel == pytest.approx((2, 2))
    d.steigungsdreieck(g, 4, 6)
    d.punkt(2, auf=h, name="S", koordinaten=True)
    assert d.speichern(tmp_path / "t.pdf").stat().st_size > 0


def test_nur_geraden_fuer_winkel():
    d = Diagramm()
    with pytest.raises(ValueError):
        d.steigungswinkel(d.funktion("x^2"))


def test_punkt_braucht_y_oder_funktion():
    with pytest.raises(ValueError):
        Diagramm().punkt(1)
