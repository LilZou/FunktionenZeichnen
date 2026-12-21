"""Koordinatensystem im Schulstil zeichnen.

Alles (Achsen, Pfeile, Gitter, Striche, Beschriftungen) wird selbst gezeichnet,
damit es genau so aussieht, wie es im Unterricht üblich ist:
Achsen durch den Ursprung, Pfeilspitze nur in positiver Richtung, maßstabsgetreu in cm.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Literal

import matplotlib
import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Polygon

from .term import auswerter

CM = 1 / 2.54  # Zoll pro cm
RAND_CM = 2.5  # Platz um den Zeichenbereich für Pfeile und Beschriftungen (wird beim Speichern abgeschnitten)

FARBEN = ["#1f4e9c", "#c0392b", "#1e8449", "#d68910", "#7d3c98", "#117a8b"]

SCHRIFTEN = {
    # Name: (Textschrift, Formelschrift) – beide werden mit matplotlib mitgeliefert, kein LaTeX nötig
    "serif": ("STIXGeneral", "stix"),
    "sans": ("DejaVu Sans", "dejavusans"),
}


@dataclass
class Pfeil:
    stil: Literal["gefuellt", "offen", "keine"] = "gefuellt"
    laenge_mm: float = 3.0
    breite_mm: float = 2.2


@dataclass
class Achse:
    start: float = -5
    ende: float = 5
    schritt: float = 1  # Abstand der Gitterlinien und Striche
    beschriftung: str = "$x$"
    beschriftung_schritt: float | None = None  # Abstand der Zahlen; None = schritt
    subschritt: float | None = None  # feines Gitter; None = kein Subgitter
    cm_pro_schritt: float = 1.0  # gleich bei beiden Achsen → quadratisches Gitter


@dataclass
class Gitter:
    anzeigen: bool = True
    staerke_pt: float = 0.6
    grau: float = 0.72  # 0 = schwarz, 1 = weiß
    sub_anzeigen: bool = True
    sub_staerke_pt: float = 0.3
    sub_grau: float = 0.85


@dataclass
class AchsenStil:
    staerke_pt: float = 1.0
    farbe: str = "black"
    pfeil: Pfeil = field(default_factory=Pfeil)
    ueberstand_mm: float = 5.0  # wie weit die Achse über den Zeichenbereich hinausragt
    strich_mm: float = 1.5  # Länge der Skalenstriche (mittig auf der Achse)
    schriftgroesse_pt: float = 11
    null_beschriften: bool = True  # eine „0“ unten links am Ursprung
    zahlen_hintergrund: bool = True  # Zahlen weiß hinterlegen, damit Gitter/Graph sie nicht stören


@dataclass
class Funktion:
    term: str | Callable
    von: float | None = None  # None = ganzer Zeichenbereich
    bis: float | None = None
    farbe: str | None = None  # None = nächste Farbe aus FARBEN
    staerke_pt: float = 1.8
    linienstil: str = "-"
    beschriftung: str | None = None  # z. B. "$f$" oder "$K_f$"
    beschriftung_x: float | None = None  # an welcher Stelle die Beschriftung steht
    rand_links: Literal["voll", "offen"] | None = None  # Randpunkt bei abschnittsweisen Funktionen
    rand_rechts: Literal["voll", "offen"] | None = None
    punkte: int = 2000


def zahl_text(wert: float) -> str:
    """Zahl im deutschen Format: Dezimalkomma, echtes Minuszeichen, ohne überflüssige Nullen."""
    wert = round(wert, 10)
    if wert == 0:
        return "0"
    text = f"{wert:.10f}".rstrip("0").rstrip(".")
    return text.replace("-", "\u2212").replace(".", ",")


def raster(start: float, ende: float, schritt: float) -> list[float]:
    """Alle Vielfachen von schritt im Intervall [start, ende] (robust gegen Rundungsfehler)."""
    erster = math.ceil(start / schritt - 1e-9)
    letzter = math.floor(ende / schritt + 1e-9)
    return [round(k * schritt, 10) for k in range(erster, letzter + 1)]


class Diagramm:
    def __init__(
        self,
        x: Achse | None = None,
        y: Achse | None = None,
        gitter: Gitter | None = None,
        achsen: AchsenStil | None = None,
        schrift: str = "serif",
    ):
        self.x = x or Achse()
        self.y = y or Achse(beschriftung="$y$")
        self.gitter = gitter or Gitter()
        self.achsen = achsen or AchsenStil()
        self.schrift = schrift
        self.funktionen: list[Funktion] = []

    def funktion(self, term: str | Callable, **einstellungen) -> Funktion:
        """Fügt eine Funktion hinzu; Einstellungen wie bei der Klasse Funktion."""
        f = Funktion(term, **einstellungen)
        self.funktionen.append(f)
        return f

    # ------------------------------------------------------------------ Maßstab

    def _mm_x(self, mm: float) -> float:
        """mm auf dem Papier → Einheiten auf der x-Achse."""
        return mm / (self.x.cm_pro_schritt * 10) * self.x.schritt

    def _mm_y(self, mm: float) -> float:
        return mm / (self.y.cm_pro_schritt * 10) * self.y.schritt

    def _breite_cm(self) -> float:
        return (self.x.ende - self.x.start) / self.x.schritt * self.x.cm_pro_schritt

    def _hoehe_cm(self) -> float:
        return (self.y.ende - self.y.start) / self.y.schritt * self.y.cm_pro_schritt

    # ------------------------------------------------------------------ Zeichnen

    def _rc(self) -> dict:
        text, formel = SCHRIFTEN[self.schrift]
        return {
            "font.family": text,
            "mathtext.fontset": formel,
            "font.size": self.achsen.schriftgroesse_pt,
            "axes.unicode_minus": True,
        }

    def zeichne(self) -> Figure:
        with matplotlib.rc_context(self._rc()):
            return self._zeichne()

    def _zeichne(self) -> Figure:
        b, h = self._breite_cm(), self._hoehe_cm()
        fig = Figure(figsize=((b + 2 * RAND_CM) * CM, (h + 2 * RAND_CM) * CM))
        gesamt_b, gesamt_h = b + 2 * RAND_CM, h + 2 * RAND_CM
        ax = fig.add_axes((RAND_CM / gesamt_b, RAND_CM / gesamt_h, b / gesamt_b, h / gesamt_h))
        ax.set_xlim(self.x.start, self.x.ende)
        ax.set_ylim(self.y.start, self.y.ende)
        ax.set_axis_off()

        self._gitter(ax)
        self._achsen(ax)
        for nummer, f in enumerate(self.funktionen):
            self._graph(ax, f, f.farbe or FARBEN[nummer % len(FARBEN)])
        return fig

    def _gitter(self, ax) -> None:
        g = self.gitter
        ebenen = []
        if g.sub_anzeigen and self.x.subschritt and self.y.subschritt:
            ebenen.append((self.x.subschritt, self.y.subschritt, g.sub_staerke_pt, g.sub_grau, 0.5))
        if g.anzeigen:
            ebenen.append((self.x.schritt, self.y.schritt, g.staerke_pt, g.grau, 1.0))
        for sx, sy, staerke, grau, z in ebenen:
            farbe = str(grau)
            ax.vlines(raster(self.x.start, self.x.ende, sx), self.y.start, self.y.ende,
                      colors=farbe, linewidths=staerke, zorder=z)
            ax.hlines(raster(self.y.start, self.y.ende, sy), self.x.start, self.x.ende,
                      colors=farbe, linewidths=staerke, zorder=z)

    def _achsen_lage(self) -> tuple[float, float]:
        """Wo die Achsen liegen: im Ursprung, sonst am Rand des Zeichenbereichs."""
        x0 = min(max(0.0, self.x.start), self.x.ende)  # x-Position der y-Achse
        y0 = min(max(0.0, self.y.start), self.y.ende)  # y-Position der x-Achse
        return x0, y0

    def _achsen(self, ax) -> None:
        a = self.achsen
        x0, y0 = self._achsen_lage()
        x_spitze = self.x.ende + self._mm_x(a.ueberstand_mm)
        y_spitze = self.y.ende + self._mm_y(a.ueberstand_mm)
        linie = dict(color=a.farbe, linewidth=a.staerke_pt, solid_capstyle="butt", clip_on=False, zorder=2)

        # Bei gefüllter Spitze endet die Linie in der Spitze, damit dicke Linien nicht herausschauen
        kuerzung = a.pfeil.laenge_mm / 2 if a.pfeil.stil == "gefuellt" else 0
        ax.plot([self.x.start, x_spitze - self._mm_x(kuerzung)], [y0, y0], **linie)
        ax.plot([x0, x0], [self.y.start, y_spitze - self._mm_y(kuerzung)], **linie)
        self._pfeilspitze(ax, (x_spitze, y0), "x")
        self._pfeilspitze(ax, (x0, y_spitze), "y")

        # Skalenstriche
        s = a.strich_mm / 2
        for xt in raster(self.x.start, self.x.ende, self.x.schritt):
            if xt != x0:
                ax.plot([xt, xt], [y0 - self._mm_y(s), y0 + self._mm_y(s)], **linie)
        for yt in raster(self.y.start, self.y.ende, self.y.schritt):
            if yt != y0:
                ax.plot([x0 - self._mm_x(s), x0 + self._mm_x(s)], [yt, yt], **linie)

        # Zahlen
        hintergrund = (dict(boxstyle="square,pad=0.08", facecolor="white", edgecolor="none")
                       if a.zahlen_hintergrund else None)
        zahl = dict(color=a.farbe, zorder=2.5, clip_on=False, bbox=hintergrund)
        abstand = 1.2 + s  # mm zwischen Achse und Zahl
        for xt in raster(self.x.start, self.x.ende, self.x.beschriftung_schritt or self.x.schritt):
            if xt != x0:
                ax.text(xt, y0 - self._mm_y(abstand), zahl_text(xt), ha="center", va="top", **zahl)
        for yt in raster(self.y.start, self.y.ende, self.y.beschriftung_schritt or self.y.schritt):
            if yt != y0:
                ax.text(x0 - self._mm_x(abstand), yt, zahl_text(yt), ha="right", va="center", **zahl)
        if a.null_beschriften and x0 == 0 and y0 == 0:
            ax.text(-self._mm_x(1.2), -self._mm_y(1.2), "0", ha="right", va="top", **zahl)

        # Achsenbeschriftungen bei den Pfeilspitzen: x unter dem Pfeil, y links vom Pfeil,
        # jeweils so weit außen, dass die letzte Zahl der Achse frei bleibt.
        pt_mm = 25.4 / 72 * a.schriftgroesse_pt
        letzte_x = zahl_text(raster(self.x.start, self.x.ende, self.x.beschriftung_schritt or self.x.schritt)[-1])
        x_frei = self.x.ende + self._mm_x(len(letzte_x) * 0.3 * pt_mm + 1.0)
        y_frei = self.y.ende + self._mm_y(0.35 * pt_mm + 1.0)
        achsentext = dict(color=a.farbe, zorder=2.5, clip_on=False)
        ax.text(x_frei, y0 - self._mm_y(abstand), self.x.beschriftung, ha="left", va="top", **achsentext)
        ax.text(x0 - self._mm_x(abstand), y_frei, self.y.beschriftung, ha="right", va="bottom", **achsentext)

    def _pfeilspitze(self, ax, spitze: tuple[float, float], richtung: str) -> None:
        p = self.achsen.pfeil
        if p.stil == "keine":
            return
        sx, sy = spitze
        if richtung == "x":
            l, w = self._mm_x(p.laenge_mm), self._mm_y(p.breite_mm / 2)
            ecken = [(sx - l, sy + w), (sx, sy), (sx - l, sy - w)]
        else:
            l, w = self._mm_y(p.laenge_mm), self._mm_x(p.breite_mm / 2)
            ecken = [(sx - w, sy - l), (sx, sy), (sx + w, sy - l)]
        a = self.achsen
        if p.stil == "gefuellt":
            ax.add_patch(Polygon(ecken, closed=True, facecolor=a.farbe, edgecolor=a.farbe,
                                 linewidth=a.staerke_pt * 0.5, joinstyle="miter", clip_on=False, zorder=2))
        else:
            xs, ys = zip(*ecken)
            ax.plot(xs, ys, color=a.farbe, linewidth=a.staerke_pt, solid_joinstyle="miter",
                    solid_capstyle="butt", clip_on=False, zorder=2)

    def _graph(self, ax, f: Funktion, farbe: str) -> None:
        von = self.x.start if f.von is None else max(f.von, self.x.start)
        bis = self.x.ende if f.bis is None else min(f.bis, self.x.ende)
        if von >= bis:
            return
        werte = auswerter(f.term)
        xs = np.linspace(von, bis, f.punkte)
        ys = werte(xs)

        # Polstellen: bei riesigen Sprüngen zwischen Nachbarpunkten die Linie unterbrechen
        sprung = np.abs(np.diff(ys)) > 2 * (self.y.ende - self.y.start)
        ys[1:][sprung] = np.nan

        ax.plot(xs, ys, color=farbe, linewidth=f.staerke_pt, linestyle=f.linienstil,
                solid_capstyle="round", zorder=3)

        for art, xr in ((f.rand_links, von), (f.rand_rechts, bis)):
            if art is None:
                continue
            yr = float(werte(np.array([xr]))[0])
            ax.plot([xr], [yr], marker="o", markersize=2.8 * f.staerke_pt,
                    markeredgewidth=f.staerke_pt * 0.8, markeredgecolor=farbe,
                    markerfacecolor=farbe if art == "voll" else "white", zorder=3.5, clip_on=False)

        if f.beschriftung:
            xb = f.beschriftung_x if f.beschriftung_x is not None else von + 0.85 * (bis - von)
            yb = float(werte(np.array([xb]))[0])
            if math.isfinite(yb):
                ax.annotate(f.beschriftung, (xb, yb), xytext=(4, 4), textcoords="offset points",
                            color=farbe, ha="left", va="bottom", zorder=4)

    # ------------------------------------------------------------------ Speichern

    def speichern(self, pfad: str | Path, dpi: int = 300) -> Path:
        """Speichert als PDF, SVG oder PNG (je nach Dateiendung), maßstabsgetreu."""
        pfad = Path(pfad)
        pfad.parent.mkdir(parents=True, exist_ok=True)
        with matplotlib.rc_context(self._rc()):
            fig = self._zeichne()
            fig.savefig(pfad, dpi=dpi, bbox_inches="tight", pad_inches=0.1)
        return pfad
