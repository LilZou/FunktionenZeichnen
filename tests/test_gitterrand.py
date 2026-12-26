"""Rand des Gitters, Abstand der Zahlen und Schenkel des freien Winkels."""

import pytest
from matplotlib.collections import LineCollection

from funktionen_zeichnen import Achse, Diagramm
from funktionen_zeichnen.datei import aus_dict, als_dict


def linien(d):
    """(senkrechte x-Werte, waagrechte y-Werte, waagrechtes Ende links/rechts) des Gitters."""
    sammlungen = [c for c in d.zeichne().axes[0].collections if isinstance(c, LineCollection)]
    assert sammlungen and not any(c.get_clip_on() for c in sammlungen)
    xs, ys, enden = set(), set(), set()
    for c in sammlungen:
        for (x1, y1), (x2, y2) in c.get_segments():
            if x1 == x2:
                xs.add(round(x1, 6))
            else:
                ys.add(round(y1, 6))
                enden.add((round(x1, 6), round(x2, 6)))
    return xs, ys, enden


def test_geschlossener_rand_auch_zwischen_rasterwerten():
    d = Diagramm(x=Achse(-2.3, 3.1, subschritt=0.5), y=Achse(-1, 2.2, subschritt=0.5))
    xs, ys, enden = linien(d)
    assert (min(xs), max(xs), min(ys), max(ys)) == (-2.3, 3.1, -1, 2.2)
    assert enden == {(-2.3, 3.1)}


def test_ueberstehender_rand_halbes_kaestchen_und_speichern():
    d = Diagramm(x=Achse(-2, 3, subschritt=0.5), y=Achse(-1, 2, subschritt=0.5))
    d.gitter.rand = "ueberstehend"
    d = aus_dict(als_dict(d))
    xs, _, enden = linien(d)
    assert enden == {(-2.25, 3.25)} and (min(xs), max(xs)) == (-2, 3)
    d.x.skala_von, d.x.gitter_nur_in_skala = 0, True  # am Ursprung ragt nichts nach links
    assert linien(d)[2] == {(0, 3.25)}


def test_zahlen_ueberlappen_nicht():
    d = Diagramm(x=Achse(-2, 2, schritt=0.25))
    assert d._zahlen_schritt(d.x) == 0.25
    d.x.cm_pro_schritt = 0.7
    assert d._zahlen_schritt(d.x) == 0.5
    d.x.beschriftung_schritt = 0.25  # ausdrücklich gewünscht
    assert d._zahlen_schritt(d.x) == 0.25


@pytest.mark.parametrize("an", [False, True])
def test_schenkel(an):
    d = Diagramm()
    d.winkel((0, 0), (3, 0), (2, 2), schenkel=an)
    d = aus_dict(als_dict(d))
    züge = [list(l.get_xdata()) for l in d.zeichne().axes[0].lines]
    assert ([3, 0, 2] in züge) == an


def graph(d):
    linie = next(l for l in d.zeichne().axes[0].lines if len(l.get_xdata()) > 100)
    return linie.get_xdata(), linie.get_clip_on()


def test_graph_geht_so_weit_wie_das_gitter():
    d = Diagramm(x=Achse(-2, 3, subschritt=0.5), y=Achse(-5, 5, subschritt=0.5))
    f = d.funktion("x")
    xs, beschnitten = graph(d)
    assert (xs[0], xs[-1], beschnitten) == (-2, 3, True)
    d.gitter.rand = "ueberstehend"
    xs, beschnitten = graph(d)
    assert (xs[0], xs[-1], beschnitten) == (-2.25, 3.25, False)
    f.von, f.rand_rechts = -1, "voll"  # festgelegter Anfang und Randpunkt: dort ist Schluss
    xs, _ = graph(d)
    assert (xs[0], xs[-1]) == (-1, 3)
    f.von, f.rand_rechts, f.term = None, None, "3x"
    ys = next(l for l in d.zeichne().axes[0].lines if len(l.get_xdata()) > 100).get_ydata()
    assert (min(ys), max(ys)) == pytest.approx((-5.25, 5.25))


def test_kaestchen_cm_speichern():
    d = Diagramm(x=Achse(-5, 5, schritt=2, subschritt=0.5), kaestchen_cm=0.5)
    assert d.x.cm_pro_schritt == 2 and d.y.cm_pro_schritt == 0.5
    assert aus_dict(als_dict(d)).kaestchen_cm == 0.5
    with pytest.raises(ValueError):
        aus_dict({"kaestchen_cm": "groß"})


def test_y_zahlen_lassen_platz_fuer_die_null():
    d = Diagramm(x=Achse(-5, 5, cm_pro_schritt=0.45), y=Achse(-5, 5, cm_pro_schritt=0.45))
    assert d._zahlen_schritt(d.y) == 2  # „−1“ stünde sonst auf der „0“
    d.y.start = 0
    assert d._zahlen_schritt(d.y) == 1
