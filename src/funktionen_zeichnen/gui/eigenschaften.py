"""Einstellungsfelder: Koordinatensystem und die Eigenschaften der gewählten Ebene."""

from __future__ import annotations

import re

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..diagramm import FESTE_EBENEN, Diagramm, Funktion, Punkt, Steigungsdreieck, Winkel
from ..term import term_einlesen
from .eingaben import FEHLER_STIL, Aufklapper, FarbKnopf, SchrittZahl, Zahl, ZahlFeld, hinweis


class Formular(QWidget):
    """Grundlage: Felder, die direkt in ein Objekt (dataclass) schreiben und `geaendert` melden."""

    geaendert = Signal()

    def __init__(self, titel: str):
        super().__init__()
        self.aussen = QVBoxLayout(self)
        self.aussen.setContentsMargins(0, 0, 0, 0)
        ueberschrift = QLabel(f"<b>{titel}</b>")
        self.aussen.addWidget(ueberschrift)
        self.form = QFormLayout()
        self.aussen.addLayout(self.form)

    def _setze(self, objekt, attr, wert) -> None:
        setattr(objekt, attr, wert)
        self.geaendert.emit()

    def zahl(self, objekt, attr, label, form=None, **einstellungen) -> Zahl:
        feld = Zahl(getattr(objekt, attr), **einstellungen)
        feld.valueChanged.connect(lambda w: self._setze(objekt, attr, w))
        (form or self.form).addRow(label, feld)
        return feld

    def optional_zahl(self, objekt, attr, label, leer_text, form=None) -> ZahlFeld:
        feld = ZahlFeld(getattr(objekt, attr), leer_text)
        feld.wert_geaendert.connect(lambda w: self._setze(objekt, attr, w))
        (form or self.form).addRow(label, feld)
        return feld

    def schalter(self, objekt, attr, label, form=None) -> QCheckBox:
        feld = QCheckBox(label)
        feld.setChecked(bool(getattr(objekt, attr)))
        feld.toggled.connect(lambda w: self._setze(objekt, attr, w))
        (form or self.form).addRow("", feld)
        return feld

    def text(self, objekt, attr, label, platzhalter="", form=None, leer_ist_none=True) -> QLineEdit:
        feld = QLineEdit(getattr(objekt, attr) or "")
        feld.setPlaceholderText(platzhalter)
        feld.textEdited.connect(
            lambda t: self._setze(objekt, attr, (t or None) if leer_ist_none else t))
        (form or self.form).addRow(label, feld)
        return feld

    def auswahl(self, objekt, attr, label, optionen: dict, form=None) -> QComboBox:
        """optionen: angezeigter Text → gespeicherter Wert."""
        feld = QComboBox()
        werte = list(optionen.values())
        feld.addItems(list(optionen))
        aktuell = getattr(objekt, attr)
        if aktuell in werte:
            feld.setCurrentIndex(werte.index(aktuell))
        feld.currentIndexChanged.connect(lambda i: self._setze(objekt, attr, werte[i]))
        (form or self.form).addRow(label, feld)
        return feld

    def farbe(self, objekt, attr, label, form=None) -> FarbKnopf:
        feld = FarbKnopf(getattr(objekt, attr) or "black")
        feld.farbe_geaendert.connect(lambda f: self._setze(objekt, attr, f))
        (form or self.form).addRow(label, feld)
        return feld

    def ende(self) -> None:
        self.aussen.addStretch()


# ---------------------------------------------------------------------------- Koordinatensystem

