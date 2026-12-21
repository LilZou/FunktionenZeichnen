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

from ..diagramm import FESTE_EBENEN, Diagramm, Funktion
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
        raster = QGridLayout()
        for spalte, kopf in enumerate(["", "von", "bis", "Schritt", "Unterteilung"]):
            raster.addWidget(QLabel(kopf), 0, spalte)
        for zeile, (name, achse) in enumerate((("x", d.x), ("y", d.y)), start=1):
            raster.addWidget(QLabel(f"<i>{name}</i>"), zeile, 0)
            for spalte, attr in enumerate(("start", "ende"), start=1):
                feld = Zahl(getattr(achse, attr))
                feld.valueChanged.connect(lambda w, a=achse, n=attr: self._setze(a, n, w))
                raster.addWidget(feld, zeile, spalte)
            schritt = SchrittZahl(achse.schritt)
            schritt.valueChanged.connect(lambda w, a=achse: self._setze(a, "schritt", w))
            raster.addWidget(schritt, zeile, 3)
            unter = SchrittZahl(achse.subschritt or 0, null_erlaubt=True)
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
    return SpaeterFormular(type(element).__name__)
