"""Binomialverteilung: Werte, Achsen, Zeichnung, Datei."""

import math
import tomllib
from fractions import Fraction

import pytest
from matplotlib.colors import to_hex

from funktionen_zeichnen import Achse, Binomial, DateiFehler, Diagramm, autofokus
from funktionen_zeichnen.datei import aus_dict, toml_text


@pytest.mark.parametrize("n, zaehler, nenner", [(1, 1, 2), (10, 1, 2), (20, 1, 6), (100, 3, 10), (1000, 1, 100)])
def test_wahrscheinlichkeiten_stimmen_mit_exakter_rechnung(n, zaehler, nenner):
    p = Fraction(zaehler, nenner)
    werte = Binomial(n, zaehler / nenner).wahrscheinlichkeiten()
    for k in {0, 1, n // 3, n // 2, n}:
        assert werte[k] == pytest.approx(float(math.comb(n, k) * p**k * (1 - p) ** (n - k)), rel=1e-9)
    assert math.fsum(werte) == pytest.approx(1, abs=1e-10)


def test_bereiche_und_formeln():
    def b(markiert, von=0, bis=0, n=10, p=0.5):
        return Binomial(n, p, markiert=markiert, von=von, bis=bis)
    assert b("zwischen", 3, 7).wert() == pytest.approx(912 / 1024)
    assert b("zwischen", 3, 7).formel() == r"P(3 \leq X \leq 7) \approx 0{,}8906"
    assert b("hoechstens", 9, 3).wert() == pytest.approx(176 / 1024)      # „von“ zählt hier nicht
    assert b("mindestens", 8, 1).wert() == pytest.approx(56 / 1024)
    assert b("gleich", 1, 5, n=2).formel() == "P(X = 1) = 0{,}5"
    assert b("zwischen", 7, 3).wert() == 0 and b("gleich", 11).wert() == 0
    assert b("hoechstens", 0, 50).wert() == pytest.approx(1)
    assert b("").wert() is None and b("").formel() == ""


@pytest.mark.parametrize("p, k", [(0, 0), (1, 10)])
def test_sichere_ergebnisse(p, k):
    d = Diagramm()
    b = d.binomial(10, p, normalkurve=True)
    werte = b.wahrscheinlichkeiten()
    assert werte[k] == 1 and werte.sum() == 1 and b.sigma == 0
    d.bild_bytes("svg")


@pytest.mark.parametrize("n, p", [(1, 0.5), (10, 0.5), (20, 0.05), (25, 0.1), (50, 0.4), (100, 0.5), (100, 0.98),
                                  (1000, 0.5), (1000, 0.001)])
def test_bereich_zeigt_alle_wichtigen_balken(n, p):
    d = Diagramm(x=Achse(subschritt=0.5), y=Achse(subschritt=0.5))
    b = d.binomial(n, p)
    werte = b.wahrscheinlichkeiten()
    im_bild = sum(w for k, w in enumerate(werte) if d.x.start <= k - 0.5 and k + 0.5 <= d.x.ende)
    assert im_bild > 0.99
    assert werte.max() < d.y.ende <= 2 * werte.max() and d.y.start == 0
    assert (d.x.ende - d.x.start) / d.x.schritt <= 17 and d.y.ende / d.y.schritt <= 8
    assert (d.x.beschriftung, d.y.beschriftung) == ("$k$", "$P(X=k)$")
    assert min(d._skalenwerte(d.x, d.x.schritt)) >= 0
    d.bild_bytes("svg")


def test_eigene_achsenbeschriftung_bleibt():
    d = Diagramm(x=Achse(beschriftung="Treffer"))
    d.binomial(10, 0.5)
    assert (d.x.beschriftung, d.y.beschriftung) == ("Treffer", "$P(X=k)$")
    d.ebenen.remove(d.binomiale[0])
    autofokus.achsen_ohne_verteilung(d)
    assert (d.x.beschriftung, d.y.beschriftung) == ("Treffer", "$y$") and d.x.skala_von is None


def test_balkenflaeche_ist_die_wahrscheinlichkeit():
    d = Diagramm()
    b = d.binomial(10, 0.5, markiert="zwischen", von=3, bis=7, wert_anzeigen=True, schraffur=True)
    flaeche = {b.farbe: 0.0, b.farbe_markiert: 0.0}
    for c in d.zeichne().axes[0].collections:
        farbe = to_hex(c.get_facecolor()[0]) if len(c.get_facecolor()) else None
        if farbe in flaeche:
            for pfad in c.get_paths():
                breite, hoehe = pfad.vertices.max(axis=0) - pfad.vertices.min(axis=0)
                flaeche[farbe] += breite * hoehe
    assert flaeche[b.farbe_markiert] == pytest.approx(b.wert())
    assert sum(flaeche.values()) == pytest.approx(1)


def test_toml_und_fehlermeldungen():
    d = Diagramm()
    d.binomial(12, 1 / 6, markiert="hoechstens", bis=3, normalkurve=True, breite=0.4)
    text = toml_text(d)
    neu = aus_dict(tomllib.loads(text))
    assert toml_text(neu) == text and neu.binomiale[0] == d.binomiale[0]
    for falsch in ({"n": 0}, {"n": 2.5}, {"n": 5000}, {"p": 1.5}, {"markiert": "links"}, {"breite": 0}, {"von": 1.5}):
        with pytest.raises(DateiFehler, match=next(iter(falsch))):
            aus_dict({"binomial": [{"n": 10, "p": 0.5, **falsch}]})


@pytest.mark.parametrize("n, art, k", [(50, "hoechstens", 15), (100, "mindestens", 55), (10, "zwischen", 3),
                                       (10, "hoechstens", 1), (10, "gleich", 8), (20, "hoechstens", 14)])
@pytest.mark.parametrize("mit_mu_sigma", [False, True])
def test_wert_steht_nicht_in_den_balken(n, art, k, mit_mu_sigma):
    d = Diagramm()
    b = d.binomial(n, 0.5 if n != 50 else 0.4, markiert=art, von=k, bis=7 if art == "zwischen" else k,
                   wert_anzeigen=True, mu_anzeigen=mit_mu_sigma, sigma_anzeigen=mit_mu_sigma)
    fig = d.zeichne()
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    maler = FigureCanvasAgg(fig).get_renderer()
    ax = fig.axes[0]
    text = next(t for t in ax.texts if t.get_zorder() == 10_000)
    assert ("sigma" in text.get_text()) == mit_mu_sigma
    kasten = text.get_window_extent(maler).transformed(ax.transData.inverted())
    for i, hoehe in enumerate(b.wahrscheinlichkeiten()):
        if i + 0.45 > kasten.x0 and i - 0.45 < kasten.x1:
            assert hoehe <= kasten.y0, f"Balken {i}"


def test_beschriftung_mit_mu_und_sigma():
    b = Binomial(10, 0.5, mu_anzeigen=True, sigma_anzeigen=True, wert_anzeigen=True)
    assert b.beschriftung() == [r"$\mu = 5\quad \sigma \approx 1{,}58$"]          # ohne Bereich kein P
    b.markiert, b.von, b.sigma_anzeigen = "gleich", 5, False
    assert b.beschriftung() == [r"$P(X = 5) \approx 0{,}2461$", r"$\mu = 5$"]
    assert Binomial(10, 0.5).beschriftung() == []


def test_schraffur_umkehrbar():
    d = Diagramm()
    b = d.binomial(10, 0.5, markiert="gleich", von=5, schraffur=True)

    def muster():
        return {c.get_hatch() for c in d.zeichne().axes[0].collections} - {None}

    assert muster() == {"///"}
    b.schraffur_umgekehrt = True
    assert muster() == {"\\\\\\"}


def test_wert_steht_nicht_auf_der_y_achse():
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    d = Diagramm()
    d.binomial(20, 0.05, markiert="hoechstens", bis=1, wert_anzeigen=True)
    fig = d.zeichne()
    ax = fig.axes[0]
    text = next(t for t in ax.texts if t.get_zorder() == 10_000)
    kasten = text.get_window_extent(FigureCanvasAgg(fig).get_renderer()).transformed(ax.transData.inverted())
    assert kasten.x0 > 0


def test_sigma_bereiche_nehmen_ganze_k():
    b = Binomial(100, 0.5, markiert="sigma1")                       # μ = 50, σ = 5: Grenzen gehören dazu
    assert b.grenzen() == (45, 55) and b.formel() == r"P(45 \leq X \leq 55) \approx 0{,}7287"
    assert Binomial(10, 0.5, markiert="sigma1").grenzen() == (4, 6)  # 3,42 … 6,58
    assert Binomial(10, 0.1, markiert="sigma3").grenzen() == (0, 3)  # nicht unter 0
    assert aus_dict({"binomial": [{"n": 9, "p": 0.5, "markiert": "sigma2"}]}).binomiale[0].grenzen() == (2, 7)