class KoordinatenFormular(Formular):
    """Immer sichtbar: Bereich und Schrittweite der Achsen."""

    def __init__(self, d: Diagramm):
        super().__init__("Koordinatensystem")
        self.d = d
        self.felder: list[tuple] = []  # (Feld, Achse, Attribut) – für aktualisieren()
        raster = QGridLayout()
        for spalte, kopf in enumerate(["", "von", "bis", "Schritt", "Unterteilung"]):
            raster.addWidget(QLabel(kopf), 0, spalte)
        for zeile, (name, achse) in enumerate((("x", d.x), ("y", d.y)), start=1):
            raster.addWidget(QLabel(f"<i>{name}</i>"), zeile, 0)
            for spalte, attr in enumerate(("start", "ende"), start=1):
                feld = Zahl(getattr(achse, attr))
                feld.valueChanged.connect(lambda w, a=achse, n=attr: self._setze(a, n, w))
                raster.addWidget(feld, zeile, spalte)
                self.felder.append((feld, achse, attr))
            schritt = SchrittZahl(achse.schritt)
            self.felder.append((schritt, achse, "schritt"))
            schritt.valueChanged.connect(lambda w, a=achse: self._setze(a, "schritt", w))
            raster.addWidget(schritt, zeile, 3)
            unter = SchrittZahl(achse.subschritt or 0, null_erlaubt=True)
            self.felder.append((unter, achse, "subschritt"))
            unter.setSpecialValueText("keine")
            unter.valueChanged.connect(lambda w, a=achse: self._setze(a, "subschritt", w or None))
            raster.addWidget(unter, zeile, 4)
        self.form.addRow(raster)

        schrift = QComboBox()
        schrift.addItems(["mit Serifen", "ohne Serifen"])
        schrift.setCurrentIndex(0 if d.schrift == "serif" else 1)
        schrift.currentIndexChanged.connect(lambda i: self._setze(d, "schrift", ["serif", "sans"][i]))
        self.form.addRow("Schrift", schrift)

        erweitert = Aufklapper()
        self.zahl(d.x, "cm_pro_schritt", "cm pro Schritt (x)", form=erweitert.form,
                  minimum=0.1, maximum=10, schritt=0.1, einheit="cm")
        self.zahl(d.y, "cm_pro_schritt", "cm pro Schritt (y)", form=erweitert.form,
                  minimum=0.1, maximum=10, schritt=0.1, einheit="cm")
        erweitert.form.addRow(hinweis("Gleiche Werte bei x und y ergeben ein quadratisches Gitter – "
                                      "auch wenn die Schritte verschieden sind (z. B. 1 und 10)."))
        self.aussen.addWidget(erweitert)

    def aktualisieren(self) -> None:
        """Felder nach Zoomen/Verschieben mit der Maus auf den neuen Stand bringen."""
        for feld, achse, attr in self.felder:
            feld.blockSignals(True)
            feld.setValue(getattr(achse, attr) or 0)
            feld.blockSignals(False)


# ---------------------------------------------------------------------------- feste Ebenen

class GitterFormular(Formular):
    def __init__(self, d: Diagramm):
        super().__init__("Gitter")
        g = d.gitter
        self.schalter(g, "anzeigen", "Gitter anzeigen")
        self.zahl(g, "staerke_pt", "Linienstärke", minimum=0.05, maximum=5, schritt=0.1, einheit="pt")
        self._helligkeit(g, "grau", "Helligkeit")
        self.schalter(g, "sub_anzeigen", "Unterteilung anzeigen")
        self.zahl(g, "sub_staerke_pt", "Linienstärke (Unterteilung)", minimum=0.05, maximum=5,
                  schritt=0.1, einheit="pt")
        self._helligkeit(g, "sub_grau", "Helligkeit (Unterteilung)")
        self.form.addRow(hinweis("Die Unterteilung wird oben beim Koordinatensystem festgelegt."))
        self.ende()

    def _helligkeit(self, g, attr, label) -> None:
        feld = Zahl(getattr(g, attr) * 100, minimum=0, maximum=100, schritt=5, dezimalen=0, einheit="%")
        feld.setToolTip("0 % = schwarz, 100 % = weiß")
        feld.valueChanged.connect(lambda w: self._setze(g, attr, w / 100))
        self.form.addRow(label, feld)


class AchsenFormular(Formular):
    def __init__(self, d: Diagramm):
        super().__init__("Achsen")
        a = d.achsen
        self.zahl(a, "staerke_pt", "Linienstärke", minimum=0.1, maximum=5, schritt=0.1, einheit="pt")
        self.auswahl(a.pfeil, "stil", "Pfeilspitze",
                     {"gefüllt": "gefuellt", "offen": "offen", "keine": "keine"})
        self.zahl(a.pfeil, "laenge_mm", "Pfeillänge", minimum=0.5, maximum=15, schritt=0.5, einheit="mm")
        self.zahl(a.pfeil, "breite_mm", "Pfeilbreite", minimum=0.5, maximum=15, schritt=0.5, einheit="mm")
        erweitert = Aufklapper()
        self.zahl(a, "ueberstand_mm", "Überstand über das Gitter", form=erweitert.form,
                  minimum=0, maximum=30, schritt=1, einheit="mm")
        self.zahl(a, "strich_mm", "Länge der Skalenstriche", form=erweitert.form,
                  minimum=0, maximum=10, schritt=0.5, einheit="mm")
        self.farbe(a, "farbe", "Farbe", form=erweitert.form)
        self.aussen.addWidget(erweitert)
        self.ende()


