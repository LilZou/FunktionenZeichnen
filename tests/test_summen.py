"""Unter- und Obersumme."""

import math
import tomllib

import pytest

from funktionen_zeichnen import DateiFehler, Diagramm
from funktionen_zeichnen.datei import aus_dict, toml_text


def summen(term, von, bis, n):
    d = Diagramm()
    return d.summenwerte(d.flaeche(d.funktion(term, id="f"), von, bis, streifen="beide", streifen_anzahl=n))


def test_werte_von_hand_nachgerechnet():
    # x² auf [0; 2], 4 Streifen: U = 0,5·(0 + 0,25 + 1 + 2,25), O = 0,5·(0,25 + 1 + 2,25 + 4)
    assert summen("x^2", 0, 2, 4) == pytest.approx((1.75, 3.75), abs=1e-9)
    assert summen("x^2", 2, 0, 4) == pytest.approx((1.75, 3.75), abs=1e-9)  # Grenzen vertauscht


def test_hoch_und_tiefpunkt_mitten_im_streifen():
    # −x² + 4 auf [−1; 2], ein Streifen: größter Wert 4 bei 0, kleinster 0 bei 2
    assert summen("-x^2+4", -1, 2, 1) == pytest.approx((0, 12), abs=1e-9)
    assert summen("sin(x)", 0, math.pi, 3)[1] == pytest.approx(
        math.pi / 3 * (2 * math.sin(math.pi / 3) + 1), abs=1e-9)
    # Tiefpunkt an krummer Stelle, nicht im Raster
    assert summen("(x-0,12345)^2", 0, 1, 1)[0] == pytest.approx(0, abs=1e-9)


def test_unter_der_x_achse_negativ_und_schachtelung():
    u, o = summen("x^2-4", -2, 2, 8)
    assert u < -32 / 3 < o < 0
    vorher = summen("x^3-x", -1, 2, 4)
    for n in (8, 16, 64):
        jetzt = summen("x^3-x", -1, 2, n)
        assert vorher[0] <= jetzt[0] <= 2.25 <= jetzt[1] <= vorher[1]
        vorher = jetzt


@pytest.mark.parametrize("term, von, bis", [("1/x", -1, 2), ("1/x", 0, 1), ("1/(x-0,3)^2", 0, 1), ("ln(x)", 0, 1),
                                            ("sqrt(x)", -1, 1), ("x", 1, 1)])
def test_keine_summe_bei_polstelle_oder_luecke(term, von, bis):
    d = Diagramm()
    fl = d.flaeche(d.funktion(term), von, bis, streifen="beide", beschriftung="summe")
    assert d.summenwerte(fl) is None and d.flaechen_beschriftung(fl) == ""
    d.bild_bytes("svg")


@pytest.mark.parametrize("n", [1, 3, 10, 20, 50, 200])
def test_polstelle_wird_bei_jeder_streifenzahl_erkannt(n):
    for term in ("1/(x-0,3)^2", "1/(x-0,3)", "ln(x)", "1/sqrt(x)"):
        assert summen(term, 0, 1, n) is None, term
    for term, wert in (("sqrt(x)", 2 / 3), ("e^(5x)", (math.e**5 - 1) / 5), ("1000000x", 5e5), ("abs(x-0,3)", 0.29)):
        u, o = summen(term, 0, 1, n)
        assert u <= wert <= o, term


def test_hebbare_luecke_und_steile_funktion_gehen():
    assert summen("sin(x)/x", -1, 1, 2) == pytest.approx((2 * math.sin(1), 2), abs=1e-6)
    assert summen("e^(3x)", 0, 3, 3)[1] == pytest.approx(math.e**3 + math.e**6 + math.e**9)


def test_beschriftung_und_toml():
    d = Diagramm()
    f = d.funktion("x^2", id="f")
    fl = d.flaeche(f, 0, 2, streifen="beide", streifen_anzahl=4, beschriftung="summe")
    assert d.flaechen_beschriftung(fl) == "$U_{4} = 1{,}75$\n$O_{4} = 3{,}75$"
    fl.streifen, fl.streifen_anzahl = "ober", 10
    assert d.flaechen_beschriftung(fl) == r"$O_{10} = 3{,}08$"
    text = toml_text(d)
    neu = aus_dict(tomllib.loads(text))
    assert toml_text(neu) == text and neu.flaechen[0].streifen == "ober"
    fl.unten = d.funktion("x", id="g")                       # zwischen zwei Funktionen: normale Fläche
    assert fl.summe == "" and d.flaechen_beschriftung(fl) == ""
    d.bild_bytes("svg")
    for falsch in ({"streifen": "links"}, {"streifen": "ober", "streifen_anzahl": 0}):
        with pytest.raises(DateiFehler, match="streifen"):
            aus_dict({"funktion": [{"id": "f", "term": "x"}], "flaeche": [{"oben": "f", **falsch}]})


def test_rechtecke_bleiben_im_bild():
    d = Diagramm()
    for art in ("unter", "ober", "beide"):
        d.flaeche(d.funktion("x^3"), -8, 8, streifen=art, streifen_anzahl=20, schraffur=True)
    ax = d.zeichne().axes[0]
    ecken = [p for c in ax.collections for pfad in c.get_paths() for p in pfad.vertices]
    assert ecken and all(-5 <= x <= 5 and -5 <= y <= 5 for x, y in ecken)


def test_unter_der_x_achse_ragt_die_untersumme_hinaus():
    """f(x) = x auf [−2; 2]: Obersumme = größter Wert, also links die kürzeren Rechtecke."""
    d = Diagramm()
    fl = d.flaeche(d.funktion("x"), -2, 2, streifen="beide", streifen_anzahl=4)
    _, tief, hoch = d.streifen_hoehen(fl)
    assert list(tief) == pytest.approx([-2, -1, 0, 1]) and list(hoch) == pytest.approx([-1, 0, 1, 2])
    flaeche = {fl.farbe_unter: 0.0, fl.farbe_ober: 0.0}
    from matplotlib.colors import to_hex
    for c in d.zeichne().axes[0].collections:
        for pfad in c.get_paths() if len(c.get_facecolor()) else ():
            xs, ys = pfad.vertices[:, 0], pfad.vertices[:, 1]
            if to_hex(c.get_facecolor()[0]) in flaeche:
                flaeche[to_hex(c.get_facecolor()[0])] += (xs.max() - xs.min()) * (ys.max() - ys.min())
    # sichtbar: links Untersumme außen (1 + 1), Obersumme innen (1); rechts umgekehrt
    assert flaeche == {fl.farbe_unter: pytest.approx(3), fl.farbe_ober: pytest.approx(3)}
