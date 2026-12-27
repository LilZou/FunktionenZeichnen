"""Koordinatensystem im Schulstil zeichnen.

Alles (Achsen, Pfeile, Gitter, Striche, Beschriftungen) wird selbst gezeichnet,
damit es genau so aussieht, wie es im Unterricht üblich ist:
Achsen durch den Ursprung, Pfeilspitze nur in positiver Richtung, maßstabsgetreu in cm.
"""

from __future__ import annotations

import io
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Literal

import matplotlib
import numpy as np
from matplotlib.font_manager import FontProperties
from matplotlib.mathtext import MathTextParser
from matplotlib.collections import PolyCollection
from matplotlib.figure import Figure
from matplotlib.patches import Polygon

from .term import auswerter, polstellen

CM = 1 / 2.54  # Zoll pro cm
RAND_CM = 2.5  # Platz um den Zeichenbereich für Pfeile und Beschriftungen (wird beim Speichern abgeschnitten)

KLEINSTER_SCHRITT_CM = 0.4  # beim Einpassen: engere Schritte werden zu größeren zusammengefasst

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
    beschriftung: str | None = None  # None = "$x$" bzw. "$y$"
    beschriftung_schritt: float | None = None  # Abstand der Zahlen; None = schritt
    subschritt: float | None = None  # feines Gitter; None = kein Subgitter
    cm_pro_schritt: float = 1.0  # gleich bei beiden Achsen → quadratisches Gitter
    pi_einheit: bool = False  # Zahlen als Vielfache von π schreiben (π/2, π, 3π/2 …)
    skala_von: float | None = None  # Striche und Zahlen nur in diesem Bereich (None = ganze Achse)
    skala_bis: float | None = None
    zusatzwerte: tuple[float, ...] = ()  # weitere Striche mit Zahl, z. B. π/4
    gitter_nur_in_skala: bool = False  # Gitter nur über dem Skalenbereich


@dataclass
class Gitter:
    anzeigen: bool = True
    staerke_pt: float = 0.6
    grau: float = 0.72  # 0 = schwarz, 1 = weiß
    sub_anzeigen: bool = True
    sub_staerke_pt: float = 0.3
    sub_grau: float = 0.85
    # "geschlossen": Linie rundherum, alle anderen enden genau dort;
    # "ueberstehend": die Linien ragen an allen Seiten ein halbes Unterteilungs-Kästchen hinaus
    rand: Literal["geschlossen", "ueberstehend"] = "geschlossen"


@dataclass
class AchsenStil:
    staerke_pt: float = 1.0
    farbe: str = "black"
    pfeil: Pfeil = field(default_factory=Pfeil)
    ueberstand_mm: float = 5.0  # wie weit die Achse über den Zeichenbereich hinausragt
    strich_mm: float = 1.5  # Länge der Skalenstriche (mittig auf der Achse)
    schriftgroesse_pt: float = 11  # Zahlen an den Achsen
    titel_schriftgroesse_pt: float = 14  # Achsenbeschriftungen wie x, y, „t in s“
    null_beschriften: bool = True  # eine „0“ unten links am Ursprung
    zahlen_hintergrund: bool = False  # Zahlen weiß hinterlegen (sieht über Flächen oft merkwürdig aus)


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
    polstellen_linie: bool = False  # senkrechte Asymptoten dünn gestrichelt einzeichnen
    punkte: int = 2000
    beschriftung_versatz: tuple[float, float] = (0.0, 0.0)  # Beschriftung verschieben: mm nach rechts, oben
    beschriftung_groesse_pt: float | None = None  # Schriftgröße der Beschriftung (None: wie die Zahlen)
    beschriftung_hintergrund: bool = False  # weißes Kästchen hinter der Beschriftung
    sichtbar: bool = True  # False: wird nicht gezeichnet (z. B. Ausgangsfunktion f, nur g = f(x-2) zeigen)
    id: str | None = None  # eindeutiger Kurzname, z. B. "g"; wird sonst automatisch vergeben


@dataclass
class Kreis:
    """Kreis, der auf dem Papier immer rund ist – auch bei verschieden skalierten Achsen."""
    mittelpunkt: tuple[float, float] = (0.0, 0.0)
    radius: float = 1.0
    radius_einheit: Literal["y", "x", "cm"] = "y"  # Radius gemessen in Einheiten der y-/x-Achse oder in cm
    links_an_y_achse: bool = False  # Mittelpunkt automatisch links neben der y-Achse (auf der x-Achse)
    abstand_mm: float = 12.0  # Abstand des Kreises zur y-Achse (bei links_an_y_achse)
    farbe: str = "black"
    staerke_pt: float = 1.2
    linienstil: str = "-"
    fuellen: bool = False
    name: str | None = None  # z. B. k oder s_1 – erscheint in der Ebenenliste
    name_anzeigen: bool = False  # Namen auch im Bild zeigen
    beschriftung_versatz: tuple[float, float] = (0.0, 0.0)  # Beschriftung verschieben: mm nach rechts, oben
    beschriftung_groesse_pt: float | None = None  # Schriftgröße der Beschriftung (None: wie die Zahlen)
    beschriftung_hintergrund: bool = False  # weißes Kästchen hinter der Beschriftung
    sichtbar: bool = True  # False: wird nicht gezeichnet (z. B. Ausgangsfunktion f, nur g = f(x-2) zeigen)
    id: str | None = None


Position = Literal["oben", "unten", "links", "rechts",
                   "oben rechts", "oben links", "unten rechts", "unten links"]

_RICHTUNG = {
    "oben": (0, 1), "unten": (0, -1), "links": (-1, 0), "rechts": (1, 0),
    "oben rechts": (1, 1), "oben links": (-1, 1), "unten rechts": (1, -1), "unten links": (-1, -1),
}


@dataclass
class Punkt:
    x: float
    y: float | None = None  # None = Punkt liegt auf der Funktion `auf` oder auf dem Kreis `kreis`
    auf: Funktion | None = None
    kreis: Kreis | None = None  # Punkt auf dem Kreis beim Winkel `winkel` (in Grad)
    winkel: float = 0.0
    name: str | None = None  # z. B. "P" oder "S_1" (wird kursiv gesetzt)
    koordinaten: bool = False  # „(2 | 3)“ hinter den Namen schreiben
    position: Position = "oben rechts"  # wo die Beschriftung steht
    stil: Literal["voll", "offen", "kreuz"] = "voll"
    farbe: str = "black"
    groesse_mm: float = 1.6
    beschriftung_versatz: tuple[float, float] = (0.0, 0.0)  # Beschriftung verschieben: mm nach rechts, oben
    beschriftung_groesse_pt: float | None = None  # Schriftgröße der Beschriftung (None: wie die Zahlen)
    beschriftung_hintergrund: bool = False  # weißes Kästchen hinter der Beschriftung
    sichtbar: bool = True  # False: wird nicht gezeichnet (z. B. Ausgangsfunktion f, nur g = f(x-2) zeigen)
    id: str | None = None  # eindeutiger Kurzname, z. B. "g"; wird sonst automatisch vergeben


@dataclass
class Steigungsdreieck:
    funktion: Funktion
    x1: float
    x2: float
    form: Literal["unten", "oben"] = "unten"  # unten: erst waagrecht, dann senkrecht
    beschriftung_dx: str | None = "auto"  # "auto" = Zahlenwert, None = keine, sonst eigener Text
    beschriftung_dy: str | None = "auto"
    farbe: str | None = None  # None = Farbe der Funktion
    staerke_pt: float = 1.0
    rechter_winkel: bool = True
    beschriftung_versatz: tuple[float, float] = (0.0, 0.0)  # Beschriftung verschieben: mm nach rechts, oben
    beschriftung_groesse_pt: float | None = None  # Schriftgröße der Beschriftung (None: wie die Zahlen)
    beschriftung_hintergrund: bool = False  # weißes Kästchen hinter der Beschriftung
    sichtbar: bool = True  # False: wird nicht gezeichnet (z. B. Ausgangsfunktion f, nur g = f(x-2) zeigen)
    id: str | None = None  # eindeutiger Kurzname, z. B. "g"; wird sonst automatisch vergeben


@dataclass
class Winkel:
    # art "frei": Scheitel und je ein Punkt auf den beiden Schenkeln
    scheitel: tuple[float, float] | None = None
    punkt1: tuple[float, float] | None = None
    punkt2: tuple[float, float] | None = None
    # art "steigung": Schnittwinkel von geraden[0] mit der x-Achse
    # art "schnitt": spitzer Schnittwinkel von geraden[0] und geraden[1]
    # (bei "steigung" und "schnitt" wählt `variante` einen der vier Winkel am Schnittpunkt:
    #  0 der spitze Schnittwinkel, 1 sein Nebenwinkel, 2 sein Scheitelwinkel, 3 der andere Nebenwinkel)
    # art "kreis": Winkel am Kreismittelpunkt von der positiven x-Richtung bis `kreiswinkel` (in Grad)
    art: Literal["frei", "steigung", "schnitt", "kreis"] = "frei"
    geraden: tuple[Funktion, ...] = ()
    kreis: Kreis | None = None
    kreiswinkel: float = 60.0
    variante: int = 0
    beschriftung: str | None = r"$\alpha$"
    radius_mm: float = 9.0
    farbe: str = "black"
    staerke_pt: float = 0.8
    fuellen: bool = True  # Winkelfeld leicht einfärben
    schenkel: bool = False  # nur bei art "frei": Strecken vom Scheitel zu punkt1 und punkt2 zeichnen
    gradzahl: bool = False  # Gradzahl (auf dem Papier gemessen) an die Beschriftung hängen
    beschriftung_versatz: tuple[float, float] = (0.0, 0.0)  # Beschriftung verschieben: mm nach rechts, oben
    beschriftung_groesse_pt: float | None = None  # Schriftgröße der Beschriftung (None: wie die Zahlen)
    beschriftung_hintergrund: bool = False  # weißes Kästchen hinter der Beschriftung
    sichtbar: bool = True  # False: wird nicht gezeichnet (z. B. Ausgangsfunktion f, nur g = f(x-2) zeigen)
    id: str | None = None  # eindeutiger Kurzname, z. B. "g"; wird sonst automatisch vergeben


Endpunkt = Literal["frei", "kreis", "mitte", "funktion", "lot", "an_punkt"]


@dataclass
class Strecke:
    """Strecke zwischen zwei Endpunkten. Jeder Endpunkt ist
    frei (punkt), auf einem Kreis (kreis + winkel in Grad), der Kreismittelpunkt (kreis),
    auf einer Funktion (funktion + x) oder das Lot des anderen Endpunkts auf die x-Achse."""
    art1: Endpunkt = "frei"
    punkt1: tuple[float, float] | None = None
    kreis1: Kreis | None = None
    winkel1: float = 0.0
    funktion1: Funktion | None = None
    x1: float = 0.0
    bezug1: Punkt | None = None  # Art "an_punkt": Endpunkt ist dieser Punkt
    art2: Endpunkt = "frei"
    punkt2: tuple[float, float] | None = None
    kreis2: Kreis | None = None
    winkel2: float = 0.0
    funktion2: Funktion | None = None
    x2: float = 0.0
    bezug2: Punkt | None = None
    farbe: str = "black"
    staerke_pt: float = 1.0
    linienstil: str = "-"
    pfeil: Literal["keine", "anfang", "ende", "beide"] = "keine"  # Pfeilspitze an Endpunkt 1, 2 oder beiden
    pfeil_mm: float = 3.0  # Länge der Pfeilspitze
    pfeil_stil: Literal["gefuellt", "offen"] = "gefuellt"
    name: str | None = None  # z. B. k oder s_1 – erscheint in der Ebenenliste
    name_anzeigen: bool = False  # Namen auch im Bild zeigen
    beschriftung_versatz: tuple[float, float] = (0.0, 0.0)  # Beschriftung verschieben: mm nach rechts, oben
    beschriftung_groesse_pt: float | None = None  # Schriftgröße der Beschriftung (None: wie die Zahlen)
    beschriftung_hintergrund: bool = False  # weißes Kästchen hinter der Beschriftung
    sichtbar: bool = True  # False: wird nicht gezeichnet (z. B. Ausgangsfunktion f, nur g = f(x-2) zeigen)
    id: str | None = None


@dataclass
class Vektor:
    """Vektorpfeil mit Anfangspunkt und Komponenten dx, dy in Einheiten der Achsen.

    Anfang und Ende können an einem Punkt oder am Anfang bzw. an der Spitze eines anderen Vektors sitzen:
    - nur der Anfang (`bezug`) oder keins von beiden: die Spitze ergibt sich aus dx, dy
    - auch das Ende (`ende_bezug`): dx, dy ergeben sich aus beiden Enden (z. B. Summenvektor)
    - Ende gesetzt und `anfang_aus_ende`: dx, dy bleiben, der Anfang ergibt sich aus dem Ende
    """
    dx: float = 1.0
    dy: float = 1.0
    anfang: tuple[float, float] = (0.0, 0.0)
    bezug: Punkt | Vektor | None = None  # beginnt an diesem Punkt oder Vektor (statt bei `anfang`)
    bezug_teil: Literal["spitze", "anfang"] = "spitze"  # bei einem Vektor: an welchem Ende
    ende_bezug: Punkt | Vektor | None = None  # endet an diesem Punkt oder Vektor
    ende_teil: Literal["spitze", "anfang"] = "spitze"
    anfang_aus_ende: bool = False
    farbe: str = "black"
    staerke_pt: float = 1.5
    linienstil: str = "-"
    pfeil_mm: float = 3.0  # Länge der Pfeilspitze
    pfeil_stil: Literal["gefuellt", "offen"] = "gefuellt"
    name: str | None = None  # z. B. a, F_G oder AB – der Pfeil darüber kommt von selbst dazu
    name_anzeigen: bool = True
    beschriftung_versatz: tuple[float, float] = (0.0, 0.0)
    beschriftung_groesse_pt: float | None = None
    beschriftung_hintergrund: bool = False
    sichtbar: bool = True
    id: str | None = None


@dataclass
class Flaeche:
    """Fläche zwischen einer Funktion und der x-Achse oder zwischen zwei Funktionen (Integral)."""
    oben: Funktion | None = None
    unten: Funktion | None = None  # None: x-Achse
    von: float = 0.0
    bis: float = 1.0
    farbe: str | None = None  # None: Farbe der Funktion `oben`
    deckkraft: float = 0.25
    schraffur: bool = False  # zusätzlich schraffieren (gut für Schwarz-Weiß-Druck)
    schraffur_umgekehrt: bool = False  # Schraffur \\\ statt ///
    # True: Flächeninhalt (Teile unter der x-Achse bzw. unter der anderen Kurve zählen positiv, im Integral
    # steht dann |…|); False: Wert des Integrals – kann negativ oder 0 sein, wenn sich Teile aufheben
    betrag: bool = True
    # Näherung des Integrals durch Rechtecke (nur zur x-Achse, also ohne `unten`): "" normale Fläche,
    # "unter" Untersumme, "ober" Obersumme, "beide". Teile unter der x-Achse zählen negativ.
    streifen: Literal["", "unter", "ober", "beide"] = ""
    streifen_anzahl: int = 10
    farbe_unter: str = "#1e8449"  # Rechtecke der Untersumme
    farbe_ober: str = "#d68910"  # Rechtecke der Obersumme
    # Beschriftung: "" keine, "summe" U_4 = 3,75 (nur bei Streifen), "inhalt" A ≈ 4,5, "integral" ∫ f(x) dx mit Grenzen, "integral_wert" ∫ … = 4,5,
    # sonst eigener Text
    beschriftung: str = ""
    beschriftung_versatz: tuple[float, float] = (0.0, 0.0)  # Beschriftung verschieben: mm nach rechts, oben
    beschriftung_groesse_pt: float | None = None  # Schriftgröße der Beschriftung (None: wie die Zahlen)
    beschriftung_hintergrund: bool = False  # weißes Kästchen hinter der Beschriftung
    sichtbar: bool = True
    id: str | None = None

    @property
    def summe(self) -> str:
        """Welche Summe gezeichnet wird – zwischen zwei Funktionen gibt es keine."""
        return self.streifen if self.unten is None else ""

    @property
    def mit_betrag(self) -> bool:
        """Flächeninhalt statt Integralwert? Ober- und Untersumme nähern immer den Integralwert an."""
        return self.betrag and not self.summe