class ZahlenFormular(Formular):
    def __init__(self, d: Diagramm):
        super().__init__("Zahlen an den Achsen")
        a = d.achsen
        self.zahl(a, "schriftgroesse_pt", "Schriftgröße", minimum=5, maximum=30, schritt=1, einheit="pt")
        self.schalter(a, "zahlen_hintergrund", "weiß hinterlegen")
        self.schalter(a, "null_beschriften", "„0“ am Ursprung")
        for name, achse in (("x", d.x), ("y", d.y)):
            feld = SchrittZahl(achse.beschriftung_schritt or 0, null_erlaubt=True)
            feld.setSpecialValueText("bei jedem Schritt")
            feld.valueChanged.connect(lambda w, a_=achse: self._setze(a_, "beschriftung_schritt", w or None))
            self.form.addRow(f"Zahlen alle ({name})", feld)
        self.form.addRow(hinweis("Ob die Zahlen vor oder hinter den Graphen liegen, bestimmt "
                                 "die Reihenfolge in der Ebenenliste (▲ ▼)."))
        self.ende()


class AchsentitelFormular(Formular):
    def __init__(self, d: Diagramm):
        super().__init__("Achsenbeschriftung")
        self.text(d.x, "beschriftung", "x-Achse", "$x$", leer_ist_none=False)
        self.text(d.y, "beschriftung", "y-Achse", "$y$", leer_ist_none=False)
        self.zahl(d.achsen, "titel_schriftgroesse_pt", "Schriftgröße", minimum=5, maximum=40,
                  schritt=1, einheit="pt")
        self.form.addRow(hinweis("Formeln zwischen $…$, z. B. „$t$ in s“ oder "
                                 "„$v$ in $\\frac{m}{s}$“."))
        self.ende()


# ---------------------------------------------------------------------------- Elemente

class FunktionFormular(Formular):
    def __init__(self, d: Diagramm, f: Funktion):
        super().__init__("Funktion")
        self.d, self.f = d, f

        self.name = QLineEdit(f.id)
        self.name.setMaxLength(12)
        self.name.textEdited.connect(self._name_aendern)
        self.form.addRow("Name", self.name)

        term_zeile = QHBoxLayout()
        self.term_label = QLabel(f"{f.id}(x) =")
        self.term = QLineEdit(f.term if isinstance(f.term, str) else "")
        self.term.setPlaceholderText("z. B. 0,5x^2 - 2")
        self.term.textEdited.connect(self._term_aendern)
        term_zeile.addWidget(self.term_label)
        term_zeile.addWidget(self.term)
        self.form.addRow("Term", term_zeile)
        self.term_fehler = hinweis("")
        self.term_fehler.setStyleSheet("color: #c0392b;")
        self.term_fehler.hide()
        self.form.addRow(self.term_fehler)

        self.farbe(f, "farbe", "Farbe")
        self.zahl(f, "staerke_pt", "Linienstärke", minimum=0.1, maximum=8, schritt=0.2, einheit="pt")
        self.auswahl(f, "linienstil", "Linienart",
                     {"durchgezogen": "-", "gestrichelt": "--", "gepunktet": ":", "Strich-Punkt": "-."})

        bereich = QHBoxLayout()
        for attr in ("von", "bis"):
            feld = ZahlFeld(getattr(f, attr), "ganzer Bereich")
            feld.wert_geaendert.connect(lambda w, a=attr: self._setze(f, a, w))
            bereich.addWidget(QLabel(attr))
            bereich.addWidget(feld)
        self.form.addRow("Zeichnen", bereich)

        beschriftung = QHBoxLayout()
        self.beschriftung = QLineEdit(f.beschriftung or "")
        self.beschriftung.setPlaceholderText("keine, z. B. $K_f$")
        self.beschriftung.textEdited.connect(lambda t: self._setze(f, "beschriftung", t or None))
        self.kf_knopf = QPushButton(f"K_{f.id}")
        self.kf_knopf.setToolTip("Beschriftung K mit dem Namen der Funktion als Index")
        self.kf_knopf.clicked.connect(self._kf)
        beschriftung.addWidget(self.beschriftung)
        beschriftung.addWidget(self.kf_knopf)
        self.form.addRow("Beschriftung", beschriftung)
        self.optional_zahl(f, "beschriftung_x", "Beschriftung bei x =", "automatisch")

        erweitert = Aufklapper()
        rand = {"kein": None, "voll ●": "voll", "offen ○": "offen"}
        self.auswahl(f, "rand_links", "Randpunkt links", rand, form=erweitert.form)
        self.auswahl(f, "rand_rechts", "Randpunkt rechts", rand, form=erweitert.form)
        self.schalter(f, "polstellen_linie", "Polstellen gestrichelt einzeichnen", form=erweitert.form)
        self.aussen.addWidget(erweitert)
        self.form.addRow(hinweis("Terme: 0,5x^2 · 2sin(x) · e^(-x) · ln(x) · sqrt(x) · log(x; 2). "
                                 "Dezimalkomma, Argumente mit Semikolon trennen."))
        self.ende()

    def _term_aendern(self, text: str) -> None:
        try:
            term_einlesen(text)
        except ValueError as fehler:
            self.term.setStyleSheet(FEHLER_STIL)
            self.term_fehler.setText(str(fehler))
            self.term_fehler.show()
            return  # Diagramm behält den letzten gültigen Term
        self.term.setStyleSheet("")
        self.term_fehler.hide()
        self._setze(self.f, "term", text)

    def _name_aendern(self, text: str) -> None:
        andere = {e.id for e in self.d.ebenen if not isinstance(e, str) and e is not self.f}
        gueltig = (re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", text) and text not in andere
                   and text not in FESTE_EBENEN)
        self.name.setStyleSheet("" if gueltig else FEHLER_STIL)
        self.name.setToolTip("" if gueltig else "Buchstabe am Anfang, eindeutig, keine Leerzeichen")
        if gueltig:
            self.term_label.setText(f"{text}(x) =")
            self.kf_knopf.setText(f"K_{text}")
            self._setze(self.f, "id", text)

    def _kf(self) -> None:
        text = f"$K_{{{self.f.id}}}$" if len(self.f.id) > 1 else f"$K_{self.f.id}$"
        self.beschriftung.setText(text)
        self._setze(self.f, "beschriftung", text)


