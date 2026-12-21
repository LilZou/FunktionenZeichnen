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
    assert d.winkel_geometrie(w)[0] == (-2.0, 0)
    s = d.schnittwinkel(g, h)
    assert d.winkel_geometrie(s)[0] == pytest.approx((2, 2))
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


def test_standard_achsenbeschriftung():
    d = Diagramm(x=Achse(0, 5), y=Achse(0, 40, schritt=10))
    assert (d.x.beschriftung, d.y.beschriftung) == ("$x$", "$y$")


def test_ebenen_reihenfolge():
    d = Diagramm()
    f = d.funktion("x^2")
    g = d.funktion("x")
    w = d.winkel((0, 0), (1, 0), (0, 1))
    p = d.punkt(1, 1)
    # Standard: Winkel hinter Achsen und Graphen, Punkte ganz oben, spätere Funktion über früherer
    assert d.ebenen == ["gitter", w, "achsen", "zahlen", "achsentitel", f, g, p]
    d.ueber(f, g)
    assert d.ebenen.index("achsentitel") < d.ebenen.index(g) < d._index(f)
    d.nach_vorne("zahlen")
    assert d.ebenen[-1] == "zahlen"
    d.nach_hinten(p)
    assert d.ebenen[0] is p
    assert d.funktionen == [g, f] and f.farbe != g.farbe  # Farbe bleibt beim Umsortieren


def test_zusaetze_ausserhalb_vergroessern_das_bild_nicht():
    import io

    import matplotlib.image as mpimg

    def hoehe(d):
        return mpimg.imread(io.BytesIO(d.bild_bytes("png", dpi=50))).shape[0]

    leer = Diagramm(x=Achse(-6, 5), y=Achse(-5, 5))
    leer.funktion("x^2 + 1")
    d = Diagramm(x=Achse(-6, 5), y=Achse(-5, 5))
    f = d.funktion("x^2 + 1", rand_links="offen", beschriftung="$K_f$", beschriftung_x=-5)
    d.punkt(4, auf=f, name="Q")                  # y = 17, weit oberhalb
    d.steigungsdreieck(f, 3, 4)
    d.winkel((0, 30), (1, 30), (0, 31))
    assert hoehe(d) == hoehe(leer)