SIGMA_BEREICHE = {"sigma1": 1, "sigma2": 2, "sigma3": 3}  # markiert: μ ± 1σ, 2σ, 3σ


class Verteilung:
    """Gemeinsames von Binomial- und Normalverteilung."""

    def sigma_grenzen(self) -> tuple[float, float] | None:
        """μ − kσ und μ + kσ, wenn ein σ-Bereich hervorgehoben ist, sonst None."""
        k = SIGMA_BEREICHE.get(self.markiert)
        return None if k is None else (self.mu - k * self.sigma, self.mu + k * self.sigma)

    def beschriftung(self) -> list[str]:
        """Zeilen der Beschriftung im Bild, je nach Auswahl: Wahrscheinlichkeit, darunter μ und σ."""
        zeilen = [f"${self.formel()}$"] if self.wert_anzeigen and self.markiert else []
        stellen = 4 if isinstance(self, Normal) else 2  # bei der Normalverteilung sind μ und σ eingegeben
        werte = [rf"{name} {_wert_formel(wert, stellen)}" for name, wert, an in
                 ((r"\mu", self.mu, self.mu_anzeigen), (r"\sigma", self.sigma, self.sigma_anzeigen)) if an]
        return zeilen + ([f"${r'\quad '.join(werte)}$"] if werte else [])


@dataclass
class Binomial(Verteilung):
    """Binomialverteilung: Balken mit P(X = k) mittig über k; ein Bereich kann hervorgehoben werden."""
    n: int = 10
    p: float = 0.5
    farbe: str = "#1f4e9c"
    breite: float = 1.0  # Balkenbreite; bei 1 ist die Fläche des Balkens die Wahrscheinlichkeit
    deckkraft: float = 0.35
    # hervorgehoben: "" nichts, "gleich" X = von, "hoechstens" X ≤ bis, "mindestens" X ≥ von, "zwischen" von ≤ X ≤ bis,
    # "sigma1" … "sigma3" μ ± 1σ … 3σ
    markiert: Literal["", "gleich", "hoechstens", "mindestens", "zwischen", "sigma1", "sigma2", "sigma3"] = ""
    von: int = 0
    bis: int = 0
    farbe_markiert: str = "#d68910"
    schraffur: bool = False  # hervorgehobene Balken schraffieren (gut für Schwarz-Weiß-Druck)
    schraffur_umgekehrt: bool = False  # Schraffur \\\ statt ///
    wert_anzeigen: bool = False  # z. B. P(3 ≤ X ≤ 7) ≈ 0,8906 über die hervorgehobenen Balken schreiben
    mu_anzeigen: bool = False  # Erwartungswert und Standardabweichung in die Beschriftung aufnehmen
    sigma_anzeigen: bool = False
    normalkurve: bool = False  # Glockenkurve mit gleichem Erwartungswert und gleicher Standardabweichung
    farbe_normalkurve: str = "#c0392b"
    beschriftung_versatz: tuple[float, float] = (0.0, 0.0)
    beschriftung_groesse_pt: float | None = None
    beschriftung_hintergrund: bool = False
    sichtbar: bool = True
    id: str | None = None

    @property
    def mu(self) -> float:
        return self.n * self.p

    @property
    def sigma(self) -> float:
        return math.sqrt(self.n * self.p * (1 - self.p))

    def wahrscheinlichkeiten(self) -> np.ndarray:
        """P(X = k) für k = 0 … n (über Logarithmen, damit auch große n gehen)."""
        n, p = self.n, self.p
        if p <= 0 or p >= 1:
            ergebnis = np.zeros(n + 1)
            ergebnis[0 if p <= 0 else n] = 1.0
            return ergebnis
        a, b = math.log(p), math.log1p(-p)
        return np.array([math.exp(math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
                                  + k * a + (n - k) * b) for k in range(n + 1)])

    def grenzen(self) -> tuple[int, int] | None:
        """Kleinstes und größtes hervorgehobenes k (kann leer sein: erstes > zweites); None ohne Bereich."""
        if not self.markiert:
            return None
        if sigma := self.sigma_grenzen():  # alle ganzen k in μ ± kσ (mit Spielraum für Rundungsreste)
            return max(math.ceil(sigma[0] - 1e-9), 0), min(math.floor(sigma[1] + 1e-9), self.n)
        von = 0 if self.markiert == "hoechstens" else self.von
        bis = {"gleich": self.von, "mindestens": self.n}.get(self.markiert, self.bis)
        return max(von, 0), min(bis, self.n)

    def wert(self) -> float | None:
        """Wahrscheinlichkeit des hervorgehobenen Bereichs."""
        grenzen = self.grenzen()
        if grenzen is None:
            return None
        a, b = grenzen
        return min(1.0, math.fsum(self.wahrscheinlichkeiten()[a:b + 1])) if a <= b else 0.0

    def formel(self) -> str:
        """Hervorgehobener Bereich mit Wert (ohne $), z. B. P(X \\leq 3) \\approx 0{,}1719."""
        wert = self.wert()
        if wert is None:
            return ""
        if self.markiert in SIGMA_BEREICHE:
            von, bis = self.grenzen()
            return rf"P({von} \leq X \leq {bis}) {_wert_formel(wert, 4)}"
        ereignis = {"gleich": f"X = {self.von}", "hoechstens": rf"X \leq {self.bis}",
                    "mindestens": rf"X \geq {self.von}",
                    "zwischen": rf"{self.von} \leq X \leq {self.bis}"}[self.markiert]
        return f"P({ereignis}) {_wert_formel(wert, 4)}"


@dataclass
class Normal(Verteilung):
    """Normalverteilung: Glockenkurve (Dichte); ein Bereich kann als Fläche hervorgehoben werden."""
    mu: float = 0.0
    sigma: float = 1.0
    farbe: str = "#1f4e9c"
    staerke_pt: float = 1.5
    deckkraft: float = 0.35  # der hervorgehobenen Fläche
    # hervorgehoben: "" nichts, "hoechstens" X ≤ bis, "mindestens" X ≥ von, "zwischen" von ≤ X ≤ bis,
    # "sigma1" … "sigma3" μ ± 1σ … 3σ
    markiert: Literal["", "hoechstens", "mindestens", "zwischen", "sigma1", "sigma2", "sigma3"] = ""
    von: float = -1.0
    bis: float = 1.0
    farbe_markiert: str = "#d68910"
    schraffur: bool = False
    schraffur_umgekehrt: bool = False
    wert_anzeigen: bool = False
    mu_anzeigen: bool = False
    sigma_anzeigen: bool = False
    beschriftung_versatz: tuple[float, float] = (0.0, 0.0)
    beschriftung_groesse_pt: float | None = None
    beschriftung_hintergrund: bool = False
    sichtbar: bool = True
    id: str | None = None

    def dichte(self, x):
        return np.exp(-((np.asarray(x, dtype=float) - self.mu) / self.sigma) ** 2 / 2) / (
            self.sigma * math.sqrt(2 * math.pi))

    def grenzen(self) -> tuple[float, float] | None:
        """Hervorgehobener Bereich (offene Seite: ±∞); None ohne Bereich."""
        if not self.markiert:
            return None
        if self.markiert in SIGMA_BEREICHE:
            return self.sigma_grenzen()
        return (-math.inf if self.markiert == "hoechstens" else self.von,
                math.inf if self.markiert == "mindestens" else self.bis)

    def wert(self) -> float | None:
        """Wahrscheinlichkeit des hervorgehobenen Bereichs."""
        grenzen = self.grenzen()
        if grenzen is None:
            return None
        a, b = ((g - self.mu) / (self.sigma * math.sqrt(2)) for g in grenzen)
        if a >= b:
            return 0.0
        # erfc auf der passenden Seite, damit auch sehr kleine Wahrscheinlichkeiten stimmen
        return (math.erfc(a) - math.erfc(b)) / 2 if a > 0 else (math.erfc(-b) - math.erfc(-a)) / 2

    def formel(self) -> str:
        """Hervorgehobener Bereich mit Wert (ohne $), z. B. P(X \\leq 1) \\approx 0{,}8413."""
        wert = self.wert()
        if wert is None:
            return ""
        von, bis = _zahl_formel(self.von), _zahl_formel(self.bis)
        k = SIGMA_BEREICHE.get(self.markiert, 1)
        abstand = r"\sigma" if k == 1 else rf"{k}\sigma"
        sigma_bereich = rf"\mu{{-}}{abstand} \leq X \leq \mu{{+}}{abstand}"
        ereignis = {**dict.fromkeys(SIGMA_BEREICHE, sigma_bereich),
                    "hoechstens": rf"X \leq {bis}", "mindestens": rf"X \geq {von}",
                    "zwischen": rf"{von} \leq X \leq {bis}"}[self.markiert]
        ergebnis = _wert_formel(wert, 4)
        if wert not in (0.0, 0.5):  # nur diese Werte sind genau, auch 0,99999… ist nicht gleich 1
            ergebnis = ergebnis.replace("=", r"\approx")
        return f"P({ereignis}) {ergebnis}"


@dataclass
class Text:
    """Freier Text, z. B. zur Beschriftung von Bewegungsabschnitten in einem s-t-Diagramm.

    lage: "koordinaten" (x, y im Koordinatensystem), "papier" (x mm von links, y mm von oben im
    Zeichenbereich – bleibt beim Verschieben stehen) oder "funktion" (über der Kurve von `funktion`
    bei x; mit `entlang` parallel zur Kurve gedreht). Formeln mit $…$ sind möglich.
    """
    text: str = "Text"
    lage: Literal["koordinaten", "papier", "funktion"] = "koordinaten"
    x: float = 0.0
    y: float = 0.0
    funktion: Funktion | None = None
    entlang: bool = False  # bei lage "funktion": in Richtung der Kurve drehen
    winkel: float = 0.0  # Drehung in Grad (zusätzlich zu `entlang`)
    farbe: str = "black"
    schrift: Literal["serif", "sans"] | None = None  # None: wie das Diagramm
    beschriftung_versatz: tuple[float, float] = (0.0, 0.0)
    beschriftung_groesse_pt: float | None = None
    beschriftung_hintergrund: bool = False
    sichtbar: bool = True
    id: str | None = None


@dataclass
class Bereich:
    """Hilfslinie(n) x = a (bzw. y = a) bis zum Bildrand, auf Wunsch mit eingefärbtem Bereich dazwischen."""
    richtung: Literal["senkrecht", "waagrecht"] = "senkrecht"  # senkrecht: Linien x = von und x = bis
    von: float = 0.0
    bis: float | None = None  # None: nur eine Linie
    linien: bool = True
    farbe: str = "#555555"
    staerke_pt: float = 0.8
    linienstil: str = "--"
    deckkraft: float = 0.12  # 0: Bereich nicht einfärben
    sichtbar: bool = True
    id: str | None = None


def bereich_text(e: "Bereich") -> str:
    v = "x" if e.richtung == "senkrecht" else "y"
    if e.bis is None:
        return f"Hilfslinie {v} = {zahl_text(e.von)}"
    a, b = sorted((e.von, e.bis))
    return f"Bereich {zahl_text(a)} ≤ {v} ≤ {zahl_text(b)}"


def pi_text(wert: float) -> str | None:
    """Vielfaches von π als Formel: 3π/2 → $\\frac{3\\pi}{2}$; None, wenn es kein einfaches Vielfaches ist."""
    from fractions import Fraction
    q = wert / math.pi
    bruch = Fraction(q).limit_denominator(24)
    if abs(float(bruch) - q) > 1e-9:
        return None
    if bruch == 0:
        return "0"
    vorzeichen = "-" if bruch < 0 else ""
    p, n = abs(bruch.numerator), bruch.denominator
    zaehler = r"\pi" if p == 1 else rf"{p}\pi"
    return f"${vorzeichen}{zaehler}$" if n == 1 else f"${vorzeichen}\\dfrac{{{zaehler}}}{{{n}}}$"


def zahl_text(wert: float) -> str:
    """Zahl im deutschen Format: Dezimalkomma, echtes Minuszeichen, ohne überflüssige Nullen."""
    wert = round(wert, 10)
    if wert == 0:
        return "0"
    text = f"{wert:.10f}".rstrip("0").rstrip(".")
    return text.replace("-", "\u2212").replace(".", ",")


def abschneiden(xs: np.ndarray, ys: np.ndarray, unten: float, oben: float) -> tuple[np.ndarray, np.ndarray]:
    """Kurve exakt am unteren/oberen Rand abschneiden (Schnittpunkte mit dem Rand werden eingefügt).

    So ist die Grafik auch in Programmen richtig, die den SVG-Ausschneiderahmen (clipPath)
    nicht beachten, z. B. Qt-basierte Bildbetrachter.
    """
    aus_x: list[float] = []
    aus_y: list[float] = []

    def luecke():
        if aus_x and not math.isnan(aus_y[-1]):
            aus_x.append(math.nan)
            aus_y.append(math.nan)

    vorher = None
    for x, y in zip(xs.tolist(), ys.tolist()):
        if not math.isfinite(y):
            vorher = None
            luecke()
            continue
        if vorher is None:
            if unten <= y <= oben:
                aus_x.append(x)
                aus_y.append(y)
            vorher = (x, y)
            continue
        x0, y0 = vorher
        # Teil des Segments (Parameter t von 0 bis 1), der zwischen unten und oben liegt
        if y == y0:
            t0, t1 = (0.0, 1.0) if unten <= y <= oben else (1.0, 0.0)
        else:
            ta, tb = (unten - y0) / (y - y0), (oben - y0) / (y - y0)
            t0, t1 = max(0.0, min(ta, tb)), min(1.0, max(ta, tb))
        if t0 <= t1:
            if t0 > 0:  # Kurve kommt von außen herein
                luecke()
                aus_x.append(x0 + t0 * (x - x0))
                aus_y.append(y0 + t0 * (y - y0))
            aus_x.append(x0 + t1 * (x - x0))
            aus_y.append(y0 + t1 * (y - y0))
            if t1 < 1:  # Kurve verlässt den Bereich
                luecke()
        vorher = (x, y)
    return np.array(aus_x), np.array(aus_y)


def abschneiden_rechteck(xs, ys, x_von, x_bis, y_von, y_bis) -> tuple[np.ndarray, np.ndarray]:
    """Linienzug exakt am Rechteck abschneiden (erst oben/unten, dann links/rechts)."""
    xs, ys = abschneiden(np.asarray(xs, float), np.asarray(ys, float), y_von, y_bis)
    ys, xs = abschneiden(ys, xs, x_von, x_bis)
    return xs, ys


