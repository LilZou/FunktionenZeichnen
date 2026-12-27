"""Normalverteilung: Werte, Achsen, Zeichnung, Datei."""

import tomllib
from statistics import NormalDist

import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg

from funktionen_zeichnen import DateiFehler, Diagramm, Normal, autofokus
from funktionen_zeichnen.datei import aus_dict, toml_text


@pytest.mark.parametrize("mu, sigma, von, bis", [(0, 1, -1, 1), (100, 15, 110, 130), (-3, 0.2, -3.4, -3.1)])
def test_werte_wie_in_der_standardbibliothek(mu, sigma, von, bis):
    n = NormalDist(mu, sigma)
    v = Normal(mu, sigma, von=von, bis=bis, markiert="zwischen")
    assert v.wert() == pytest.approx(n.cdf(bis) - n.cdf(von))
    v.markiert = "hoechstens"
    assert v.wert() == pytest.approx(n.cdf(bis))
    v.markiert = "mindestens"
    assert v.wert() == pytest.approx(1 - n.cdf(von))
    assert float(v.dichte(von)) == pytest.approx(n.pdf(von))


def test_formeln():
    assert Normal(0, 1, markiert="zwischen").formel() == r"P({−}1 \leq X \leq 1) \approx 0{,}6827"
    assert Normal(2, 3, markiert="hoechstens", bis=2).formel() == r"P(X \leq 2) = 0{,}5"
    assert Normal(0, 1, markiert="hoechstens", bis=9).formel() == r"P(X \leq 9) \approx 1"
    assert Normal(0, 1, markiert="mindestens", von=9).wert() == pytest.approx(1.1286e-19, rel=1e-3)
    assert Normal(0, 1, markiert="zwischen", von=2, bis=1).wert() == 0
    assert Normal(0, 0.125, mu_anzeigen=True, sigma_anzeigen=True).beschriftung() == [
        r"$\mu = 0\quad \sigma = 0{,}125$"]


@pytest.mark.parametrize("mu, sigma", [(0, 1), (5, 1), (100, 15), (-50, 4), (0, 0.01), (0, 10_000), (1e5, 0.01)])
def test_bereich_zeigt_die_ganze_glocke(mu, sigma):
    d = Diagramm()
    v = d.normalverteilung(mu, sigma)
    assert d.x.start <= mu - 3.4 * sigma and mu + 3.4 * sigma <= d.x.ende
    assert float(v.dichte(mu)) < d.y.ende <= 2 * float(v.dichte(mu)) and d.y.start == 0
    assert (d.x.ende - d.x.start) / d.x.schritt <= 14 and d.y.ende / d.y.schritt <= 8
    zahlen = [d.zahl_beschriftung(d.y, w) for w in d._skalenwerte(d.y, d.y.schritt)]
    assert len(set(zahlen)) == len(zahlen)
    assert autofokus.passt_genau(d)
    d.bild_bytes("svg")


@pytest.mark.parametrize("zuerst", ["binomial", "normal"])
def test_achsen_mit_beiden_verteilungen(zuerst):
    d = Diagramm()
    for art in (zuerst, "normal" if zuerst == "binomial" else "binomial"):
        d.binomial(10, 0.5) if art == "binomial" else d.normalverteilung(5, 1.5811)
    assert (d.x.beschriftung, d.y.beschriftung) == ("$k$", "$P(X=k)$")
    assert (d.x.start, d.x.ende) == (-1, 11)
    d.ebenen.remove(d.binomiale[0])
    autofokus.achsen_ohne_verteilung(d)
    assert (d.x.beschriftung, d.y.beschriftung) == ("$x$", autofokus.PHI_ACHSE) and d.x.skala_von is None
    d.ebenen.remove(d.normale[0])
    autofokus.achsen_ohne_verteilung(d, balken=False)
    assert (d.x.beschriftung, d.y.beschriftung) == ("$x$", "$y$")


@pytest.mark.parametrize("art, von, bis", [("hoechstens", 0, -1), ("mindestens", 1, 0), ("zwischen", -1, 1),
                                           ("hoechstens", 0, 1), ("mindestens", 0.2, 0)])