POSITIONEN = {"oben rechts": "oben rechts", "oben": "oben", "oben links": "oben links", "links": "links",
              "unten links": "unten links", "unten": "unten", "unten rechts": "unten rechts",
              "rechts": "rechts"}


def funktions_text(f: Funktion) -> str:
    return f"{f.id}(x) = {f.term}"


class FehlerZeile(QLabel):
    def __init__(self):
        super().__init__()
        self.setWordWrap(True)
        self.setStyleSheet("color: #c0392b;")
        self.hide()

    def zeigen(self, text: str | None) -> None:
        self.setText(text or "")
        self.setVisible(bool(text))


class PunktFormular(Formular):
    def __init__(self, d: Diagramm, p: Punkt):
        super().__init__("Punkt")
        self.d, self.p = d, p
        self.text(p, "name", "Name", "z. B. P oder S_1")

        self.lage = QComboBox()
        self.lage.addItem("frei (x und y angeben)", None)
        for f in d.funktionen:
            self.lage.addItem(f"auf {funktions_text(f)}", f)
        if p.auf is not None:
            self.lage.setCurrentIndex(1 + next(i for i, f in enumerate(d.funktionen) if f is p.auf))
        self.lage.currentIndexChanged.connect(self._lage_aendern)
        self.form.addRow("Lage", self.lage)

        self.x = ZahlFeld(p.x, "")
        self.x.wert_geaendert.connect(lambda w: w is not None and self._setze(p, "x", w))
        self.form.addRow("x", self.x)
        self.y = ZahlFeld(p.y, "liegt auf der Funktion")
        self.y.wert_geaendert.connect(lambda w: w is not None and self._setze(p, "y", w))
        self.y.setEnabled(p.auf is None)
        self.form.addRow("y", self.y)

        self.schalter(p, "koordinaten", "Koordinaten anzeigen, z. B. S (2|3)")
        self.auswahl(p, "position", "Beschriftung", POSITIONEN)
        self.auswahl(p, "stil", "Darstellung", {"voll ●": "voll", "offen ○": "offen", "Kreuz ×": "kreuz"})
        erweitert = Aufklapper()
        self.farbe(p, "farbe", "Farbe", form=erweitert.form)
        self.zahl(p, "groesse_mm", "Größe", form=erweitert.form, minimum=0.5, maximum=6, schritt=0.2,
                  einheit="mm")
        self.aussen.addWidget(erweitert)
        self.form.addRow(hinweis("Indizes mit Unterstrich: S_1, P_{12}."))
        self.ende()

    def _lage_aendern(self) -> None:
        f = self.lage.currentData()
        if f is None and self.p.auf is not None:  # von „auf f“ zu „frei“: y-Wert übernehmen
            from ..term import auswerter
            import numpy as np
            y = float(auswerter(self.p.auf.term)(np.array([self.p.x]))[0])
            self.p.y = round(y, 6) if y == y else 0.0
            self.y.setText(self.y_text())
        elif f is not None:
            self.p.y = None
            self.y.setText("")
        self.p.auf = f
        self.y.setEnabled(f is None)
        self.geaendert.emit()

    def y_text(self) -> str:
        from .eingaben import zahl_anzeigen
        return zahl_anzeigen(self.p.y, 6)


