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


def test_abschneiden_am_rand():
    from funktionen_zeichnen.diagramm import abschneiden
    xs = np.array([0.0, 1, 2, 3, 4])
    ys = np.array([0.0, 2, 4, 2, 0])          # steigt über den oberen Rand 3 und kommt zurück
    ax_, ay_ = abschneiden(xs, ys, -1, 3)
    assert np.nanmax(ay_) == 3                  # nichts ragt über den Rand
    gueltig = ~np.isnan(ax_)
    assert list(ax_[gueltig]) == pytest.approx([0, 1, 1.5, 2.5, 3, 4])
    assert np.isnan(ay_).sum() == 1             # dazwischen genau eine Lücke


def test_svg_ohne_kurven_ausserhalb(tmp_path):
    import re
    d = Diagramm(x=Achse(-4, 5), y=Achse(-3, 6))
    d.funktion("x^2")
    d.funktion("1/(x-1)")
    text = d.speichern(tmp_path / "t.svg").read_text()
    rahmen = re.search(r'<clipPath id="[^"]+">\s*<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', text)
    y_oben, hoehe = float(rahmen.group(2)), float(rahmen.group(4))
    for pfad in re.findall(r'<path d="([^"]+)"[^>]*clip-path=[^>]*style="[^"]*stroke-width: 1\.8', text):
        for y in re.findall(r"[ML] [-\d.]+ ([-\d.]+)", pfad):
            assert y_oben - 0.5 <= float(y) <= y_oben + hoehe + 0.5


@pytest.mark.parametrize("text, x, erwartet", [
    ("0,5x^2", 2, 2),
    ("log(x; 2)", 8, 3),
    ("arcsin(x)", 1, math.pi / 2),
    ("x sin(x)", math.pi / 2, math.pi / 2),
])
def test_schulschreibweise(text, x, erwartet):
    assert auswerter(text)(np.array([x]))[0] == pytest.approx(erwartet)


@pytest.mark.parametrize("boese", [
    "__import__('os').system('echo gefahr')",
    "x.real",
    "open(x)",
    "lambda: 1",
    "x[0]",
    "exec(x)",
    "(1).__class__",
])
def test_kein_python_code_in_termen(boese):
    with pytest.raises(ValueError):
        term_einlesen(boese)


def test_zahl_einlesen():
    from funktionen_zeichnen.term import zahl_einlesen
    assert zahl_einlesen("1,5") == 1.5
    assert zahl_einlesen("pi/2") == pytest.approx(math.pi / 2)
    with pytest.raises(ValueError):
        zahl_einlesen("2x")