def raster(start: float, ende: float, schritt: float) -> list[float]:
    """Alle Vielfachen von schritt im Intervall [start, ende] (robust gegen Rundungsfehler)."""
    erster = math.ceil(start / schritt - 1e-9)
    letzter = math.floor(ende / schritt + 1e-9)
    return [round(k * schritt, 10) for k in range(erster, letzter + 1)]


FESTE_EBENEN = ("gitter", "achsen", "zahlen", "achsentitel")

# Standardreihenfolge neuer Elemente: Winkelbögen liegen hinter Achsen und Graphen, Punkte ganz oben
FUNKTIONSNAMEN = ("f", "g", "h", "k", "p", "q", "u", "v")  # Namen für neue Funktionen, danach f1, f2 …

_ID_PRAEFIX = {Funktion: "f", Punkt: "punkt", Steigungsdreieck: "dreieck", Winkel: "winkel",
               Kreis: "kreis", Strecke: "strecke", Vektor: "vektor", Flaeche: "flaeche", Binomial: "binomial", Normal: "normal", Text: "text", Bereich: "bereich"}

_RANG = {"gitter": 0, Winkel: 1, "achsen": 2, "zahlen": 3, "achsentitel": 3,
         Funktion: 4, Kreis: 4, Steigungsdreieck: 5, Strecke: 5, Vektor: 5, Punkt: 6, Flaeche: 1, Binomial: 1, Normal: 1, Text: 7, Bereich: 1}


def _rang(e) -> int:
    return _RANG[e] if isinstance(e, str) else _RANG[type(e)]


def ebenen_name(e) -> str:
    if isinstance(e, str):
        return {"gitter": "Gitter", "achsen": "Achsen", "zahlen": "Zahlen an den Achsen",
                "achsentitel": "Achsenbeschriftung"}[e]
    if isinstance(e, Funktion):
        return f"Funktion {e.beschriftung or e.term}"
    if isinstance(e, Punkt):
        return f"Punkt {e.name or ''}".strip()
    if isinstance(e, Steigungsdreieck):
        return f"Steigungsdreieck an {e.funktion.beschriftung or e.funktion.term}"
    if isinstance(e, Kreis):
        return f"Kreis {e.name or e.id}"
    if isinstance(e, Strecke):
        return f"Strecke {e.name or e.id}"
    if isinstance(e, Vektor):
        return f"Vektor {e.name or e.id}"
    if isinstance(e, Flaeche):
        return flaechen_text(e)
    if isinstance(e, Binomial):
        return binomial_text(e)
    if isinstance(e, Normal):
        return normal_text(e)
    if isinstance(e, Text):
        return f"Text {e.text}"
    if isinstance(e, Bereich):
        return bereich_text(e)
    return f"Winkel {e.beschriftung or ''}".strip()


def _name_formel(name: str) -> str:
    """Name kursiv wie in der Mathematik: s_1 → $s_1$ (Text mit $ bleibt unverändert)."""
    return name if "$" in name else f"${name}$"


def vektor_formel(name: str) -> str:
    """Name mit Pfeil darüber: a → $\\vec{a}$, F_G → $\\vec{F}_G$, AB → langer Pfeil (Text mit $ bleibt)."""
    if "$" in name:
        return name
    kern, strich, index = name.partition("_")
    if len(kern) == 1 or re.fullmatch(r"\\[A-Za-z]+", kern):
        kern = rf"\vec{{{kern}}}"
    elif kern:
        kern = rf"\overset{{\longrightarrow}}{{{kern}}}"
    return f"${kern}{strich}{index}$"


def binomial_text(e: "Binomial") -> str:
    return f"Binomialverteilung B({e.n}; {zahl_text(round(e.p, 4))})"


def normal_text(e: "Normal") -> str:
    return f"Normalverteilung μ = {zahl_text(round(e.mu, 4))}, σ = {zahl_text(round(e.sigma, 4))}"


def _zahl_formel(wert: float) -> str:
    """Zahl für mathtext: Dezimalkomma und Vorzeichen ohne zusätzlichen Abstand."""
    return zahl_text(round(wert, 4)).replace(",", "{,}").replace("−", "{−}")


def _wert_formel(wert: float, stellen: int = 2) -> str:
    """'= 4{,}5' oder '\\approx 10{,}67' (gerundet auf `stellen` Nachkommastellen)."""
    gerundet = round(wert, stellen)
    if gerundet == 0:
        gerundet = 0.0  # kein „−0“
    genau = abs(wert - gerundet) < (1e-6 if stellen <= 2 else 1e-9) * max(1.0, abs(wert))
    zeichen = "=" if genau else r"\approx"
    # {−}: Vorzeichen, kein Rechenzeichen – sonst setzt mathtext dahinter einen Abstand
    return f"{zeichen} {zahl_text(gerundet).replace(',', '{,}').replace('−', '{−}')}"


def flaechen_text(e: "Flaeche") -> str:
    oben = e.oben.id if e.oben else "?"
    if e.summe:
        art = {"unter": "Untersumme", "ober": "Obersumme", "beide": "Unter- und Obersumme"}[e.summe]
        return f"{art} von {oben} von {zahl_text(e.von)} bis {zahl_text(e.bis)}"
    if e.unten is None:
        return f"Fläche unter {oben} von {zahl_text(e.von)} bis {zahl_text(e.bis)}"
    return f"Fläche zwischen {oben} und {e.unten.id} von {zahl_text(e.von)} bis {zahl_text(e.bis)}"


def _gerade_m_b(f: Funktion, funktionen=None) -> tuple[float, float]:
    """Steigung und y-Achsenabschnitt einer Geraden (prüft, ob es wirklich eine ist)."""
    werte = auswerter(f.term, funktionen, f.id)
    y0, y1, y2 = (float(v) for v in werte(np.array([0.0, 1.0, 2.0])))
    m, b = y1 - y0, y0
    if not math.isclose(y2, b + 2 * m, rel_tol=1e-9, abs_tol=1e-9):
        raise ValueError(f"{f.term!r} ist keine Gerade")
    return m, b