@pytest.mark.parametrize("alles", [False, True])
def test_wert_steht_nicht_in_der_glocke(art, von, bis, alles):
    d = Diagramm()
    v = d.normalverteilung(0, 1, markiert=art, von=von, bis=bis, wert_anzeigen=True, mu_anzeigen=alles,
                           sigma_anzeigen=alles)
    fig = d.zeichne()
    ax = fig.axes[0]
    text = next(t for t in ax.texts if t.get_zorder() == 10_000)
    kasten = text.get_window_extent(FigureCanvasAgg(fig).get_renderer()).transformed(ax.transData.inverted())
    assert float(v.dichte(min(max(0, kasten.x0), kasten.x1))) <= kasten.y0
    assert kasten.x0 > 0 or kasten.x1 < 0                           # nicht auf der y-Achse
    assert kasten.y1 <= d.y.ende


def test_toml_und_fehlermeldungen():
    d = Diagramm()
    d.normalverteilung(100, 15, markiert="mindestens", von=120, schraffur=True)
    text = toml_text(d)
    neu = aus_dict(tomllib.loads(text))
    assert toml_text(neu) == text and neu.normale[0] == d.normale[0]
    for falsch in ({"sigma": 0}, {"sigma": -1}, {"mu": 1e9}, {"markiert": "gleich"}):
        with pytest.raises(DateiFehler, match=next(iter(falsch))):
            aus_dict({"normal": [{"mu": 0, "sigma": 1, **falsch}]})


@pytest.mark.parametrize("k, wert", [(1, 0.6827), (2, 0.9545), (3, 0.9973)])
def test_sigma_bereiche_der_normalverteilung(k, wert):
    v = Normal(100, 15, markiert=f"sigma{k}")
    assert v.grenzen() == (100 - 15 * k, 100 + 15 * k)
    assert v.wert() == pytest.approx(wert, abs=5e-5)
    faktor = "" if k == 1 else str(k)
    assert v.formel().startswith(rf"P(\mu{{-}}{faktor}\sigma \leq X \leq \mu{{+}}{faktor}\sigma) \approx 0{{,}}")
    d = Diagramm()
    d.normalverteilung(100, 15, markiert=f"sigma{k}", wert_anzeigen=True)
    text = toml_text(d)
    assert toml_text(aus_dict(tomllib.loads(text))) == text
    d.bild_bytes("svg")


@pytest.mark.parametrize("k", [1, 2, 3])
@pytest.mark.parametrize("alles", [False, True])
def test_sigma_formel_steht_neben_der_y_achse(k, alles):
    d = Diagramm()
    v = d.normalverteilung(0, 1, markiert=f"sigma{k}", wert_anzeigen=True, mu_anzeigen=alles, sigma_anzeigen=alles)
    fig = d.zeichne()
    ax = fig.axes[0]
    text = next(t for t in ax.texts if t.get_zorder() == 10_000)
    kasten = text.get_window_extent(FigureCanvasAgg(fig).get_renderer()).transformed(ax.transData.inverted())
    assert kasten.x0 > 0 and kasten.x1 <= d.x.ende
    assert float(v.dichte(kasten.x0)) <= kasten.y0


@pytest.mark.parametrize("p, mu, sigma", [(p, m, s) for p in (0, 1) for m in (0, 1) for s in (0, 1) if p + m + s])
def test_beschriftung_bleibt_bei_ihrer_verteilung(p, mu, sigma):
    """Fall aus dem Test: neben einer Normalverteilung (20; 5) sprang der Text an den rechten Rand."""
    d = Diagramm()
    d.normalverteilung(20, 5, markiert="sigma1")
    b = d.binomial(10, 0.5, markiert="sigma1", wert_anzeigen=bool(p), mu_anzeigen=bool(mu), sigma_anzeigen=bool(sigma))
    fig = d.zeichne()
    ax = fig.axes[0]
    text = next(t for t in ax.texts if t.get_zorder() == 10_000)
    kasten = text.get_window_extent(FigureCanvasAgg(fig).get_renderer()).transformed(ax.transData.inverted())
    assert 0 < kasten.x0 < 9                                        # beginnt noch über den Balken (μ = 5)
    assert kasten.y1 <= d.y.ende
    for k, hoehe in enumerate(b.wahrscheinlichkeiten()):
        if k + 0.45 > kasten.x0 and k - 0.45 < kasten.x1:
            assert hoehe <= kasten.y0
