"""„Autofokus“: einen sinnvollen Zeichenbereich für Funktionen vorschlagen.

Vorgehen wie bei Wolfram Alpha: Zuerst werden die interessanten Stellen gesucht – Nullstellen,
Extrem- und Wendestellen, Polstellen und Ränder der Definitionsmenge. Der x-Bereich umfasst diese
Stellen (und den Ursprung), der y-Bereich die Funktionswerte dort. Ausreißer an Polstellen werden
abgeschnitten. Zum Schluss werden Bereich und Schrittweite auf runde Werte gebracht.

Gesucht wird numerisch auf einem Raster von −1000 bis 1000, das in der Nähe des Ursprungs
besonders fein ist. Die Ableitungen rechnet sympy aus, wo das geht.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import sympy as sp

from .diagramm import Normal
from .term import X, auswerter, term_einlesen

GRENZE = 1000.0          # so weit wird nach interessanten Stellen gesucht
MAX_STELLEN = 10         # bei periodischen Funktionen nur die nächsten am Ursprung
ZIEL_SCHRITTE = 10       # etwa so viele Kästchen pro Achse
STANDARD_BREITE = 10.0   # x-Bereich, wenn es keine interessanten Stellen gibt (z. B. e^x)

_RASTER = np.sinh(np.linspace(-math.asinh(GRENZE), math.asinh(GRENZE), 20001))


@dataclass
class Stellen:
    """Interessante Stellen einer Funktion."""
    x: list[float]                    # alle interessanten x-Werte
    y: list[float]                    # y-Werte an Extrem- und Wendestellen
    y0: float | None = None           # y-Achsenabschnitt
    pol: bool = False                 # hat Sprünge ins Unendliche (Polstellen)
    polstellen: tuple[float, ...] = ()  # wo ungefähr


@dataclass
class Vorschlag:
    x_start: float
    x_ende: float
    x_schritt: float
    y_start: float
    y_ende: float
    y_schritt: float


# ---------------------------------------------------------------------------- interessante Stellen

def _vorzeichenwechsel(werte: np.ndarray, rauschen: float = 0.0) -> list[tuple[int, int]]:
    """Paare (i, j) benachbarter Rasterpunkte mit Wert ≠ 0, zwischen denen das Vorzeichen wechselt.

    Werte, die genau 0 sind, werden übersprungen: So zählt x³ bei 0 als Nullstelle, x² aber nicht
    (dort gibt es keinen Vorzeichenwechsel), und e^x, das irgendwann auf 0 „abrundet“, auch nicht.
    """
    vz = np.where(np.abs(werte) <= rauschen, 0.0, np.sign(werte))  # Rechenrauschen um 0 zählt als 0
    i = np.nonzero(np.isfinite(werte) & (vz != 0))[0]
    if i.size < 2:
        return []
    nachbarn = (i[1:] - i[:-1]) <= 3  # über Lücken der Definitionsmenge hinweg nicht verbinden
    wechsel = (vz[i[:-1]] != vz[i[1:]]) & nachbarn
    return list(zip(i[:-1][wechsel], i[1:][wechsel]))


def _ableitungen(term, kontext, name):
    """f′ und f″ als Auswerter – mit sympy, sonst numerisch aus den Rasterwerten (None)."""
    if not isinstance(term, str):
        return None, None
    try:
        ausdruck = term_einlesen(term, kontext, name)
        if ausdruck.is_rational_function(X):
            ausdruck = sp.cancel(ausdruck)  # (x²−4)/(x−2) → x+2: sonst Rauschen in f″ statt glatt 0
        d1 = sp.diff(ausdruck, X)
        d2 = sp.diff(d1, X)
        if any(a.has(k) for a in (d1, d2) for k in (sp.Derivative, sp.DiracDelta, sp.Subs)):
            return None, None  # z. B. |x| oder floor(x): lieber numerisch
        return auswerter(_als_text(d1)), auswerter(_als_text(d2))
    except Exception:  # sympy kann bei exotischen Termen vieles werfen
        return None, None


def _als_text(ausdruck: sp.Expr):
    """sympy-Ausdruck direkt auswertbar machen (auswerter erwartet Text oder Funktion)."""
    roh = sp.lambdify(X, ausdruck, modules="numpy")
    return lambda x: roh(x)


@lru_cache(maxsize=256)
def _stellen_gecacht(term, kontext_eintraege: tuple, name) -> Stellen:
    kontext = dict(kontext_eintraege)
    f = auswerter(term, kontext, name)
    xs = _RASTER
    ys = f(xs)
    d1, d2 = _ableitungen(term, kontext, name)
    try:
        ys1 = d1(xs) if d1 else np.gradient(ys, xs)
        ys2 = d2(xs) if d2 else np.gradient(ys1, xs)
    except Exception:  # Ableitung lässt sich nicht auswerten → numerisch
        ys1 = np.gradient(ys, xs)
        ys2 = np.gradient(ys1, xs)

    skala = np.nanmedian(np.abs(ys)) if np.isfinite(ys).any() else 1.0
    pol = False
    polstellen: list[float] = []
    x_stellen: list[float] = []
    y_stellen: list[float] = []

    def stetig(i: int, j: int) -> bool:
        return (np.isfinite(ys[i]) and np.isfinite(ys[j])
                and abs(ys[i] - ys[j]) < 1e-2 * (abs(ys[i]) + abs(ys[j])) + 1e-3 * (skala + 1))

    def steil(i: int, j: int) -> bool:
        """Steigen die Werte zur Sprungstelle hin stark an (wie an einer Polstelle)?"""
        spitze = max(abs(ys[i]), abs(ys[j]))
        weiter = [abs(ys[k]) for k in (i - 20, j + 20) if 0 <= k < len(ys) and np.isfinite(ys[k])]
        if spitze > 10 * (skala + 1):
            return True
        # Betrag wächst auf beiden Seiten gleichmäßig zur Stelle hin (bei sin auf grobem Raster nicht)
        for seite in (range(i - 6, i + 1), range(j + 6, j - 1, -1)):
            werte = [abs(ys[k]) for k in seite if 0 <= k < len(ys)]
            if len(werte) < 7 or not all(np.isfinite(werte)) or any(b <= a for a, b in zip(werte, werte[1:])):
                return False
        return bool(weiter) and spitze > 5 * max(weiter)

    for werte, art in ((ys, "null"), (ys1, "extrem"), (ys2, "wende")):
        endlich = werte[np.isfinite(werte)]
        rauschen = 1e-9 * float(np.median(np.abs(endlich))) if art != "null" and endlich.size else 0.0
        for i, j in _vorzeichenwechsel(werte, rauschen):
            x = (xs[i] + xs[j]) / 2
            x_stellen.append(x)
            if art == "null":
                if (not stetig(i, j) and np.isfinite(ys[i]) and np.isfinite(ys[j])
                        and steil(i, j)):  # nur ein grobes Raster (sin weit draußen) ist kein Pol
                    pol = True  # Vorzeichenwechsel mit Sprung, z. B. 1/x bei 0
                    polstellen.append(x)
                continue
            y = float(f(np.array([x]))[0])
            if not math.isfinite(y) or abs(y) > 1e4 * (skala + 1):
                pol = True      # „Extremstelle“ mitten in einer Polstelle, z. B. 1/x² bei 0
                polstellen.append(x)
            elif stetig(i, j):
                y_stellen.append((x, y))
    # Ränder der Definitionsmenge (z. B. ln(x) bei 0, sqrt(x-2) bei 2) – aber nicht dort, wo die
    # Werte nur zu groß für den Rechner werden (e^x bei x ≈ 710)
    endlich = np.isfinite(ys)
    for i in np.nonzero(endlich[:-1] != endlich[1:])[0]:
        j = i + 1 if endlich[i + 1] else i
        if abs(ys[j]) < 1e100:
            x_stellen.append(float(xs[j]))
    y0 = float(f(np.array([0.0]))[0])

    # nahe beieinander liegende Stellen zusammenfassen
    x_stellen = sorted(x_stellen)
    zusammen: list[float] = []
    for x in x_stellen:
        if not zusammen or abs(x - zusammen[-1]) > 1e-6 * max(1.0, abs(x)):
            zusammen.append(x)
    # viele Stellen (periodisch, z. B. sin): nur die nächsten am Ursprung
    if len(zusammen) > MAX_STELLEN:
        radius = sorted(abs(x) for x in zusammen)[MAX_STELLEN - 1] * (1 + 1e-9)
        zusammen = [x for x in zusammen if abs(x) <= radius]
        y_stellen = [(x, y) for x, y in y_stellen if abs(x) <= radius]
    return Stellen(zusammen, [y for _, y in y_stellen if math.isfinite(y)],
                   y0 if math.isfinite(y0) else None, pol, tuple(polstellen))


def interessante_stellen(d, f) -> Stellen:
    kontext = d.termkontext()
    eintraege = tuple(sorted((k, v) for k, v in kontext.items() if isinstance(v, str)))
    try:
        return _stellen_gecacht(f.term, eintraege, f.id)
    except (ValueError, TypeError):
        return Stellen([], [])


# ---------------------------------------------------------------------------- Bereich

def _runder_schritt(wunsch: float, pi: bool) -> float:
    if pi:
        werte = [m * math.pi for m in (1 / 12, 1 / 8, 1 / 6, 1 / 4, 1 / 3, 1 / 2, 1, 2, 4, 5, 10, 20, 50, 100)]
    else:
        werte = [m * 10.0 ** e for e in range(-3, 7) for m in (1, 2, 2.5, 5)]
    return min(werte, key=lambda s: abs(math.log(s / wunsch)))


def _runden(von: float, bis: float, pi: bool) -> tuple[float, float, float]:
    schritt = _runder_schritt((bis - von) / ZIEL_SCHRITTE, pi)
    start = math.floor(von / schritt + 0.02) * schritt  # 2 % Spielraum gegen Rundungsreste
    ende = math.ceil(bis / schritt - 0.02) * schritt
    return round(start, 10), round(ende, 10), schritt


def x_bereich(d, funktionen) -> tuple[float, float]:
    """Ungerundeter x-Bereich, der alle interessanten Stellen (und den Ursprung) zeigt."""
    xs = [0.0]
    pol = False
    for f in funktionen:
        st = interessante_stellen(d, f)
        xs += st.x
        pol |= st.pol
        if f.von is not None:
            xs.append(f.von)
        if f.bis is not None:
            xs.append(f.bis)
    von, bis = min(xs), max(xs)
    if -STANDARD_BREITE / 2 <= von and bis <= STANDARD_BREITE / 2:
        if not pol and len(set(round(x, 6) for x in xs)) >= 4 and bis - von < STANDARD_BREITE / 2:
            # viele Stellen auf engem Raum (x³ − x: alles zwischen −1 und 1): näher heran, sonst
            # wird der Graph zu einem steilen Strich gequetscht
            breite = max(4.0, 2 * (bis - von))
            mitte = (von + bis) / 2
            return mitte - breite / 2, mitte + breite / 2
        return -STANDARD_BREITE / 2, STANDARD_BREITE / 2   # passt ins übliche −5 … 5
    if bis - von < STANDARD_BREITE * 0.8:
        # wenige, nahe Stellen (z. B. x², 2x+1, ln x): Standardbreite um diese Stellen herum
        mitte = (von + bis) / 2
        return mitte - STANDARD_BREITE / 2, mitte + STANDARD_BREITE / 2
    rand = 0.12 * (bis - von)
    return von - rand, bis + rand


def y_bereich(d, funktionen, von: float, bis: float) -> tuple[float, float]:
    """y-Bereich: um die y-Werte der interessanten Stellen herum (Extrema, Nullstellen …).

    Gibt es dafür zu wenige (z. B. e^x), zählen die Funktionswerte im x-Bereich – ohne die
    äußersten 3 %, damit Polstellen den Bereich nicht ins Unendliche ziehen.
    """
    stellen_y = [0.0]
    stichprobe_y = [0.0]
    mit_pol = False
    xs = np.linspace(von, bis, 2001)
    for f in funktionen:
        try:
            ys = d.werte(f)(xs)
        except (ValueError, TypeError):
            continue
        if f.von is not None:
            ys = np.where(xs >= f.von, ys, np.nan)
        if f.bis is not None:
            ys = np.where(xs <= f.bis, ys, np.nan)
        ys = ys[np.isfinite(ys)]
        st = interessante_stellen(d, f)
        if ys.size:
            # an Polstellen gehen die Äste ins Unendliche: dort die äußersten 10 % weglassen
            p = 10 if st.pol else 3
            stichprobe_y += [float(np.percentile(ys, p)), float(np.percentile(ys, 100 - p))]
        stellen_y += st.y
        mit_pol |= st.pol
    unten, oben = min(stellen_y), max(stellen_y)
    if oben - unten > 1e-9:
        rand = 0.25 * (oben - unten)
        unten, oben = unten - rand, oben + rand
        if mit_pol:  # bei Polstellen auch die Äste zeigen
            unten, oben = min(unten, min(stichprobe_y)), max(oben, max(stichprobe_y))
    else:
        unten, oben = min(stichprobe_y), max(stichprobe_y)
        if oben - unten < 1e-9:
            unten, oben = unten - 1, oben + 1
        rand = 0.08 * (oben - unten)
        unten, oben = unten - (rand if unten < 0 else 0.5 * rand), oben + (rand if oben > 0 else 0.5 * rand)
    if not mit_pol and bis - von < STANDARD_BREITE:
        # enger x-Bereich (x³ − x): möglichst gleiche Einheiten, damit die Kurve nicht gestaucht wirkt –
        # höchstens doppelt so hoch wie berechnet
        spanne = oben - unten
        ziel = min(bis - von, 2 * spanne)
        if ziel > spanne:
            mitte = (oben + unten) / 2
            unten, oben = mitte - ziel / 2, mitte + ziel / 2
    if mit_pol:
        # Äste an Polstellen brauchen Platz: wie im Schulbuch möglichst gleiche Einheiten auf beiden
        # Achsen (1/x auf −5 … 5 × −5 … 5), aber höchstens viermal so hoch wie berechnet
        spanne = oben - unten
        ziel = min(bis - von, 4 * spanne)
        if ziel > spanne:
            mitte = (oben + unten) / 2
            unten, oben = mitte - ziel / 2, mitte + ziel / 2
    return unten, oben


K_ACHSE, P_ACHSE, PHI_ACHSE = "$k$", "$P(X=k)$", r"$\varphi(x)$"


def achsen_fuer_verteilung(d) -> None:
    """Achsen passend benennen: k und P(X = k), wenn es Balken gibt, sonst x und φ(x). Eigene
    Beschriftungen bleiben. Mit Balken stehen Zahlen erst ab k = 0."""
    x, y = (K_ACHSE, P_ACHSE) if d.binomiale else ("$x$", PHI_ACHSE)
    if d.x.beschriftung in (None, "", "$x$"):
        d.x.beschriftung = x
    if d.y.beschriftung in (None, "", "$y$", PHI_ACHSE):
        d.y.beschriftung = y
    d.x.pi_einheit = d.y.pi_einheit = False
    if d.binomiale:
        d.x.skala_von = 0.0


def achsen_ohne_verteilung(d, balken: bool = True) -> None:
    """Nach dem Entfernen einer Verteilung (`balken`: Binomialverteilung) die Achsen wieder zurückbenennen."""
    if d.binomiale:
        return
    if d.x.beschriftung == K_ACHSE:
        d.x.beschriftung = "$x$"
    if d.y.beschriftung in (P_ACHSE, PHI_ACHSE):
        d.y.beschriftung = PHI_ACHSE if d.normale else "$y$"
    if balken and d.x.skala_von == 0 and not d.kreise:  # beim Einheitskreis soll links auch keine Skala stehen
        d.x.skala_von = None


def _verteilungs_vorschlag(verteilungen) -> Vorschlag:
    """Alles, was man sehen kann; bei großem n also nur der Teil um den Erwartungswert."""
    von, bis, hoechste = [], [], []
    balken = any(not isinstance(v, Normal) for v in verteilungen)
    weite = 3.5 if balken else 4.2  # so viele σ auf jeder Seite; ohne Balken mit Platz für die Beschriftung
    for v in verteilungen:
        if isinstance(v, Normal):
            von.append(v.mu - weite * v.sigma)
            bis.append(v.mu + weite * v.sigma)
            hoechste.append(float(v.dichte(v.mu)))
            continue
        p = v.wahrscheinlichkeiten()
        k = np.nonzero(p >= 1e-3 * p.max())[0] if v.n > 20 else np.array([0, v.n])
        von.append(int(k[0]) - 0.5)
        bis.append(int(k[-1]) + 0.5)
        hoechste.append(float(p.max()))
    links, rechts, hoch = min(von), max(bis), max(hoechste)
    if 0 < links < 0.3 * rechts:
        links = -0.5 if balken else 0.0  # der Ursprung ist nah genug, um ihn mitzuzeigen
    runde = [m * 10.0 ** e for e in range(-7, 8) for m in (1, 2, 5)]
    if balken:
        schritt = next(s for s in runde if s >= 1 and (rechts - links + 1) / s <= 14)
    else:
        schritt = next(s for s in runde if (rechts - links) / s <= 13)
    start = math.floor(links / schritt + 1e-9) * schritt
    ende = math.ceil(rechts / schritt - 1e-9) * schritt
    y_schritt = next(s for s in runde if 1.08 * hoch / s <= 7)
    y_ende = math.ceil(1.08 * hoch / y_schritt) * y_schritt
    return Vorschlag(round(start, 10), round(ende, 10), round(schritt, 10), 0, round(y_ende, 10), round(y_schritt, 10))


def _bereich(d) -> tuple[float, ...]:
    return d.x.start, d.x.ende, d.x.schritt, d.y.start, d.y.ende, d.y.schritt


def passt_genau(d) -> bool:
    """Ist der Bereich noch so, wie „Auto-Zoom“ ihn einstellt (also nicht von Hand verändert)?"""
    v = vorschlag(d)
    return v is not None and np.allclose(
        _bereich(d), (v.x_start, v.x_ende, v.x_schritt, v.y_start, v.y_ende, v.y_schritt), atol=1e-9)


def vorschlag(d, funktionen=None) -> Vorschlag | None:
    """Bereich, in dem alle (sichtbaren) Funktionen gut zu sehen sind; None ohne Funktionen.
    Gibt es eine Verteilung, richtet er sich nur nach ihr: Funktionen sind dann nur Ergänzungen."""
    verteilungen = [v for v in d.verteilungen if v.sichtbar]
    if verteilungen:
        return _verteilungs_vorschlag(verteilungen)
    funktionen = [f for f in (funktionen if funktionen is not None else d.funktionen) if f.sichtbar]
    if not funktionen:
        return None
    xv, xb = x_bereich(d, funktionen)
    yv, yb = y_bereich(d, funktionen, xv, xb)
    # y-Werte am Rand prüfen: Stellen außerhalb des endgültigen x-Bereichs nicht mitnehmen
    x_start, x_ende, x_schritt = _runden(xv, xb, d.x.pi_einheit)
    y_start, y_ende, y_schritt = _runden(yv, yb, d.y.pi_einheit)
    return Vorschlag(x_start, x_ende, x_schritt, y_start, y_ende, y_schritt)


def anwenden(d, v: Vorschlag) -> None:
    """Vorschlag übernehmen; Unterteilung passend zur neuen Schrittweite."""
    # bisherige Anzahl Unterteilungen merken, bevor sich die Schrittweite ändert
    wunsch = round(d.x.schritt / d.x.subschritt) if d.x.subschritt else None
    for achse, start, ende, schritt in ((d.x, v.x_start, v.x_ende, v.x_schritt),
                                        (d.y, v.y_start, v.y_ende, v.y_schritt)):
        achse.start, achse.ende, achse.schritt = start, ende, schritt
        achse.beschriftung_schritt = None
        if achse.subschritt:
            achse.subschritt = schritt / 2
    unterteilung_angleichen(d, wunsch)


def _rund(wert: float, pi: bool) -> bool:
    """Ist das ein „schöner“ Wert für eine Unterteilung (… 0,2 · 0,25 · 0,4 · 0,5 · 1 …)?"""
    if pi:
        from fractions import Fraction
        q = Fraction(wert / math.pi).limit_denominator(24)
        return abs(float(q) - wert / math.pi) < 1e-9
    mantisse = wert / 10 ** math.floor(math.log10(wert) + 1e-12)
    return any(math.isclose(mantisse, m, rel_tol=1e-6) for m in (1, 2, 2.5, 4, 5))


ERLAUBTE_TEILUNGEN = (2, 5, 4, 10)  # so oft wird ein Schritt höchstens geteilt (in dieser Vorliebe)


def unterteilung_angleichen(d, wunsch: int | None = None) -> None:
    """Untergitter quadratisch halten: beide Achsen bekommen gleich viele Unterteilungen pro Schritt.

    Das Hauptgitter ist quadratisch, wenn beide Achsen gleich viele cm pro Schritt haben. Dann ist
    es auch das Untergitter, wenn beide Schritte gleich oft geteilt werden – z. B. 2,5 in 5 × 0,5 und
    2 in 5 × 0,4. Gewählt wird die kleinste Anzahl (bevorzugt `wunsch`), die auf beiden Achsen
    runde Werte ergibt. Ohne Untergitter oder bei verschiedenen cm pro Schritt bleibt alles, wie es ist.
    """
    x, y = d.x, d.y
    if not (x.subschritt and y.subschritt) or not math.isclose(x.cm_pro_schritt, y.cm_pro_schritt):
        return
    if wunsch not in ERLAUBTE_TEILUNGEN:
        wunsch = 2  # z. B. nach einer seltsamen Eingabe: lieber halbieren als 20 Millimeterkästchen
    kandidaten = [wunsch] + [n for n in ERLAUBTE_TEILUNGEN if n != wunsch]
    for n in kandidaten:
        if all(_rund(a.schritt / n, a.pi_einheit) for a in (x, y)):
            x.subschritt, y.subschritt = x.schritt / n, y.schritt / n
            return


# ---------------------------------------------------------------------------- gut sichtbar?

def gut_sichtbar(d, f) -> bool:
    """Ist die Funktion im aktuellen Bereich ordentlich zu sehen?

    Ja, wenn der Graph auf mindestens 30 % der Breite im Bild verläuft und – falls es
    interessante Stellen gibt – wenigstens eine davon im Bild liegt.
    """
    xs = np.linspace(d.x.start, d.x.ende, 801)
    try:
        ys = d.werte(f)(xs)
    except (ValueError, TypeError):
        return True  # fehlerhafter Term: dafür gibt es eine eigene Meldung
    im_bild = np.isfinite(ys) & (ys >= d.y.start) & (ys <= d.y.ende)
    if f.von is not None or f.bis is not None:
        definiert = np.ones_like(xs, dtype=bool)
        if f.von is not None:
            definiert &= xs >= f.von
        if f.bis is not None:
            definiert &= xs <= f.bis
        if not definiert.any():
            return False
        anteil = im_bild[definiert].mean()
    else:
        anteil = im_bild.mean()
    if anteil < 0.3:
        return False
    stellen = interessante_stellen(d, f).x
    if not stellen:
        return True
    if any(d.x.start <= x <= d.x.ende for x in interessante_stellen(d, f).polstellen):
        return True  # Polstelle im Bild: der Graph ist mit seinen Ästen zu sehen (z. B. 1/x)
    werte = d.werte(f)
    for x in stellen:
        if d.x.start <= x <= d.x.ende:
            y = float(werte(np.array([x]))[0])
            if not math.isfinite(y) or d.y.start <= y <= d.y.ende:
                return True
    return False