class DreieckFormular(Formular):
    def __init__(self, d: Diagramm, dr: Steigungsdreieck):
        super().__init__("Steigungsdreieck")
        self.d, self.dr = d, dr
        funktion = QComboBox()
        for f in d.funktionen:
            funktion.addItem(funktions_text(f), f)
        funktion.setCurrentIndex(next(i for i, f in enumerate(d.funktionen) if f is dr.funktion))
        funktion.currentIndexChanged.connect(lambda i: self._setze(dr, "funktion", funktion.itemData(i)))
        self.form.addRow("an", funktion)
        for attr, label in (("x1", "von x ="), ("x2", "bis x =")):
            feld = ZahlFeld(getattr(dr, attr))
            feld.wert_geaendert.connect(lambda w, a=attr: w is not None and self._setze(dr, a, w))
            self.form.addRow(label, feld)
        self.auswahl(dr, "form", "Form", {"erst waagrecht, dann senkrecht": "unten",
                                          "erst senkrecht, dann waagrecht": "oben"})
        for attr, label in (("beschriftung_dx", "Beschriftung waagrecht"),
                            ("beschriftung_dy", "Beschriftung senkrecht")):
            self._beschriftung(attr, label)

        erweitert = Aufklapper()
        self.schalter(dr, "rechter_winkel", "rechten Winkel markieren", form=erweitert.form)
        self.zahl(dr, "staerke_pt", "Linienstärke", form=erweitert.form, minimum=0.2, maximum=5,
                  schritt=0.1, einheit="pt")
        eigene = QCheckBox("eigene Farbe")
        eigene.setChecked(dr.farbe is not None)
        knopf = FarbKnopf(dr.farbe or dr.funktion.farbe or "black")
        knopf.setEnabled(dr.farbe is not None)
        eigene.toggled.connect(lambda an: (knopf.setEnabled(an),
                                           self._setze(dr, "farbe", knopf.farbe if an else None)))
        knopf.farbe_geaendert.connect(lambda f: self._setze(dr, "farbe", f))
        zeile = QHBoxLayout()
        zeile.addWidget(eigene)
        zeile.addWidget(knopf)
        zeile.addStretch()
        erweitert.form.addRow("Farbe", zeile)
        self.aussen.addWidget(erweitert)
        self.ende()

    def _beschriftung(self, attr: str, label: str) -> None:
        wert = getattr(self.dr, attr)
        art = QComboBox()
        art.addItems(["Zahlenwert", "keine", "eigener Text"])
        text = QLineEdit("" if wert in ("auto", None, "") else wert)
        text.setPlaceholderText("z. B. $\\Delta x$")
        art.setCurrentIndex(0 if wert == "auto" else 1 if not wert else 2)
        text.setVisible(art.currentIndex() == 2)

        def uebernehmen():
            i = art.currentIndex()
            text.setVisible(i == 2)
            self._setze(self.dr, attr, "auto" if i == 0 else "" if i == 1 else (text.text() or ""))

        art.currentIndexChanged.connect(uebernehmen)
        text.textEdited.connect(uebernehmen)
        zeile = QHBoxLayout()
        zeile.addWidget(art)
        zeile.addWidget(text, 1)
        self.form.addRow(label, zeile)