class Diagramm:
    def __init__(
        self,
        x: Achse | None = None,
        y: Achse | None = None,
        gitter: Gitter | None = None,
        achsen: AchsenStil | None = None,
        schrift: str = "serif",
        kaestchen_cm: float | None = None,
    ):
        self.x = x or Achse()
        self.y = y or Achse()
        if self.x.beschriftung is None:
            self.x.beschriftung = "$x$"
        if self.y.beschriftung is None:
            self.y.beschriftung = "$y$"
        self.gitter = gitter or Gitter()
        self.achsen = achsen or AchsenStil()
        self.schrift = schrift
        # feste Kästchengröße auf dem Papier (None: „cm pro Schritt“ gilt, wie bei den Achsen eingestellt)
        self.kaestchen_cm = kaestchen_cm
        self.kaestchen_anwenden()
        # Zeichenreihenfolge von unten nach oben: feste Ebenen (Texte) und eigene Elemente (Objekte)
        self.ebenen: list = list(FESTE_EBENEN)
        self.ausgeblendet: set[str] = set()  # feste Ebenen, die nicht gezeichnet werden (außer "gitter")

    def kaestchen_anwenden(self) -> None:
        """Bei fester Kästchengröße: cm pro Schritt daraus berechnen (nach jeder Änderung von Schritt
        oder Unterteilung). Ein Kästchen ist eine Unterteilung, ohne Unterteilung ein ganzer Schritt."""
        if self.kaestchen_cm:
            for achse in (self.x, self.y):
                achse.cm_pro_schritt = round(self.kaestchen_cm * achse.schritt / (achse.subschritt or achse.schritt), 6)

    # ------------------------------------------------------------------ Sichtbarkeit

    def ist_sichtbar(self, e) -> bool:
        if e == "gitter":
            return self.gitter.anzeigen
        if isinstance(e, str):
            return e not in self.ausgeblendet
        return e.sichtbar

    def sichtbar_setzen(self, e, an: bool) -> None:
        """Ebene ein- oder ausblenden; ausgeblendete Elemente bleiben erhalten (auch für Bezüge)."""
        if e == "gitter":
            self.gitter.anzeigen = an
        elif isinstance(e, str):
            (self.ausgeblendet.discard if an else self.ausgeblendet.add)(e)
        else:
            e.sichtbar = an

    # ------------------------------------------------------------------ Ebenen

    @property
    def funktionen(self) -> list[Funktion]:
        return [e for e in self.ebenen if isinstance(e, Funktion)]

    @property
    def punkte(self) -> list[Punkt]:
        return [e for e in self.ebenen if isinstance(e, Punkt)]

    @property
    def dreiecke(self) -> list[Steigungsdreieck]:
        return [e for e in self.ebenen if isinstance(e, Steigungsdreieck)]

    @property
    def winkel_liste(self) -> list[Winkel]:
        return [e for e in self.ebenen if isinstance(e, Winkel)]

    @property
    def kreise(self) -> list[Kreis]:
        return [e for e in self.ebenen if isinstance(e, Kreis)]

    @property
    def strecken(self) -> list[Strecke]:
        return [e for e in self.ebenen if isinstance(e, Strecke)]

    @property
    def vektoren(self) -> list[Vektor]:
        return [e for e in self.ebenen if isinstance(e, Vektor)]

    @property
    def flaechen(self) -> list[Flaeche]:
        return [e for e in self.ebenen if isinstance(e, Flaeche)]

    @property
    def binomiale(self) -> list[Binomial]:
        return [e for e in self.ebenen if isinstance(e, Binomial)]

    @property
    def normale(self) -> list[Normal]:
        return [e for e in self.ebenen if isinstance(e, Normal)]

    @property
    def verteilungen(self) -> list[Verteilung]:
        return [e for e in self.ebenen if isinstance(e, Verteilung)]

    @property
    def texte(self) -> list[Text]:
        return [e for e in self.ebenen if isinstance(e, Text)]

    @property
    def bereiche(self) -> list[Bereich]:
        return [e for e in self.ebenen if isinstance(e, Bereich)]

    def _index(self, element) -> int:
        for i, e in enumerate(self.ebenen):
            if e is element or (isinstance(element, str) and e == element):
                return i
        raise ValueError(f"{element!r} ist keine Ebene dieses Diagramms")

    def element(self, id: str):
        """Element über seine id finden."""
        for e in self.ebenen:
            if not isinstance(e, str) and e.id == id:
                return e
        raise KeyError(f"Kein Element mit der id {id!r}")

    def _einfuegen(self, element) -> None:
        """Neues Element an seine Standardstelle: über allen Ebenen mit gleichem oder kleinerem Rang."""
        vergeben = {e.id for e in self.ebenen if not isinstance(e, str)} | set(FESTE_EBENEN)
        if element.id is None:
            if isinstance(element, Punkt) and element.name and element.name not in vergeben:
                element.id = element.name
            elif isinstance(element, Funktion) and (frei := [n for n in FUNKTIONSNAMEN if n not in vergeben]):
                element.id = frei[0]
            else:
                praefix = _ID_PRAEFIX[type(element)]
                nummer = 1
                while f"{praefix}{nummer}" in vergeben:
                    nummer += 1
                element.id = f"{praefix}{nummer}"
        elif element.id in vergeben:
            raise ValueError(f"Die id {element.id!r} ist schon vergeben")
        self._einfuegen_ohne_id(element)

    def _einfuegen_ohne_id(self, element) -> None:
        rang = _rang(element)
        stelle = 0
        for i, e in enumerate(self.ebenen):
            if _rang(e) <= rang:
                stelle = i + 1
        self.ebenen.insert(stelle, element)

    def nach_vorne(self, element) -> None:
        """Ebene ganz nach oben (wird zuletzt gezeichnet). Element: Objekt oder z. B. "zahlen"."""
        self.ebenen.append(self.ebenen.pop(self._index(element)))

    def nach_hinten(self, element) -> None:
        """Ebene ganz nach unten (wird zuerst gezeichnet)."""
        self.ebenen.insert(0, self.ebenen.pop(self._index(element)))

    def ueber(self, element, bezug) -> None:
        """Ebene direkt über `bezug` legen."""
        e = self.ebenen.pop(self._index(element))
        self.ebenen.insert(self._index(bezug) + 1, e)

    def unter(self, element, bezug) -> None:
        """Ebene direkt unter `bezug` legen."""
        e = self.ebenen.pop(self._index(element))
        self.ebenen.insert(self._index(bezug), e)

    def ebenen_uebersicht(self) -> list[str]:
        """Lesbare Liste der Ebenen von oben nach unten (wie später in der GUI)."""
        return [ebenen_name(e) for e in reversed(self.ebenen)]

    # ------------------------------------------------------------------ Terme

    def termkontext(self) -> dict:
        """Name → Term aller Funktionen, damit sich Terme aufeinander beziehen können (g(x) = f(x-2))."""
        return {f.id: f.term for f in self.funktionen if f.id}

    def werte(self, f: Funktion):
        """Auswerter für die Funktion f – Bezüge auf andere Funktionen werden eingesetzt."""
        return auswerter(f.term, self.termkontext(), f.id)

    # ------------------------------------------------------------------ Elemente hinzufügen

    def funktion(self, term: str | Callable, **einstellungen) -> Funktion:
        """Fügt eine Funktion hinzu; Einstellungen wie bei der Klasse Funktion."""
        f = Funktion(term, **einstellungen)
        if f.farbe is None:  # Farbe beim Hinzufügen festlegen, damit Umsortieren sie nicht ändert
            f.farbe = FARBEN[len(self.funktionen) % len(FARBEN)]
        self._einfuegen(f)
        return f

    def punkt(self, x: float, y: float | None = None, **einstellungen) -> Punkt:
        """Setzt einen Punkt; ohne y muss `auf=<Funktion>` oder `kreis=<Kreis>, winkel=…` angegeben werden."""
        p = Punkt(x, y, **einstellungen)
        if p.y is None and p.auf is None and p.kreis is None:
            raise ValueError("Punkt braucht y, auf=<Funktion> oder kreis=<Kreis>")
        self._einfuegen(p)
        return p

    def steigungsdreieck(self, funktion: Funktion, x1: float, x2: float, **einstellungen) -> Steigungsdreieck:
        """Gestricheltes Steigungsdreieck zwischen den Graphpunkten bei x1 und x2."""
        d = Steigungsdreieck(funktion, x1, x2, **einstellungen)
        self._einfuegen(d)
        return d

    def winkel(self, scheitel, punkt1, punkt2, **einstellungen) -> Winkel:
        """Markiert den Winkel (kleiner als 180°) zwischen den Strahlen Scheitel→Punkt1 und Scheitel→Punkt2."""
        w = Winkel(tuple(scheitel), tuple(punkt1), tuple(punkt2), **einstellungen)
        self.winkel_geometrie(w)
        self._einfuegen(w)
        return w

    def kreis(self, mittelpunkt=(0.0, 0.0), radius: float = 1.0, **einstellungen) -> Kreis:
        """Kreis, auf dem Papier immer rund. Radius in Einheiten der y-Achse (radius_einheit="y")."""
        k = Kreis(tuple(mittelpunkt), radius, **einstellungen)
        self._einfuegen(k)
        return k

    def strecke(self, **einstellungen) -> Strecke:
        """Strecke; Endpunkte siehe Klasse Strecke, z. B. art1="kreis", kreis1=k, winkel1=60."""
        s = Strecke(**einstellungen)
        self.strecken_punkte(s)  # Fehler sofort melden
        self._einfuegen(s)
        return s

    def vektor(self, dx: float, dy: float, anfang=(0.0, 0.0), **einstellungen) -> Vektor:
        """Vektorpfeil mit den Komponenten dx, dy ab `anfang` (oder ab dem Punkt `bezug`)."""
        v = Vektor(dx, dy, tuple(anfang), **einstellungen)
        self.vektor_punkte(v)  # Fehler sofort melden
        self._einfuegen(v)
        return v

    def flaeche(self, oben: Funktion, von: float, bis: float, unten: Funktion | None = None,
                **einstellungen) -> Flaeche:
        """Fläche zwischen `oben` und der x-Achse (oder der Funktion `unten`) von `von` bis `bis`."""
        fl = Flaeche(oben, unten, von, bis, **einstellungen)
        self._einfuegen(fl)
        return fl

    def binomial(self, n: int, p: float, achsen: bool = True, **einstellungen) -> Binomial:
        """Binomialverteilung; mit `achsen` werden die Achsen zu k und P(X = k) und passend eingeteilt."""
        return self._verteilung(Binomial(n, p, **einstellungen), achsen)

    def normalverteilung(self, mu: float = 0, sigma: float = 1, achsen: bool = True, **einstellungen) -> Normal:
        """Glockenkurve; mit `achsen` heißt die y-Achse φ(x), und der Bereich passt zu μ und σ."""
        if sigma <= 0:
            raise ValueError("sigma muss größer als 0 sein")
        return self._verteilung(Normal(mu, sigma, **einstellungen), achsen)

    def _verteilung(self, v, achsen: bool):
        self._einfuegen(v)
        if achsen:
            from . import autofokus
            autofokus.achsen_fuer_verteilung(self)
            if v.sichtbar:
                autofokus.anwenden(self, autofokus.vorschlag(self))
        return v

    def text(self, text: str, x: float = 0.0, y: float = 0.0, **einstellungen) -> Text:
        """Freier Text bei (x, y); mit lage="funktion", funktion=f über der Kurve, siehe Klasse Text."""
        t = Text(text, x=x, y=y, **einstellungen)
        if t.lage == "funktion" and t.funktion is None:
            raise ValueError("Text an einer Funktion braucht funktion=…")
        self._einfuegen(t)
        return t

    def bereich(self, von: float, bis: float | None = None, **einstellungen) -> Bereich:
        """Hilfslinien x = von und x = bis (richtung="waagrecht": y = …) mit eingefärbtem Bereich."""
        b = Bereich(von=von, bis=bis, **einstellungen)
        self._einfuegen(b)
        return b

    def schnittstellen(self, f: Funktion, g: Funktion | None, von: float, bis: float) -> list[float]:
        """x-Werte, an denen sich f und g (bzw. f und die x-Achse) im Intervall schneiden."""
        xs = np.linspace(von, bis, 4001)
        werte_f = self.werte(f)
        werte_g = self.werte(g) if g is not None else (lambda x: np.zeros_like(x))
        diff = werte_f(xs) - werte_g(xs)
        ergebnis = [float(x) for x, d in zip(xs, diff) if d == 0]
        for i in np.nonzero(np.isfinite(diff[:-1]) & np.isfinite(diff[1:]) & (diff[:-1] * diff[1:] < 0))[0]:
            a, b = xs[i], xs[i + 1]
            if abs(diff[i] - diff[i + 1]) > 1e3 * (abs(diff[i]) + abs(diff[i + 1]) + 1):
                continue  # Polstelle, kein Schnittpunkt
            for _ in range(50):
                m = (a + b) / 2
                dm = float(werte_f(np.array([m]))[0] - werte_g(np.array([m]))[0])
                if np.sign(dm) == np.sign(diff[i]):
                    a = m
                else:
                    b = m
            ergebnis.append(round((a + b) / 2, 9))
        return sorted(ergebnis)

    def flaecheninhalt(self, fl: Flaeche) -> float:
        """Flächeninhalt (immer positiv, auch wenn sich die Kurven schneiden)."""
        xs = np.linspace(min(fl.von, fl.bis), max(fl.von, fl.bis), 4001)
        y1 = self.werte(fl.oben)(xs)
        y2 = self.werte(fl.unten)(xs) if fl.unten is not None else np.zeros_like(xs)
        abstand = np.abs(y1 - y2)
        return float(np.sum((abstand[1:] + abstand[:-1]) / 2 * np.diff(xs)))

    def kreiswinkel(self, kreis: Kreis, grad: float, **einstellungen) -> Winkel:
        """Winkel am Kreismittelpunkt von der positiven x-Richtung bis `grad`."""
        return self._winkel_mit_geraden("kreis", (), dict(kreis=kreis, kreiswinkel=grad, **einstellungen))

    def steigungswinkel(self, gerade: Funktion, **einstellungen) -> Winkel:
        """Schnittwinkel einer Geraden mit der x-Achse (von der positiven x-Richtung aus gemessen)."""
        return self._winkel_mit_geraden("steigung", (gerade,), einstellungen)

    def schnittwinkel(self, g1: Funktion, g2: Funktion, **einstellungen) -> Winkel:
        """Spitzer Schnittwinkel zweier Geraden im Schnittpunkt."""
        return self._winkel_mit_geraden("schnitt", (g1, g2), einstellungen)

    def _winkel_mit_geraden(self, art, geraden, einstellungen) -> Winkel:
        w = Winkel(art=art, geraden=tuple(geraden), **einstellungen)
        self.winkel_geometrie(w)  # Fehler (keine Gerade, parallel …) sofort melden
        self._einfuegen(w)
        return w

    def winkel_geometrie(self, w: Winkel) -> tuple[tuple, tuple, tuple]:
        """Scheitel und je ein Punkt auf beiden Schenkeln – bei Geraden-Winkeln aus den aktuellen Termen."""
        if w.art == "kreis":
            if w.kreis is None:
                raise ValueError("Für einen Winkel am Kreis wird ein Kreis gebraucht")
            mitte = self.kreis_mitte(w.kreis)
            return mitte, (mitte[0] + self._mm_x(10), mitte[1]), self.kreis_punkt(w.kreis, w.kreiswinkel)
        if w.art == "frei":
            if w.scheitel is None or w.punkt1 is None or w.punkt2 is None:
                raise ValueError("Ein freier Winkel braucht scheitel, punkt1 und punkt2")
            return tuple(w.scheitel), tuple(w.punkt1), tuple(w.punkt2)
        if w.art == "steigung":
            m, b = _gerade_m_b(w.geraden[0], self.termkontext())
            if abs(m) < 1e-12:
                raise ValueError("Die Gerade ist parallel zur x-Achse")
            return self._vier_winkel(w, (-b / m, 0.0), (1.0, 0.0), (1.0, m))
        if w.art == "schnitt":
            m1, b1 = _gerade_m_b(w.geraden[0], self.termkontext())
            m2, b2 = _gerade_m_b(w.geraden[1], self.termkontext())
            if abs(m1 - m2) < 1e-12:
                raise ValueError("Die Geraden sind parallel")
            xs = (b2 - b1) / (m1 - m2)
            ys = m1 * xs + b1
            return self._vier_winkel(w, (xs, ys), (1.0, m1), (1.0, m2))
        raise ValueError(f"Unbekannte Winkel-Art {w.art!r}")

    def _vier_winkel(self, w: Winkel, scheitel, u, v) -> tuple[tuple, tuple, tuple]:
        """Einer der vier Winkel zwischen zwei Richtungen u, v: zuerst der spitze (auf dem Papier
        gemessen), dann je nach `w.variante` Nebenwinkel (1, 3) oder Scheitelwinkel (2)."""
        u, v = np.array(u, dtype=float), np.array(v, dtype=float)
        massstab = np.array([self._mm_pro_x(), self._mm_pro_y()])
        if (u * massstab) @ (v * massstab) < 0:
            v = -v  # so ist der Winkel zwischen u und v spitz
        su, sv = {0: (1, 1), 1: (-1, 1), 2: (-1, -1), 3: (1, -1)}[w.variante % 4]
        sx, sy = scheitel
        return ((sx, sy), (sx + su * u[0], sy + su * u[1]), (sx + sv * v[0], sy + sv * v[1]))

    # ------------------------------------------------------------------ Kreis und Strecke

    def kreis_radius_mm(self, k: Kreis) -> float:
        faktor = {"y": self._mm_pro_y(), "x": self._mm_pro_x(), "cm": 10.0}[k.radius_einheit]
        return k.radius * faktor

    def kreis_mitte(self, k: Kreis) -> tuple[float, float]:
        if not k.links_an_y_achse:
            return tuple(k.mittelpunkt)
        x0, y0 = self._achsen_lage()
        return x0 - self._mm_x(self.kreis_radius_mm(k) + k.abstand_mm), y0

    def kreis_punkt(self, k: Kreis, grad: float) -> tuple[float, float]:
        """Punkt auf dem Kreis beim Winkel `grad` (gemessen auf dem Papier, gegen den Uhrzeigersinn)."""
        cx, cy = self.kreis_mitte(k)
        r = self.kreis_radius_mm(k)
        t = math.radians(grad)
        return cx + self._mm_x(r * math.cos(t)), cy + self._mm_y(r * math.sin(t))

    def _endpunkt(self, s: Strecke, i: int, tiefe: int = 0) -> tuple[float, float]:
        art = getattr(s, f"art{i}")
        if art == "frei":
            p = getattr(s, f"punkt{i}")
            if p is None:
                raise ValueError(f"Endpunkt {i}: Koordinaten fehlen")
            return float(p[0]), float(p[1])
        if art in ("kreis", "mitte"):
            k = getattr(s, f"kreis{i}")
            if k is None:
                raise ValueError(f"Endpunkt {i}: Kreis fehlt")
            return self.kreis_punkt(k, getattr(s, f"winkel{i}")) if art == "kreis" else self.kreis_mitte(k)
        if art == "funktion":
            f = getattr(s, f"funktion{i}")
            if f is None:
                raise ValueError(f"Endpunkt {i}: Funktion fehlt")
            x = getattr(s, f"x{i}")
            return x, float(self.werte(f)(np.array([x]))[0])
        if art == "an_punkt":
            p = getattr(s, f"bezug{i}")
            if p is None:
                raise ValueError(f"Endpunkt {i}: Punkt fehlt")
            return self.punkt_lage(p)
        if art == "lot":
            if tiefe:
                raise ValueError("Nicht beide Endpunkte können ein Lot sein")
            anderer = self._endpunkt(s, 3 - i, tiefe=1)
            return anderer[0], self._achsen_lage()[1]
        raise ValueError(f"Unbekannte Endpunkt-Art {art!r}")

    def strecken_punkte(self, s: Strecke) -> tuple[tuple[float, float], tuple[float, float]]:
        return self._endpunkt(s, 1), self._endpunkt(s, 2)

    def vektor_punkte(self, v: Vektor) -> tuple[tuple[float, float], tuple[float, float]]:
        """Anfangspunkt und Spitze."""
        return self._vektor_teil(v, "anfang"), self._vektor_teil(v, "spitze")

    def _vektor_teil(self, v: Vektor, teil: str, unterwegs: frozenset = frozenset()) -> tuple[float, float]:
        if (id(v), teil) in unterwegs:
            raise ValueError("Die Vektoren hängen im Kreis voneinander ab")
        unterwegs |= {(id(v), teil)}
        aus_ende = v.anfang_aus_ende and v.ende_bezug is not None
        if teil == "anfang":
            if aus_ende:
                x, y = self._vektor_teil(v, "spitze", unterwegs)
                return x - v.dx, y - v.dy
            bezug, bezug_teil = v.bezug, v.bezug_teil
            if bezug is None:
                return float(v.anfang[0]), float(v.anfang[1])
        else:
            bezug, bezug_teil = v.ende_bezug, v.ende_teil
            if bezug is None:
                x, y = self._vektor_teil(v, "anfang", unterwegs)
                return x + v.dx, y + v.dy
        if isinstance(bezug, Vektor):
            return self._vektor_teil(bezug, bezug_teil, unterwegs)
        return self.punkt_lage(bezug)

    def vektor_loesen(self, v: Vektor, von: list) -> None:
        """Verbindungen zu den Elementen `von` lösen (vor deren Entfernen); der Vektor bleibt, wo er ist."""
        am_anfang = any(v.bezug is e for e in von)
        am_ende = any(v.ende_bezug is e for e in von)
        if not (am_anfang or am_ende):
            return
        (x1, y1), (x2, y2) = self.vektor_punkte(v)
        lage_klar = all(math.isfinite(w) for w in (x1, y1, x2, y2))
        if am_ende:
            if lage_klar:
                v.dx, v.dy = round(x2 - x1, 9), round(y2 - y1, 9)
            if v.anfang_aus_ende:
                am_anfang = True
            v.ende_bezug, v.anfang_aus_ende = None, False
        if am_anfang:
            if lage_klar:
                v.anfang = (round(x1, 9), round(y1, 9))
            v.bezug = None

    # ------------------------------------------------------------------ Skala

    def skalenbereich(self, achse: Achse) -> tuple[float, float]:
        von = achse.start if achse.skala_von is None else max(achse.start, achse.skala_von)
        bis = achse.ende if achse.skala_bis is None else min(achse.ende, achse.skala_bis)
        return von, bis

    def _skalenwerte(self, achse: Achse, schritt: float) -> list[float]:
        von, bis = self.skalenbereich(achse)
        werte = raster(von, bis, schritt) if von <= bis else []
        for z in achse.zusatzwerte:
            if achse.start - 1e-9 <= z <= achse.ende + 1e-9 and all(abs(z - w) > 1e-9 for w in werte):
                werte.append(z)
        return sorted(werte)

    def zahl_beschriftung(self, achse: Achse, wert: float) -> str:
        if achse.pi_einheit:
            text = pi_text(wert)
            if text is not None:
                return text
        return zahl_text(wert)

    # ------------------------------------------------------------------ Maßstab

    def _mm_pro_x(self) -> float:
        return self.x.cm_pro_schritt * 10 / self.x.schritt

    def _mm_pro_y(self) -> float:
        return self.y.cm_pro_schritt * 10 / self.y.schritt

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

        zeichner = {
            "gitter": self._gitter, "achsen": self._achsen,
            "zahlen": self._zahlen, "achsentitel": self._achsentitel,
            Funktion: self._graph, Steigungsdreieck: self._dreieck, Winkel: self._winkel, Punkt: self._punkt,
            Kreis: self._kreis, Strecke: self._strecke, Vektor: self._vektor, Flaeche: self._flaeche, Binomial: self._binomial, Normal: self._normal,
            Text: self._text, Bereich: self._bereich,
        }
        for nummer, e in enumerate(self.ebenen):
            z = 10 * (nummer + 1)  # jede Ebene hat 10 Stufen Platz für ihre Teile
            if not self.ist_sichtbar(e):
                continue
            if isinstance(e, str):
                zeichner[e](ax, z)
            else:
                zeichner[type(e)](ax, e, z)
        return fig

    def text_lage(self, t: Text) -> tuple[float, float]:
        """Ankerpunkt des Textes in Koordinaten."""
        if t.lage == "papier":
            return self.x.start + self._mm_x(t.x), self.y.ende - self._mm_y(t.y)
        if t.lage == "funktion":
            if t.funktion is None:
                raise ValueError("Text: Funktion fehlt")
            return t.x, float(self.werte(t.funktion)(np.array([t.x]))[0])
        return t.x, t.y

    def _text(self, ax, t: Text, z: float) -> None:
        if not t.text:
            return
        x, y = self.text_lage(t)
        if not self._im_bereich(x, y, rand_mm=5):
            return
        winkel = t.winkel
        va = "center"
        if t.lage == "funktion":
            va = "bottom"  # über der Kurve, nicht auf ihr
            if t.entlang:
                h = 1e-4 * max(self.x.ende - self.x.start, 1e-6)
                links, rechts = (float(v) for v in self.werte(t.funktion)(np.array([t.x - h, t.x + h])))
                if math.isfinite(rechts - links):
                    m = (rechts - links) / (2 * h) * self._mm_pro_y() / self._mm_pro_x()
                    winkel += math.degrees(math.atan(m))
            # 1 mm Abstand von der Kurve, senkrecht zur Schrift
            w = math.radians(winkel)
            x, y = x - self._mm_x(math.sin(w)), y + self._mm_y(math.cos(w))
        x, y = self._verschoben(t, x, y)
        schrift = {}
        if t.schrift is not None:
            text_schrift, formel_schrift = SCHRIFTEN[t.schrift]
            schrift = {"fontfamily": text_schrift, "math_fontfamily": formel_schrift}
        ax.text(x, y, t.text, ha="center", va=va, rotation=winkel, rotation_mode="anchor", color=t.farbe,
                zorder=z + 1, clip_on=False, **schrift, **self._textstil(t))

    def _bereich(self, ax, b: Bereich, z: float) -> None:
        senkrecht = b.richtung == "senkrecht"
        achse = self.x if senkrecht else self.y
        x_a, x_e, y_a, y_e = self._zeichenrand()
        rand = (x_a, x_e) if senkrecht else (y_a, y_e)
        werte = [b.von] + ([b.bis] if b.bis is not None else [])
        if b.bis is not None and b.deckkraft > 0:
            a, e = max(min(werte), rand[0]), min(max(werte), rand[1])
            if a < e:
                if senkrecht:
                    ax.fill_between([a, e], y_a, y_e, color=b.farbe, alpha=b.deckkraft,
                                    linewidth=0, zorder=z, clip_on=False)
                else:
                    ax.fill_between([x_a, x_e], a, e, color=b.farbe, alpha=b.deckkraft,
                                    linewidth=0, zorder=z, clip_on=False)
        if b.linien:
            for w in werte:
                if not achse.start <= w <= achse.ende:
                    continue
                xs, ys = ([w, w], [y_a, y_e]) if senkrecht else ([x_a, x_e], [w, w])
                ax.plot(xs, ys, color=b.farbe, linewidth=b.staerke_pt, linestyle=b.linienstil, zorder=z + 1,
                        clip_on=False)

    def _farbe(self, f: Funktion) -> str:
        return f.farbe or FARBEN[0]

    def _gitter(self, ax, z: float) -> None:
        g = self.gitter
        ebenen = []
        if g.sub_anzeigen and self.x.subschritt and self.y.subschritt:
            ebenen.append((self.x.subschritt, self.y.subschritt, g.sub_staerke_pt, g.sub_grau, z))
        if g.anzeigen:
            ebenen.append((self.x.schritt, self.y.schritt, g.staerke_pt, g.grau, z + 1))
        if not ebenen:
            return
        x_von, x_bis = self.skalenbereich(self.x) if self.x.gitter_nur_in_skala else (self.x.start, self.x.ende)
        y_von, y_bis = self.skalenbereich(self.y) if self.y.gitter_nur_in_skala else (self.y.start, self.y.ende)
        if x_von > x_bis or y_von > y_bis:
            return
        ueber = self._gitter_ueberstand()

        def linienenden(achse, von, bis, u):
            """Wie weit die Linien reichen – hinausragen dürfen sie nur am echten Rand des Zeichenbereichs."""
            return von - (u if von == achse.start else 0), bis + (u if bis == achse.ende else 0)

        x_a, x_e = linienenden(self.x, x_von, x_bis, ueber[0])
        y_a, y_e = linienenden(self.y, y_von, y_bis, ueber[1])
        for nummer, (sx, sy, staerke, grau, z) in enumerate(ebenen):
            xs, ys = raster(x_von, x_bis, sx), raster(y_von, y_bis, sy)
            if nummer == 0 and g.rand == "geschlossen":  # Randlinien auch zwischen zwei Rasterwerten
                xs = xs + [w for w in (x_von, x_bis) if all(abs(w - v) > 1e-9 for v in xs)]
                ys = ys + [w for w in (y_von, y_bis) if all(abs(w - v) > 1e-9 for v in ys)]
            # clip_on=False: sonst wird die äußerste Linie halb (am Bildschirm manchmal ganz) abgeschnitten
            stil = dict(colors=str(grau), linewidths=staerke, zorder=z, clip_on=False,
                        capstyle="projecting" if g.rand == "geschlossen" else "butt")
            ax.vlines(xs, y_a, y_e, **stil)
            ax.hlines(ys, x_a, x_e, **stil)

    def _gitter_ueberstand(self) -> tuple[float, float]:
        """Wie weit das Gitter über den Zeichenbereich hinausragt (Einheiten auf x- und y-Achse)."""
        g = self.gitter
        if g.rand != "ueberstehend" or not self.ist_sichtbar("gitter"):
            return 0.0, 0.0
        sub = g.sub_anzeigen and self.x.subschritt and self.y.subschritt
        # höchstens 3 mm, damit die Pfeilspitzen frei bleiben
        return (min(self.x.subschritt / 2 if sub else self.x.schritt / 4, self._mm_x(3)),
                min(self.y.subschritt / 2 if sub else self.y.schritt / 4, self._mm_y(3)))

    def _zeichenrand(self) -> tuple[float, float, float, float]:
        """x von/bis, y von/bis, bis wohin Graphen reichen: so weit wie die Gitterlinien."""
        ux, uy = self._gitter_ueberstand()
        return self.x.start - ux, self.x.ende + ux, self.y.start - uy, self.y.ende + uy

    def _achsen_lage(self) -> tuple[float, float]:
        """Wo die Achsen liegen: im Ursprung, sonst am Rand des Zeichenbereichs."""
        x0 = min(max(0.0, self.x.start), self.x.ende)  # x-Position der y-Achse
        y0 = min(max(0.0, self.y.start), self.y.ende)  # y-Position der x-Achse
        return x0, y0

    def _abstand_zahlen_mm(self) -> float:
        return 1.2 + self.achsen.strich_mm / 2  # zwischen Achse und Zahl

    def _achsen(self, ax, z: float) -> None:
        a = self.achsen
        x0, y0 = self._achsen_lage()
        x_spitze = self.x.ende + self._mm_x(a.ueberstand_mm)
        y_spitze = self.y.ende + self._mm_y(a.ueberstand_mm)
        linie = dict(color=a.farbe, linewidth=a.staerke_pt, solid_capstyle="butt", clip_on=False, zorder=z)

        # Bei gefüllter Spitze endet die Linie in der Spitze, damit dicke Linien nicht herausschauen
        kuerzung = a.pfeil.laenge_mm / 2 if a.pfeil.stil == "gefuellt" else 0
        ueber_x, ueber_y = self._gitter_ueberstand()  # Achsen beginnen dort, wo auch das Gitter beginnt
        ax.plot([self.x.start - ueber_x, x_spitze - self._mm_x(kuerzung)], [y0, y0], **linie)
        ax.plot([x0, x0], [self.y.start - ueber_y, y_spitze - self._mm_y(kuerzung)], **linie)
        self._pfeilspitze(ax, (x_spitze, y0), "x", z)
        self._pfeilspitze(ax, (x0, y_spitze), "y", z)

        # Skalenstriche
        s = a.strich_mm / 2
        for xt in self._skalenwerte(self.x, self.x.schritt):
            if xt != x0:
                ax.plot([xt, xt], [y0 - self._mm_y(s), y0 + self._mm_y(s)], **linie)
        for yt in self._skalenwerte(self.y, self.y.schritt):
            if yt != y0:
                ax.plot([x0 - self._mm_x(s), x0 + self._mm_x(s)], [yt, yt], **linie)

    def _zahlen_schritt(self, achse: Achse) -> float:
        """Abstand der Zahlen: der eingestellte, sonst jeder Schritt – oder jeder 2., 5. …, falls sie
        sich bei kleinem Maßstab überlappen würden."""
        if achse.beschriftung_schritt:
            return achse.beschriftung_schritt
        em = 25.4 / 72 * self.achsen.schriftgroesse_pt  # mm
        ziffer, minus, komma = (0.5, 0.68, 0.25) if self.schrift == "serif" else (0.64, 0.84, 0.32)

        def platzbedarf(wert: float) -> float:
            bruch = achse.pi_einheit and pi_text(wert) not in (None, "0")
            if achse is self.y:
                # unter dem Ursprung stehen auch die „0“ und die Zahlen der x-Achse: dort mehr Abstand
                return (2.2 if bruch else 1.45 if wert < 0 else 1.0) * em
            if bruch:
                return 1.4 * em
            text = zahl_text(wert)
            return sum(komma if c == "," else ziffer if c.isdigit() else minus for c in text) * em + 0.4

        for n in (1, 2, 5, 10, 20, 50):
            werte = self._skalenwerte(achse, n * achse.schritt)
            if n * achse.cm_pro_schritt * 10 >= max(map(platzbedarf, werte), default=0):
                break
        return n * achse.schritt

    def _zahlen(self, ax, z: float) -> None:
        a = self.achsen
        x0, y0 = self._achsen_lage()
        hintergrund = (dict(boxstyle="square,pad=0.08", facecolor="white", edgecolor="none")
                       if a.zahlen_hintergrund else None)
        zahl = dict(color=a.farbe, zorder=z, clip_on=False, bbox=hintergrund)
        abstand = self._abstand_zahlen_mm()
        for xt in self._skalenwerte(self.x, self._zahlen_schritt(self.x)):
            if xt != x0:
                ax.text(xt, y0 - self._mm_y(abstand), self.zahl_beschriftung(self.x, xt),
                        ha="center", va="top", **zahl)
        for yt in self._skalenwerte(self.y, self._zahlen_schritt(self.y)):
            if yt != y0:
                ax.text(x0 - self._mm_x(abstand), yt, self.zahl_beschriftung(self.y, yt),
                        ha="right", va="center", **zahl)
        if a.null_beschriften and x0 == 0 and y0 == 0:
            ax.text(-self._mm_x(1.2), -self._mm_y(1.2), "0", ha="right", va="top", **zahl)

    def _achsentitel(self, ax, z: float) -> None:
        a = self.achsen
        x0, y0 = self._achsen_lage()
        abstand = self._abstand_zahlen_mm()
        # Achsenbeschriftungen bei den Pfeilspitzen: x unter dem Pfeil, y links vom Pfeil,
        # jeweils so weit außen, dass die letzte Zahl der Achse frei bleibt.
        pt_mm = 25.4 / 72 * a.schriftgroesse_pt
        werte = self._skalenwerte(self.x, self._zahlen_schritt(self.x))
        letzte = werte[-1] if werte else None
        if letzte is None or abs(letzte - self.x.ende) > 1e-9:
            breite = 0.0  # am Ende der Achse steht keine Zahl
        elif self.x.pi_einheit and pi_text(letzte) not in (None, "0"):
            breite = 1.2 * pt_mm  # Bruch mit π ist schmal, aber höher
        else:
            breite = len(zahl_text(letzte)) * 0.3 * pt_mm
        x_frei = self.x.ende + self._mm_x(breite + 1.0)
        y_frei = self.y.ende + self._mm_y(0.35 * pt_mm + 1.0)
        achsentext = dict(color=a.farbe, zorder=z, clip_on=False, fontsize=a.titel_schriftgroesse_pt)
        ax.text(x_frei, y0 - self._mm_y(abstand), self.x.beschriftung, ha="left", va="top", **achsentext)
        ax.text(x0 - self._mm_x(abstand), y_frei, self.y.beschriftung, ha="right", va="bottom", **achsentext)

    def _pfeilspitze(self, ax, spitze: tuple[float, float], richtung: str, z: float) -> None:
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
                                 linewidth=a.staerke_pt * 0.5, joinstyle="miter", clip_on=False, zorder=z))
        else:
            xs, ys = zip(*ecken)
            ax.plot(xs, ys, color=a.farbe, linewidth=a.staerke_pt, solid_joinstyle="miter",
                    solid_capstyle="butt", clip_on=False, zorder=z)

    def _graph(self, ax, f: Funktion, z: float) -> None:
        farbe = self._farbe(f)
        von = self.x.start if f.von is None else max(f.von, self.x.start)
        bis = self.x.ende if f.bis is None else min(f.bis, self.x.ende)
        if von >= bis:
            return
        werte = self.werte(f)
        # Ragt das Gitter hinaus, geht der Graph bis dorthin mit – außer er endet vorher oder hat einen Randpunkt
        x_a, x_e, y_a, y_e = self._zeichenrand()
        g_von = von if f.von is None and f.rand_links else x_a if f.von is None else max(f.von, x_a)
        g_bis = bis if f.bis is None and f.rand_rechts else x_e if f.bis is None else min(f.bis, x_e)
        beschnitten = (x_a, y_a) == (self.x.start, self.y.start)  # sonst schneidet matplotlib den Überstand ab
        xs = np.linspace(g_von, g_bis, f.punkte)
        ys = werte(xs)

        # Polstellen: bei riesigen Sprüngen zwischen Nachbarpunkten die Linie unterbrechen
        sprung = np.abs(np.diff(ys)) > 2 * (self.y.ende - self.y.start)
        ys[1:][sprung] = np.nan

        xs, ys = abschneiden(xs, ys, y_a, y_e)
        ax.plot(xs, ys, color=farbe, linewidth=f.staerke_pt, linestyle=f.linienstil,
                solid_capstyle="round", zorder=z + 1, clip_on=beschnitten)

        if f.polstellen_linie:
            for xp in polstellen(f.term, g_von, g_bis, funktionen=self.termkontext(), name=f.id):
                ax.plot([xp, xp], [y_a, y_e], color=farbe, linewidth=0.8,
                        linestyle=(0, (4, 3)), zorder=z, clip_on=beschnitten)

        for art, xr in ((f.rand_links, von), (f.rand_rechts, bis)):
            if art is None:
                continue
            yr = float(werte(np.array([xr]))[0])
            if not self._im_bereich(xr, yr):
                continue
            ax.plot([xr], [yr], marker="o", markersize=2.8 * f.staerke_pt,
                    markeredgewidth=f.staerke_pt * 0.8, markeredgecolor=farbe,
                    markerfacecolor=farbe if art == "voll" else "white", zorder=z + 2, clip_on=False)

        if f.beschriftung:
            if f.beschriftung_x is not None:
                kandidaten = [f.beschriftung_x]
            else:  # bevorzugt bei 85 % der Breite – sonst die nächste Stelle, an der die Kurve im Bild ist
                anteile = [0.85, 0.9, 0.8, 0.75, 0.7, 0.65, 0.6, 0.55, 0.5, 0.45, 0.4, 0.35, 0.3, 0.25, 0.2, 0.15]
                kandidaten = [von + a * (bis - von) for a in anteile]
            ys_k = werte(np.array(kandidaten, dtype=float))
            rand_mm = 4.0  # Platz für den Text, damit er nicht am Rand abgeschnitten wird
            xb, yb = next(((x, float(y)) for x, y in zip(kandidaten, ys_k)
                           if math.isfinite(y) and self.y.start + self._mm_y(rand_mm) <= y
                           <= self.y.ende - self._mm_y(rand_mm)),
                          (kandidaten[0], float(ys_k[0])))
            if self._im_bereich(xb, yb):
                # Beschriftung neben die Kurve setzen – auf der oberen Seite, senkrecht zur Kurve
                # (auf dem Papier gemessen), damit sie auch bei steilen Kurven nicht auf der Linie liegt
                h = 1e-4 * max(abs(bis - von), 1e-6)
                links, rechts = (float(v) for v in werte(np.array([xb - h, xb + h])))
                steigung = (rechts - links) / (2 * h) if math.isfinite(rechts - links) else 0.0
                m = steigung * self._mm_pro_y() / self._mm_pro_x()
                nx, ny = -m / math.hypot(1, m), 1 / math.hypot(1, m)
                abstand_pt = 2.2 * 72 / 25.4
                ha = "right" if nx < -0.35 else "left" if nx > 0.35 else "center"
                va = "bottom" if ny > 0.35 else "center"
                vx, vy = (v * 72 / 25.4 for v in f.beschriftung_versatz)
                ax.annotate(f.beschriftung, (xb, yb), xytext=(nx * abstand_pt + vx, ny * abstand_pt + vy),
                            textcoords="offset points", color=farbe, ha=ha, va=va, zorder=z + 3,
                            **self._textstil(f))

    # ------------------------------------------------------------------ Zusätze

    def _linienrand(self) -> tuple[float, float, float, float]:
        """x von/bis, y von/bis, bis wohin Linien reichen: 1 mm über den Zeichenbereich bzw. so weit wie das Gitter."""
        ux, uy = self._gitter_ueberstand()
        rx, ry = max(self._mm_x(1), ux), max(self._mm_y(1), uy)
        return self.x.start - rx, self.x.ende + rx, self.y.start - ry, self.y.ende + ry

    def _linienzug(self, ax, xs, ys, z, **stil) -> None:
        """Linie zeichnen, die am Zeichenbereich (plus 1 mm) endet – auch in SVG-Betrachtern ohne clipPath."""
        xs, ys = abschneiden_rechteck(xs, ys, *self._linienrand())
        if len(xs):
            ax.plot(xs, ys, zorder=z, clip_on=False, **stil)

    def _kreis(self, ax, k: Kreis, z: float) -> None:
        cx, cy = self.kreis_mitte(k)
        r = self.kreis_radius_mm(k)
        t = np.linspace(0, 2 * math.pi, 361)
        xs = cx + self._mm_x(r) * np.cos(t)
        ys = cy + self._mm_y(r) * np.sin(t)
        if k.fuellen:
            ax.fill(xs, ys, color=k.farbe, alpha=0.08, linewidth=0, zorder=z)
        self._linienzug(ax, xs, ys, z + 1, color=k.farbe, linewidth=k.staerke_pt, linestyle=k.linienstil)
        if k.name and k.name_anzeigen:  # Name außen oben rechts am Kreis (bei 45°)
            px, py = self.kreis_punkt(k, 45)
            if self._im_bereich(px, py):
                self._text_neben(ax, px, py, _name_formel(k.name), "oben rechts", k.farbe, z + 2, 1.0, element=k)

    def _strecke(self, ax, s: Strecke, z: float) -> None:
        p1, p2 = self.strecken_punkte(s)
        self._pfeillinie(ax, s, p1, p2, z, s.pfeil in ("anfang", "beide"), s.pfeil in ("ende", "beide"))
        if s.name and s.name_anzeigen:
            self._text_an_linie(ax, s, p1, p2, _name_formel(s.name), z + 2)

    def _vektor(self, ax, v: Vektor, z: float) -> None:
        p1, p2 = self.vektor_punkte(v)
        self._pfeillinie(ax, v, p1, p2, z, False, True)
        if v.name and v.name_anzeigen:
            self._text_an_linie(ax, v, p1, p2, vektor_formel(v.name), z + 2)

    def _pfeillinie(self, ax, e, p1, p2, z: float, spitze1: bool, spitze2: bool) -> None:
        """Gerade Linie von p1 nach p2 mit Pfeilspitzen. Die Linie endet innerhalb der Spitze, damit
        diese genau im Endpunkt spitz zuläuft; Spitzen außerhalb des Bildes entfallen."""
        ax_mm, ay_mm = self._mm_pro_x(), self._mm_pro_y()
        dx, dy = (p2[0] - p1[0]) * ax_mm, (p2[1] - p1[1]) * ay_mm  # auf dem Papier
        gesamt = math.hypot(dx, dy)
        x_von, x_bis, y_von, y_bis = self._linienrand()
        enden = [p1, p2]
        if gesamt > 1e-9 and math.isfinite(gesamt):
            ex, ey = dx / gesamt, dy / gesamt
            laenge = min(e.pfeil_mm, gesamt / (2.2 if spitze1 and spitze2 else 1.1))
            offen = e.pfeil_stil == "offen"
            staerke_mm = e.staerke_pt * 25.4 / 72
            # Breite wie bei den Achsen (2,2 mm auf 3 mm), bei dicken Linien breiter als die Linie
            halb = max(0.367 * laenge, 1.25 * staerke_mm * laenge / e.pfeil_mm)
            # offene Spitze: um die Dicke der beiden Striche zurück, damit sie genau im Endpunkt endet
            zurueck = min(staerke_mm / 2 * math.hypot(laenge, halb) / halb, 0.8 * laenge) if offen else 0.0
            for i, an, richtung in ((0, spitze1, -1), (1, spitze2, 1)):
                px, py = enden[i]
                if not an or not (x_von <= px <= x_bis and y_von <= py <= y_bis):
                    continue
                ux, uy = richtung * ex, richtung * ey
                ecken = [(px, py)] + [(px + (-laenge * ux - q * halb * uy) / ax_mm,
                                       py + (-laenge * uy + q * halb * ux) / ay_mm) for q in (1, -1)]
                if offen:
                    enden[i] = (px - zurueck * ux / ax_mm, py - zurueck * uy / ay_mm)
                    vx, vy = enden[i][0] - px, enden[i][1] - py  # ganze Spitze verschieben, Winkel bleibt
                    ax.plot([ecken[1][0] + vx, enden[i][0], ecken[2][0] + vx],
                            [ecken[1][1] + vy, enden[i][1], ecken[2][1] + vy],
                            color=e.farbe, linewidth=e.staerke_pt, solid_joinstyle="miter",
                            solid_capstyle="butt", clip_on=False, zorder=z + 1)
                    continue
                ax.add_patch(Polygon(ecken, closed=True, facecolor=e.farbe, edgecolor="none", linewidth=0,
                                     clip_on=False, zorder=z + 1))
                enden[i] = (px - 0.8 * laenge * ux / ax_mm, py - 0.8 * laenge * uy / ay_mm)
        (x1, y1), (x2, y2) = enden
        ohne_spitze = not (spitze1 or spitze2)
        self._linienzug(ax, [x1, x2], [y1, y2], z, color=e.farbe, linewidth=e.staerke_pt,
                        linestyle=e.linienstil, solid_capstyle="round" if ohne_spitze else "butt")

    def _text_an_linie(self, ax, e, p1, p2, text: str, z: float) -> None:
        """Name neben die Mitte, senkrecht zur Linie (auf dem Papier)."""
        (x1, y1), (x2, y2) = p1, p2
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        if not self._im_bereich(mx, my):
            return
        dx, dy = (x2 - x1) * self._mm_pro_x(), (y2 - y1) * self._mm_pro_y()
        laenge = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / laenge, dx / laenge
        if ny < 0 or (ny == 0 and nx > 0):
            nx, ny = -nx, -ny  # Seite oberhalb bzw. links der Linie
        tx, ty = self._verschoben(e, mx + self._mm_x(2.2 * nx), my + self._mm_y(2.2 * ny))
        ax.text(tx, ty, text,
                ha="right" if nx < -0.35 else "left" if nx > 0.35 else "center",
                va="bottom" if ny > 0.35 else "top" if ny < -0.35 else "center",
                color=e.farbe, zorder=z, clip_on=False, **self._textstil(e))

    def _flaeche(self, ax, fl: Flaeche, z: float) -> None:
        if fl.oben is None:
            return
        if fl.summe:
            self._streifen(ax, fl, z)
            return
        von, bis = sorted((fl.von, fl.bis))
        xs = np.linspace(von, bis, 1201)
        y1 = self.werte(fl.oben)(xs)
        y2 = self.werte(fl.unten)(xs) if fl.unten is not None else np.zeros_like(xs)
        # selbst auf den Zeichenbereich begrenzen (SVG-Betrachter ohne clipPath)
        x_a, x_e, y_a, y_e = self._zeichenrand()
        im_x = (xs >= x_a) & (xs <= x_e)
        if not im_x.any():
            return
        xs, y1, y2 = xs[im_x], np.clip(y1[im_x], y_a, y_e), np.clip(y2[im_x], y_a, y_e)
        farbe = fl.farbe or self._farbe(fl.oben)
        ax.fill_between(xs, y1, y2, where=np.isfinite(y1) & np.isfinite(y2), color=farbe,
                        alpha=fl.deckkraft, linewidth=0, zorder=z, clip_on=False)
        if fl.schraffur:
            ax.fill_between(xs, y1, y2, where=np.isfinite(y1) & np.isfinite(y2), facecolor="none",
                            edgecolor=farbe, hatch="\\\\\\" if fl.schraffur_umgekehrt else "///", linewidth=0, zorder=z + 1, clip_on=False)
        self._flaechen_text(ax, fl, xs, y1, y2)

    def _flaechen_text(self, ax, fl: Flaeche, xs, y1, y2) -> None:
        text = self.flaechen_beschriftung(fl)
        if text:
            gewicht = np.nan_to_num(np.abs(y1 - y2))
            if gewicht.sum() > 0:  # in den Schwerpunkt der Fläche
                sx = float(np.sum(xs * gewicht) / gewicht.sum())
                sy = float(np.sum((y1 + y2) / 2 * gewicht) / gewicht.sum())
                # Fläche liegt ganz hinten, ihre Beschriftung aber vor allem anderen
                sx, sy = self._verschoben(fl, sx, sy)
                ax.text(sx, sy, text, ha="center", va="center", color="black", zorder=10_000, clip_on=False,
                        **self._textstil(fl))

    def _streifen(self, ax, fl: Flaeche, z: float) -> None:
        """Rechtecke der Unter- bzw. Obersumme. Bei „beide“ liegt das kürzere Rechteck vor dem längeren;
        gefärbt wird jede Stelle nur einmal, damit sich die Farben nicht mischen."""
        hoehen = self.streifen_hoehen(fl)
        if hoehen is None:
            return
        grenzen, tief, hoch = hoehen
        x_a, x_e, y_a, y_e = self._zeichenrand()
        null = np.zeros_like(tief)
        if fl.summe == "beide":
            # über der x-Achse ist das Rechteck der Untersumme kürzer, darunter das der Obersumme
            teile = [(null, np.maximum(tief, 0), fl.farbe_unter), (np.maximum(tief, 0), np.maximum(hoch, 0), fl.farbe_ober),
                     (np.minimum(hoch, 0), null, fl.farbe_ober), (np.minimum(tief, 0), np.minimum(hoch, 0), fl.farbe_unter)]
        elif fl.summe == "unter":
            teile = [(null, tief, fl.farbe_unter)]
        else:
            teile = [(null, hoch, fl.farbe_ober)]
        linien = [(y, farbe) for y, farbe, art in ((hoch, fl.farbe_ober, "ober"), (tief, fl.farbe_unter, "unter"))
                  if fl.summe in (art, "beide")]
        links, rechts = np.clip(grenzen[:-1], x_a, x_e), np.clip(grenzen[1:], x_a, x_e)
        sichtbar = rechts > links
        for y1, y2, farbe in teile:
            muster = ("\\\\\\" if fl.schraffur_umgekehrt else "///") if fl.schraffur else None
            self._rechtecke(ax, links, rechts, y1, y2, farbe, fl.deckkraft, muster, z)
        breite_mm = (grenzen[1] - grenzen[0]) * self._mm_pro_x()
        for a, b, i in zip(grenzen[:-1], grenzen[1:], range(len(tief))):
            # längeres Rechteck zuerst, damit der Rand des kürzeren ganz zu sehen ist
            for y, farbe in sorted(linien, key=lambda paar: -abs(paar[0][i])):
                xs, ys = abschneiden_rechteck([a, a, b, b, a], [0, y[i], y[i], 0, 0], x_a, x_e, y_a, y_e)
                if len(xs):
                    ax.plot(xs, ys, color=farbe, linewidth=0.8 if breite_mm > 1.5 else 0.3, zorder=z + 2,
                            solid_joinstyle="miter", clip_on=False)
        aussen = np.where(np.abs(hoch) >= np.abs(tief), hoch, tief) if fl.summe == "beide" else linien[0][0]
        self._flaechen_text(ax, fl, (links + rechts)[sichtbar] / 2, np.zeros(int(sichtbar.sum())),
                            np.clip(aussen[sichtbar], y_a, y_e))

    def _rechtecke(self, ax, links, rechts, y1, y2, farbe: str, deckkraft: float, muster: str | None, z: float) -> None:
        """Gefüllte Rechtecke ohne Rand, am Zeichenbereich abgeschnitten."""
        x_a, x_e, y_a, y_e = self._zeichenrand()
        links, rechts = np.clip(links, x_a, x_e), np.clip(rechts, x_a, x_e)
        y1, y2 = np.clip(y1, y_a, y_e), np.clip(y2, y_a, y_e)
        ecken = [[(a, u), (b, u), (b, o), (a, o)] for a, b, u, o in zip(links, rechts, y1, y2) if b > a and u != o]
        if not ecken:
            return
        ax.add_collection(PolyCollection(ecken, linewidth=0, clip_on=False, facecolor=farbe, edgecolor="none",
                                         alpha=deckkraft, zorder=z), autolim=False)
        if muster:
            ax.add_collection(PolyCollection(ecken, linewidth=0, clip_on=False, facecolor="none", edgecolor=farbe,
                                             hatch=muster, zorder=z + 1), autolim=False)

    def _binomial(self, ax, b: Binomial, z: float) -> None:
        x_a, x_e, y_a, y_e = self._zeichenrand()
        p = b.wahrscheinlichkeiten()
        k = np.arange(b.n + 1)
        grenzen = b.grenzen()
        markiert = (k >= grenzen[0]) & (k <= grenzen[1]) if grenzen else np.zeros(b.n + 1, dtype=bool)
        # nur Balken, die im Bild liegen und höher als eine Haarlinie sind
        zeigen = (k + b.breite / 2 > x_a) & (k - b.breite / 2 < x_e) & (p * self._mm_pro_y() > 0.02)
        rand_pt = 0.8 if b.breite * self._mm_pro_x() > 1.5 else 0.3
        muster = "\\\\\\" if b.schraffur_umgekehrt else "///"
        for auswahl, farbe, schraffur in ((zeigen & ~markiert, b.farbe, None),
                                       (zeigen & markiert, b.farbe_markiert, muster if b.schraffur else None)):
            links, rechts, hoehe = k[auswahl] - b.breite / 2, k[auswahl] + b.breite / 2, p[auswahl]
            self._rechtecke(ax, links, rechts, np.zeros_like(hoehe), hoehe, farbe, b.deckkraft, schraffur, z)
            for l, r, h in zip(links, rechts, hoehe):
                xs, ys = abschneiden_rechteck([l, l, r, r], [0, h, h, 0], x_a, x_e, y_a, y_e)
                if len(xs):  # hervorgehobene Balken liegen vorn, damit ihr Rand ganz zu sehen ist
                    ax.plot(xs, ys, color=farbe, linewidth=rand_pt, zorder=z + (3 if farbe == b.farbe_markiert else 2),
                            solid_joinstyle="miter", clip_on=False)
        if b.normalkurve and b.sigma > 0:
            xs = np.linspace(x_a, x_e, 801)
            ys = np.exp(-((xs - b.mu) / b.sigma) ** 2 / 2) / (b.sigma * math.sqrt(2 * math.pi))
            xs, ys = abschneiden(xs, ys, y_a, y_e)
            ax.plot(xs, ys, color=b.farbe_normalkurve, linewidth=1.5, zorder=z + 5, clip_on=False)
        text = b.beschriftung()
        if text and zeigen.any():
            # ohne Wahrscheinlichkeit (oder wenn ihr Bereich nicht im Bild ist) über die ganze Verteilung
            mit_wert = b.wert_anzeigen and (zeigen & markiert).any()
            stellen = k[zeigen & markiert] if mit_wert else k[zeigen]

            def hoehe_bei(von, bis) -> float:
                """Höchster sichtbarer Balken zwischen von und bis."""
                nah = zeigen & (k + 0.5 > von) & (k - 0.5 < bis)
                return float(p[nah].max()) if nah.any() else 0.0

            # die Glockenkurve läuft über die Ecken der Balken hinaus: mehr Luft
            self._verteilungs_text(ax, b, text, stellen[0] - 0.5, stellen[-1] + 0.5, int(np.argmax(p)), hoehe_bei,
                                   3.0 if b.normalkurve else 1.5)

    def _normal(self, ax, v: Normal, z: float) -> None:
        x_a, x_e, y_a, y_e = self._zeichenrand()
        grenzen = v.grenzen()
        von, bis = (max(grenzen[0], x_a), min(grenzen[1], x_e)) if grenzen else (0, 0)
        if von < bis:
            xs = np.linspace(von, bis, 801)
            unten, oben = np.clip(np.zeros_like(xs), y_a, y_e), np.clip(v.dichte(xs), y_a, y_e)
            ax.fill_between(xs, unten, oben, color=v.farbe_markiert, alpha=v.deckkraft, linewidth=0, zorder=z,
                            clip_on=False)
            if v.schraffur:
                ax.fill_between(xs, unten, oben, facecolor="none", edgecolor=v.farbe_markiert, linewidth=0,
                                hatch="\\\\\\" if v.schraffur_umgekehrt else "///", zorder=z + 1, clip_on=False)
            for x in grenzen:
                if x_a <= x <= x_e:
                    u, o = np.clip([0, float(v.dichte(x))], y_a, y_e)
                    ax.plot([x, x], [u, o], color=v.farbe_markiert, linewidth=1.0, zorder=z + 2,
                            solid_capstyle="butt", clip_on=False)
        # um μ herum dichter, damit auch eine schmale Glocke im breiten Bild rund bleibt
        xs = np.concatenate([np.linspace(x_a, x_e, 401), v.mu + v.sigma * np.linspace(-6, 6, 601)])
        xs = np.unique(xs[(xs >= x_a) & (xs <= x_e)])
        xs, ys = abschneiden(xs, v.dichte(xs), y_a, y_e)
        ax.plot(xs, ys, color=v.farbe, linewidth=v.staerke_pt, zorder=z + 3, clip_on=False)

        text = v.beschriftung()
        if text:
            links, rechts = v.mu - 2.5 * v.sigma, v.mu + 2.5 * v.sigma
            if v.wert_anzeigen and von < bis:  # offene Seiten nur so weit, wie man die Fläche sieht
                links = von if grenzen[0] > -math.inf else min(links, bis - v.sigma)
                rechts = bis if grenzen[1] < math.inf else max(rechts, von + v.sigma)
            if rechts > x_a and links < x_e:
                self._verteilungs_text(ax, v, text, links, rechts, v.mu,
                                       lambda a, b: float(v.dichte(min(max(v.mu, a), b))), 1.5)

    def _verteilungs_text(self, ax, b: Verteilung, zeilen: list[str], von: float, bis: float, gipfel: float,
                          hoehe_bei, luft_mm: float) -> None:
        """Beschriftung über den Bereich von … bis schreiben; liegt er neben dem Gipfel, dann auf der freien
        Seite. Passt sie dort nicht (y-Achse mit Zahlen im Weg, oben zu wenig Platz), rückt sie nur so weit
        zur Seite wie nötig."""
        x_a, x_e, _, y_e = self._zeichenrand()
        links, rechts = max(von, x_a), min(bis, x_e)
        schrift_pt = b.beschriftung_groesse_pt or self.achsen.schriftgroesse_pt
        messen, schrift = MathTextParser("path"), FontProperties(size=schrift_pt)
        breite = self._mm_x(max(messen.parse(zeile, 72, schrift).width for zeile in zeilen) * 25.4 / 72)
        text_hoehe = self._mm_y(1.55 * len(zeilen) * schrift_pt * 25.4 / 72)
        achse = self._achsen_lage()[0]

        def unterkante(x: float) -> float:
            """So tief darf der Text stehen, wenn er bei x beginnt."""
            return min(hoehe_bei(x - self._mm_x(1), x + breite + self._mm_x(1)), y_e) + self._mm_y(luft_mm)

        if bis <= gipfel:  # x: linker Rand des Textes
            x = rechts - self._mm_x(0.5) - breite
        elif von >= gipfel:
            x = links + self._mm_x(0.5)
        else:
            x = (links + rechts - breite) / 2
        wunsch = x
        stellen = [wunsch, achse + self._mm_x(1), *np.arange(x_a, x_e - breite, self._mm_x(0.5))]
        frei = [s for s in stellen if x_a <= s and s + breite <= x_e
                and (s >= achse + self._mm_x(0.9) or s + breite <= achse - self._mm_x(9))]
        # am liebsten ganz im Bild; geht das nirgends, darf der Text oben etwas hinausragen
        frei = [s for s in frei if unterkante(s) + text_hoehe <= y_e] or frei
        if frei:
            x = min(frei, key=lambda s: abs(s - wunsch) + (self._mm_x(1) if s < wunsch else 0))  # im Zweifel rechts
        y = unterkante(x)
        if x > wunsch or (x == wunsch and von >= gipfel):
            ha = "left"
        elif x < wunsch or bis <= gipfel:
            x, ha = x + breite, "right"
        else:
            x, ha = x + breite / 2, "center"
        x, y = self._verschoben(b, x, y)
        ax.text(x, y, "\n".join(zeilen), ha=ha, va="bottom", color="black", zorder=10_000,
                clip_on=False, **self._textstil(b))

    def streifen_hoehen(self, fl: Flaeche):
        """(Streifengrenzen, kleinste Werte, größte Werte) von f je Streifen – auch wenn der Hoch- oder
        Tiefpunkt mitten im Streifen liegt. None, wenn f dort nicht überall definiert oder beschränkt ist."""
        von, bis = sorted((fl.von, fl.bis))
        n = max(1, int(fl.streifen_anzahl))
        if fl.oben is None or not von < bis:
            return None
        werte = self.werte(fl.oben)
        grenzen = np.linspace(von, bis, n + 1)
        a, b = grenzen[:-1, None], grenzen[1:, None]
        anteil = np.linspace(0, 1, 201)[None, :]

        def tabelle(links, rechts):
            xs = links + (rechts - links) * anteil
            xs[:, -1] = rechts[:, 0]
            ys = np.array(werte(xs.ravel()), dtype=float).reshape(xs.shape)
            ys[~np.isfinite(ys)] = np.nan
            # einzelne Lücke, z. B. sin(x)/x bei 0: Mittel der Nachbarn (eine Polstelle fällt unten auf)
            innen = np.isnan(ys[:, 1:-1])
            mittel = (ys[:, :-2] + ys[:, 2:]) / 2
            ys[:, 1:-1] = np.where(innen, mittel, ys[:, 1:-1])
            return xs, ys

        def grenzwert(x, richtung):
            """Einseitiger Grenzwert an einer Lücke am Streifenrand (nan, wenn es keinen gibt, z. B. ln bei 0)."""
            weite = (bis - von) / n * np.array([1e-4, 1e-6, 1e-8])
            y = np.array(werte(x + richtung * weite), dtype=float)
            return y[2] if abs(y[2] - y[1]) <= 0.5 * abs(y[1] - y[0]) + 1e-9 * (1 + abs(y[2])) else math.nan

        xs, ys = tabelle(a, b)
        for rand, richtung in ((0, 1), (-1, -1)):
            for i in np.nonzero(np.isnan(ys[:, rand]))[0]:
                ys[i, rand] = grenzwert(xs[i, rand], richtung)
        if np.isnan(ys).any():
            return None
        # Polstelle genau auf einer Stützstelle: durch Rundung oft eine riesige Zahl statt „unendlich“
        i, k = np.unravel_index(np.argmax(np.abs(ys)), ys.shape)
        if math.isnan(grenzwert(xs[i, k], -1 if k == ys.shape[1] - 1 else 1)):
            return None
        spanne = 10 * (ys.max() - ys.min()) + 1e-9
        zeilen = np.arange(n)
        ergebnis = []
        for vorzeichen in (-1, 1):  # erst kleinste, dann größte Werte
            x, y = xs, vorzeichen * ys
            bester = y.max(axis=1)
            grob = bester.copy()
            for _ in range(3):  # um die beste Stelle herum genauer nachsehen
                i = np.argmax(np.where(np.isnan(y), -np.inf, y), axis=1)
                x, y = tabelle(x[zeilen, np.maximum(i - 1, 0)][:, None], x[zeilen, np.minimum(i + 1, 200)][:, None])
                y = vorzeichen * y
                bester = np.fmax(bester, np.where(np.isnan(y), -np.inf, y).max(axis=1))
            if np.any(bester - grob > spanne):  # wächst beim Hineinzoomen immer weiter: Polstelle
                return None
            ergebnis.append(vorzeichen * bester)
        return grenzen, ergebnis[0], ergebnis[1]

    def summenwerte(self, fl: Flaeche) -> tuple[float, float] | None:
        """(Untersumme, Obersumme) oder None, wenn es sie nicht gibt."""
        hoehen = self.streifen_hoehen(fl)
        if hoehen is None:
            return None
        grenzen, tief, hoch = hoehen
        breite = (grenzen[-1] - grenzen[0]) / len(tief)
        return float(tief.sum() * breite), float(hoch.sum() * breite)

    def summen_formeln(self, fl: Flaeche) -> list[str]:
        """Je nach Auswahl ["U_4 = 3{,}75", "O_4 = 5{,}75"] (ohne $)."""
        werte = self.summenwerte(fl)
        if werte is None:
            return []
        return [f"{name}_{{{fl.streifen_anzahl}}} {_wert_formel(wert)}"
                for name, wert, art in (("U", werte[0], "unter"), ("O", werte[1], "ober"))
                if fl.summe in (art, "beide")]

    def flaechen_beschriftung(self, fl: Flaeche) -> str:
        if fl.beschriftung == "summe":
            return "\n".join(f"${s}$" for s in self.summen_formeln(fl)) if fl.summe else ""
        if not fl.beschriftung:
            return ""
        if fl.beschriftung == "inhalt" and fl.mit_betrag:
            return f"$A {_wert_formel(self.flaecheninhalt(fl))}$"
        if fl.beschriftung in ("inhalt", "integral_wert"):  # ohne Betrag gibt es kein „A =“
            return self.integral_mit_wert(fl)
        if fl.beschriftung == "integral":
            return self.integral_text(fl)
        return fl.beschriftung

    def integralwert(self, fl: Flaeche) -> float:
        """Wert des Integrals von `von` bis `bis` über oben − unten (mit Vorzeichen)."""
        xs = np.linspace(fl.von, fl.bis, 4001)
        y = self.werte(fl.oben)(xs) - (self.werte(fl.unten)(xs) if fl.unten is not None else 0.0)
        return float(np.sum((y[1:] + y[:-1]) / 2 * np.diff(xs)))

    def integral_mit_wert(self, fl: Flaeche) -> str:
        """∫ … dx = Wert (Flächeninhalt bei Betrag, sonst der Wert des Integrals)."""
        wert = self.flaecheninhalt(fl) if fl.mit_betrag else self.integralwert(fl)
        return self.integral_text(fl)[:-1] + f" {_wert_formel(wert)}$"

    def integral_text(self, fl: Flaeche) -> str:
        """Das Integral zur Fläche als Formel, z. B. $\\int_{-2}^{1} (f(x) - g(x))\\,dx$."""
        a, b = (self.zahl_beschriftung(self.x, w).strip("$") for w in (fl.von, fl.bis))
        a, b = (t.replace(",", "{,}") for t in (a, b))
        # Reihenfolge wie ausgewählt; der Betrag steht nur, wo er nötig ist: beim Flächeninhalt, wenn
        # die erste Funktion nicht überall über der zweiten (bzw. über der x-Achse) liegt
        oben, unten = fl.oben.id, (fl.unten.id if fl.unten is not None else None)
        betrag = fl.mit_betrag and self._lage_der_kurven(fl) != 1
        if unten is None:
            innen = f"|{oben}(x)|" if betrag else f"{oben}(x)"
        else:
            innen = f"|{oben}(x) - {unten}(x)|" if betrag else f"({oben}(x) - {unten}(x))"
        return rf"$\int_{{{a}}}^{{{b}}} {innen}\,dx$"

    def _lage_der_kurven(self, fl: Flaeche) -> int:
        """+1: oben ≥ unten (bzw. ≥ 0) auf dem ganzen Intervall, −1: umgekehrt, 0: wechselt."""
        xs = np.linspace(min(fl.von, fl.bis), max(fl.von, fl.bis), 401)
        d = self.werte(fl.oben)(xs) - (self.werte(fl.unten)(xs) if fl.unten is not None else 0.0)
        d = d[np.isfinite(d)]
        toleranz = 1e-9 * (np.max(np.abs(d)) if d.size else 1.0)
        if not d.size or np.all(d >= -toleranz):
            return 1
        if np.all(d <= toleranz):
            return -1
        return 0

    def dreieck_im_bild(self, d: Steigungsdreieck) -> bool:
        """Liegen beide Ecken des Steigungsdreiecks im sichtbaren Bereich?"""
        try:
            y1, y2 = (float(v) for v in self.werte(d.funktion)(np.array([d.x1, d.x2])))
        except Exception:
            return False
        return self._im_bereich(d.x1, y1) and self._im_bereich(d.x2, y2)

    def punkt_lage(self, p: Punkt) -> tuple[float, float]:
        if p.kreis is not None:
            return self.kreis_punkt(p.kreis, p.winkel)
        if p.y is not None:
            return p.x, p.y
        if p.auf is None:
            raise ValueError("Punkt braucht y, eine Funktion oder einen Kreis")
        return p.x, float(self.werte(p.auf)(np.array([p.x]))[0])

    def _punkt(self, ax, p: Punkt, z: float) -> None:
        x, y = self.punkt_lage(p)
        if not self._im_bereich(x, y):
            return
        groesse = p.groesse_mm * 72 / 25.4  # mm → pt
        if p.stil == "kreuz":
            ax.plot([x], [y], marker="x", markersize=groesse * 1.6, markeredgewidth=1.2,
                    color=p.farbe, zorder=z, clip_on=False)
        else:
            ax.plot([x], [y], marker="o", markersize=groesse, markeredgewidth=1.0,
                    markeredgecolor=p.farbe, markerfacecolor=p.farbe if p.stil == "voll" else "white",
                    zorder=z, clip_on=False)
        if p.name or p.koordinaten:
            formel = p.name or ""
            if p.koordinaten:
                def zahl(v):
                    return zahl_text(v).replace("\u2212", "-").replace(",", "{,}")
                formel += rf"\,({zahl(x)}\,|\,{zahl(y)})"
            text = f"${formel}$"
            self._text_neben(ax, x, y, text, p.position, p.farbe, z + 1, abstand_mm=1.2 + p.groesse_mm / 2,
                             element=p)

    def _im_bereich(self, x: float, y: float, rand_mm: float = 1.0) -> bool:
        """Liegt der Punkt im Zeichenbereich? Zusätze außerhalb werden nicht gezeichnet –
        sonst würde das Bild riesig (alles außerhalb des Gitters zählt zur Bildgröße)."""
        return (math.isfinite(x) and math.isfinite(y)
                and self.x.start - self._mm_x(rand_mm) <= x <= self.x.ende + self._mm_x(rand_mm)
                and self.y.start - self._mm_y(rand_mm) <= y <= self.y.ende + self._mm_y(rand_mm))

    def _text_neben(self, ax, x, y, text, position, farbe, z, abstand_mm=1.5, element=None, **extra) -> None:
        dx, dy = _RICHTUNG[position]
        ha = {-1: "right", 0: "center", 1: "left"}[dx]
        va = {-1: "top", 0: "center", 1: "bottom"}[dy]
        x, y = x + self._mm_x(dx * abstand_mm), y + self._mm_y(dy * abstand_mm)
        if element is not None:
            x, y = self._verschoben(element, x, y)
            extra = {**self._textstil(element), **extra}
        ax.text(x, y, text, ha=ha, va=va, color=farbe, zorder=z, clip_on=False, **extra)

    def _verschoben(self, e, x: float, y: float) -> tuple[float, float]:
        """Beschriftung um den eingestellten Versatz (mm auf dem Papier) verschieben."""
        dx, dy = getattr(e, "beschriftung_versatz", (0.0, 0.0)) or (0.0, 0.0)
        return x + self._mm_x(dx), y + self._mm_y(dy)

    @staticmethod
    def _textstil(e) -> dict:
        """Schriftgröße und Hintergrund der Beschriftung eines Elements."""
        stil = {}
        if getattr(e, "beschriftung_groesse_pt", None):
            stil["fontsize"] = e.beschriftung_groesse_pt
        if getattr(e, "beschriftung_hintergrund", False):
            stil["bbox"] = dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="none", alpha=0.85)
        return stil

    def _dreieck(self, ax, d: Steigungsdreieck, z: float) -> None:
        werte = self.werte(d.funktion)
        x1, x2 = d.x1, d.x2
        y1, y2 = (float(v) for v in werte(np.array([x1, x2])))
        if not all(math.isfinite(v) for v in (y1, y2)):
            return
        farbe = d.farbe or self._farbe(d.funktion)
        ecke = (x2, y1) if d.form == "unten" else (x1, y2)
        # ragt das Dreieck aus dem Bild, wird es am Rand abgeschnitten (statt ganz zu verschwinden)
        self._linienzug(ax, [x1, ecke[0], x2], [y1, ecke[1], y2], z, color=farbe, linewidth=d.staerke_pt,
                        linestyle=(0, (3, 2)))

        # rechter Winkel: höchstens 45 % der kürzeren Kathete, damit er im Dreieck bleibt
        katheten_mm = (abs(x2 - x1) * self._mm_pro_x(), abs(y2 - y1) * self._mm_pro_y())
        radius = min(4.0, 0.45 * min(katheten_mm))
        if d.rechter_winkel and radius >= 0.8 and self._im_bereich(*ecke):
            self._winkel(ax, Winkel(ecke, (x1, y1) if d.form == "unten" else (x2, y2),
                                    (x2, y2) if d.form == "unten" else (x1, y1),
                                    beschriftung=None, radius_mm=radius, farbe=farbe,
                                    staerke_pt=0.7, fuellen=False), z + 1)

        # Beschriftungen außen an den Katheten – an der Mitte des sichtbaren Teils
        dx_wert, dy_wert = x2 - x1, y2 - y1
        waag_y = ecke[1]
        senk_x = ecke[0]
        innen_oben = (y2 > y1) if d.form == "unten" else (y1 > y2)  # liegt das Dreieck über der waagrechten Kathete?
        innen_rechts = (x1 > x2) if d.form == "unten" else (x2 > x1)
        if d.beschriftung_dx:
            mitte = self._sichtbare_mitte(x1, x2, self.x)
            if mitte is not None and self.y.start <= waag_y <= self.y.ende:
                text = self.delta_text(self.x, dx_wert) if d.beschriftung_dx == "auto" else d.beschriftung_dx
                self._text_neben(ax, mitte, waag_y, text, "unten" if innen_oben else "oben", farbe, z + 5, 1.2,
                                 element=d)
        if d.beschriftung_dy:
            mitte = self._sichtbare_mitte(y1, y2, self.y)
            if mitte is not None and self.x.start <= senk_x <= self.x.ende:
                text = self.delta_text(self.y, dy_wert, self.x) if d.beschriftung_dy == "auto" else d.beschriftung_dy
                self._text_neben(ax, senk_x, mitte, text, "links" if innen_rechts else "rechts", farbe, z + 5,
                                 1.2, element=d)

    @staticmethod
    def _sichtbare_mitte(a: float, b: float, achse: Achse) -> float | None:
        von, bis = max(min(a, b), achse.start), min(max(a, b), achse.ende)
        return (von + bis) / 2 if von <= bis else None

    def delta_text(self, achse: Achse, wert: float, andere: Achse | None = None) -> str:
        """Δx bzw. Δy am Steigungsdreieck: wie die Zahlen an der Achse, aber lesbar gerundet.

        Ist die andere Achse in π eingeteilt und der Wert ein Vielfaches von π (Δy = π/3 bei y = x),
        wird er ebenfalls mit π geschrieben statt als 1,0471975512.
        """
        text = self.zahl_beschriftung(achse, wert)
        if achse.pi_einheit or abs(wert - round(wert, 3)) < 1e-9:
            return text
        if andere is not None and andere.pi_einheit and pi_text(wert) not in (None, "0"):
            return pi_text(wert)
        return "≈ " + zahl_text(round(wert, 2))

    def _winkel(self, ax, w: Winkel, z: float) -> None:
        # Auf dem Papier (in mm) rechnen, damit der Winkel so aussieht, wie er gezeichnet ist
        scheitel, punkt1, punkt2 = self.winkel_geometrie(w)
        sx, sy = scheitel
        if not self._im_bereich(sx, sy):
            return
        def papier(p):
            return np.array([(p[0] - sx) * self._mm_pro_x(), (p[1] - sy) * self._mm_pro_y()])
        a1 = math.atan2(*papier(punkt1)[::-1])
        a2 = math.atan2(*papier(punkt2)[::-1])
        spanne = (a2 - a1) % (2 * math.pi)
        if spanne > math.pi:  # immer den Winkel unter 180° nehmen
            a1, spanne = a2, 2 * math.pi - spanne
        t = np.linspace(a1, a1 + spanne, 80)
        r = w.radius_mm
        bx = sx + self._mm_x(1) * r * np.cos(t)
        by = sy + self._mm_y(1) * r * np.sin(t)
        if w.fuellen:
            ax.fill(np.r_[sx, bx], np.r_[sy, by], color=w.farbe, alpha=0.12, linewidth=0, zorder=z)
        ax.plot(bx, by, color=w.farbe, linewidth=w.staerke_pt, zorder=z + 1, clip_on=False)
        if w.schenkel and w.art == "frei":
            ax.plot([punkt1[0], sx, punkt2[0]], [punkt1[1], sy, punkt2[1]], color=w.farbe,
                    linewidth=w.staerke_pt, solid_joinstyle="round", zorder=z + 1)

        mitte = a1 + spanne / 2
        grad = math.degrees(spanne)
        if abs(grad - 90) < 0.5:  # rechter Winkel: Punkt im Winkelfeld (deutsche Schreibweise)
            ax.plot([sx + self._mm_x(0.45 * r * math.cos(mitte))], [sy + self._mm_y(0.45 * r * math.sin(mitte))],
                    marker="o", markersize=max(1.5, r * 0.35), color=w.farbe, zorder=z + 2, clip_on=False)
        text = w.beschriftung or ""
        if w.gradzahl:
            text = (text + " = " if text else "") + zahl_text(round(grad, 1)) + "°"
        if text:
            ra = r + 1.5 if w.gradzahl else 0.62 * r
            tx, ty = self._verschoben(w, sx + self._mm_x(ra * math.cos(mitte)), sy + self._mm_y(ra * math.sin(mitte)))
            ax.text(tx, ty, text,
                    ha="center" if not w.gradzahl else ("left" if math.cos(mitte) >= 0 else "right"),
                    va="center", color=w.farbe, zorder=z + 3, clip_on=False, **self._textstil(w))

    # ------------------------------------------------------------------ Speichern

    def masse_cm(self) -> tuple[float, float]:
        """Breite und Höhe des fertigen Bildes in cm (mit Zahlen, Pfeilen und Beschriftungen)."""
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        with matplotlib.rc_context(self._rc()):
            fig = self._zeichne()
            FigureCanvasAgg(fig)
            rahmen = fig.get_tightbbox(fig.canvas.get_renderer()).padded(0.1)
        return rahmen.width * 2.54, rahmen.height * 2.54

    def einpassen(self, breite_cm: float, hoehe_cm: float) -> tuple[float, float]:
        """cm pro Schritt so wählen, dass das Bild in breite × höhe passt – auf beiden Achsen gleich,
        damit das Gitter quadratisch bleibt. Würden die Kästchen dabei winzig, werden die Schritte
        größer (z. B. 5 statt 1); der gezeigte Bereich bleibt. Gibt die tatsächliche Größe zurück."""
        self._cm_einpassen(breite_cm, hoehe_cm)
        if self.x.cm_pro_schritt < KLEINSTER_SCHRITT_CM:
            faktor = self._schritt_faktor(KLEINSTER_SCHRITT_CM / self.x.cm_pro_schritt)
            for achse in (self.x, self.y):
                achse.schritt = round(achse.schritt * faktor, 12)
                achse.cm_pro_schritt *= faktor
                if achse.subschritt:
                    achse.subschritt = round(achse.subschritt * faktor, 12)
                achse.beschriftung_schritt = None
            self._cm_einpassen(breite_cm, hoehe_cm)  # andere Zahlen, etwas anderer Rand
        return self.masse_cm()

    def _schritt_faktor(self, mindestens: float) -> float:
        """Kleinster gemeinsamer Faktor, mit dem die Schritte beider Achsen rund bleiben (1 · 2 · 2,5 · 5)."""
        def rund(wert: float) -> bool:
            mantisse = wert / 10 ** math.floor(math.log10(wert) + 1e-12)
            return any(math.isclose(mantisse, m, rel_tol=1e-6) for m in (1, 2, 2.5, 5))

        faktoren = [m * 10 ** e for e in range(5) for m in (1, 2, 2.5, 5)]
        moeglich = [f for f in faktoren if f >= mindestens - 1e-9]
        for f in moeglich:
            if all(float(f).is_integer() if a.pi_einheit else rund(a.schritt * f) for a in (self.x, self.y)):
                return f
        return moeglich[0] if moeglich else faktoren[-1]

    def _cm_einpassen(self, breite_cm: float, hoehe_cm: float) -> None:
        nx = (self.x.ende - self.x.start) / self.x.schritt
        ny = (self.y.ende - self.y.start) / self.y.schritt
        for _ in range(3):  # Rand für Zahlen/Pfeile hängt kaum vom Maßstab ab – zweimal nachmessen reicht
            b, h = self.masse_cm()
            rand_b, rand_h = b - nx * self.x.cm_pro_schritt, h - ny * self.y.cm_pro_schritt
            cm = min((breite_cm - rand_b) / nx, (hoehe_cm - rand_h) / ny)
            cm = max(0.01, math.floor(cm * 100) / 100 if cm > 0.1 else cm)
            if math.isclose(cm, self.x.cm_pro_schritt) and math.isclose(cm, self.y.cm_pro_schritt):
                break
            self.x.cm_pro_schritt = self.y.cm_pro_schritt = cm

    def bild_bytes(self, format: str = "svg", dpi: float = 300) -> bytes:
        """Das fertige Bild als Bytes (svg, pdf oder png) – für Vorschau und Zwischenablage."""
        return self.bild_mit_lage(format, dpi)[0]

    def bild_mit_lage(self, format: str = "png", dpi: float = 100) -> tuple[bytes, tuple[float, float, float, float]]:
        """Bild und Lage des Zeichenbereichs darin (links, oben, Breite, Höhe als Anteile des Bildes).

        Die Vorschau braucht die Lage, um Mausposition und Koordinaten ineinander umzurechnen.
        """
        if format not in ("svg", "pdf", "png"):
            raise ValueError(f"Unbekanntes Bildformat {format!r} (möglich: svg, pdf, png)")
        from matplotlib.backends.backend_agg import FigureCanvasAgg

        puffer = io.BytesIO()
        with matplotlib.rc_context(self._rc()):
            fig = self._zeichne()
            FigureCanvasAgg(fig)
            renderer = fig.canvas.get_renderer()
            rahmen = fig.get_tightbbox(renderer).padded(0.1)  # in Zoll, wie bbox_inches="tight"
            achsen = fig.axes[0].get_window_extent(renderer).transformed(fig.dpi_scale_trans.inverted())
            fig.savefig(puffer, format=format, dpi=dpi, bbox_inches=rahmen)
        lage = ((achsen.x0 - rahmen.x0) / rahmen.width, (rahmen.y1 - achsen.y1) / rahmen.height,
                achsen.width / rahmen.width, achsen.height / rahmen.height)
        return puffer.getvalue(), lage

    def als_toml(self, pfad: str | Path) -> Path:
        """Speichert die Definition des Diagramms als TOML-Datei (zum späteren Weiterbearbeiten)."""
        from .datei import speichern_toml
        return speichern_toml(self, pfad)

    @staticmethod
    def laden(pfad: str | Path) -> "Diagramm":
        """Lädt ein Diagramm aus einer TOML-Datei."""
        from .datei import laden
        return laden(pfad)

    def speichern(self, pfad: str | Path, dpi: int = 300) -> Path:
        """Speichert als SVG, PDF oder PNG (je nach Dateiendung, ohne Endung: SVG), maßstabsgetreu."""
        pfad = Path(pfad)
        if not pfad.suffix:
            pfad = pfad.with_suffix(".svg")
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_bytes(self.bild_bytes(pfad.suffix.lstrip(".").lower(), dpi))
        return pfad