class WinkelFormular(Formular):
    ARTEN = {"steigung": "Schnittwinkel mit der x-Achse", "schnitt": "Schnittwinkel zweier Geraden",
             "frei": "freier Winkel (Scheitel und zwei Punkte)"}

    def __init__(self, d: Diagramm, w: Winkel):
        super().__init__("Winkel – " + self.ARTEN[w.art])
        self.d, self.w = d, w
        self.fehler = FehlerZeile()
        if w.art in ("steigung", "schnitt"):
            for nummer in range(1 if w.art == "steigung" else 2):
                feld = QComboBox()
                for f in d.funktionen:
                    feld.addItem(funktions_text(f), f)
                feld.setCurrentIndex(next(i for i, f in enumerate(d.funktionen) if f is w.geraden[nummer]))
                feld.currentIndexChanged.connect(lambda i, n=nummer, c=feld: self._gerade(n, c))
                self.form.addRow("Gerade" if w.art == "steigung" else f"{nummer + 1}. Gerade", feld)
        else:
            for attr, label in (("scheitel", "Scheitel"), ("punkt1", "Punkt auf Schenkel 1"),
                                ("punkt2", "Punkt auf Schenkel 2")):
                zeile = QHBoxLayout()
                for k in (0, 1):
                    feld = ZahlFeld(getattr(w, attr)[k])
                    feld.wert_geaendert.connect(lambda v, a=attr, k_=k: self._koordinate(a, k_, v))
                    zeile.addWidget(QLabel("xy"[k]))
                    zeile.addWidget(feld)
                self.form.addRow(label, zeile)
        self.form.addRow(self.fehler)

        zeile = QHBoxLayout()
        self.beschriftung = QLineEdit(w.beschriftung or "")
        self.beschriftung.setPlaceholderText("keine")
        self.beschriftung.textEdited.connect(lambda t: self._setze(w, "beschriftung", t))
        zeile.addWidget(self.beschriftung, 1)
        for name, zeichen in (("alpha", "α"), ("beta", "β"), ("gamma", "γ"), ("delta", "δ")):
            knopf = QPushButton(zeichen)
            knopf.setFixedWidth(28)
            knopf.clicked.connect(lambda _=False, n=name: self._griechisch(n))
            zeile.addWidget(knopf)
        self.form.addRow("Beschriftung", zeile)
        self.schalter(w, "gradzahl", "Gradzahl anzeigen (auf dem Papier gemessen)")
        erweitert = Aufklapper()
        self.zahl(w, "radius_mm", "Radius", form=erweitert.form, minimum=2, maximum=40, schritt=1, einheit="mm")
        self.schalter(w, "fuellen", "Winkelfeld einfärben", form=erweitert.form)
        self.farbe(w, "farbe", "Farbe", form=erweitert.form)
        self.zahl(w, "staerke_pt", "Linienstärke", form=erweitert.form, minimum=0.2, maximum=4,
                  schritt=0.1, einheit="pt")
        self.aussen.addWidget(erweitert)
        self.ende()

    def _griechisch(self, name: str) -> None:
        text = f"$\\{name}$"
        self.beschriftung.setText(text)
        self._setze(self.w, "beschriftung", text)

    def _pruefen_und_setzen(self, attr, neu) -> None:
        alt = getattr(self.w, attr)
        setattr(self.w, attr, neu)
        try:
            self.d.winkel_geometrie(self.w)
        except (ValueError, IndexError) as fehler:
            setattr(self.w, attr, alt)  # ungültig: alten Zustand behalten
            self.fehler.zeigen(str(fehler))
            return
        self.fehler.zeigen(None)
        self.geaendert.emit()

    def _gerade(self, nummer: int, feld: QComboBox) -> None:
        geraden = list(self.w.geraden)
        geraden[nummer] = feld.currentData()
        self._pruefen_und_setzen("geraden", tuple(geraden))

    def _koordinate(self, attr: str, k: int, wert) -> None:
        if wert is None:
            return
        punkt = list(getattr(self.w, attr))
        punkt[k] = wert
        self._pruefen_und_setzen(attr, tuple(punkt))


class SpaeterFormular(Formular):
    def __init__(self, titel: str):
        super().__init__(titel)
        self.form.addRow(hinweis("Dieses Element lässt sich im nächsten Ausbauschritt hier bearbeiten. "
                                 "Es wird angezeigt und beim Speichern erhalten."))
        self.ende()


def formular_fuer(d: Diagramm, element) -> Formular:
    if element == "gitter":
        return GitterFormular(d)
    if element == "achsen":
        return AchsenFormular(d)
    if element == "zahlen":
        return ZahlenFormular(d)
    if element == "achsentitel":
        return AchsentitelFormular(d)
    if isinstance(element, Funktion):
        return FunktionFormular(d, element)
    if isinstance(element, Punkt):
        return PunktFormular(d, element)
    if isinstance(element, Steigungsdreieck):
        return DreieckFormular(d, element)
    if isinstance(element, Winkel):
        return WinkelFormular(d, element)
    return SpaeterFormular(type(element).__name__)
