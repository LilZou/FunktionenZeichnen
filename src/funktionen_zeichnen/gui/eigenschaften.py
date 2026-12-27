"""Einstellungsfelder: Koordinatensystem und die Eigenschaften der gewählten Ebene."""

from __future__ import annotations

import math
import re

import matplotlib
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPalette, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..diagramm import (FESTE_EBENEN, Bereich, Binomial, Diagramm, Flaeche, Text, Funktion, Kreis, Normal, Punkt, Steigungsdreieck, Strecke, Vektor, Winkel,
                        zahl_text)
from .. import autofokus
from ..term import RESERVIERTE_NAMEN, bezug_muster, stammfunktions_namen, term_einlesen
from .eingaben import (
    FEHLER_STIL,
    Aufklapper,
    fehler_textstil,
    FarbKnopf,
    SchrittZahl,
    UmbruchLayout,
    Zahl,
    ZahlFeld,
    hinweis,
    pi_kurz,
    zahl_aus_text,
    zahl_oder_pi,
)

LINIENARTEN = {"durchgezogen": "-", "gestrichelt": "--", "gepunktet": ":", "Strich-Punkt": "-."}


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
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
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

class KoordinatenFormular(QWidget):
    """Einklappbarer Abschnitt: Bereich und Schrittweite der Achsen."""

    geaendert = Signal()
    umgeklappt = Signal(bool)  # True = offen
    groesse_geaendert = Signal()  # feste Bild- oder Kästchengröße gewählt

    def __init__(self, d: Diagramm, offen: bool = True):
        super().__init__()
        self.d = d
        aussen = QVBoxLayout(self)
        aussen.setContentsMargins(0, 0, 0, 0)
        self.klapper = Aufklapper("Koordinatensystem")
        self.klapper.layout().setContentsMargins(0, 0, 0, 0)
        self.klapper.knopf.setToolTip("Koordinatensystem ein- oder ausklappen")
        self.klapper.knopf.setChecked(offen)
        self.klapper.knopf.toggled.connect(self.umgeklappt)
        aussen.addWidget(self.klapper)
        self.form = self.klapper.form
        self.form.setContentsMargins(0, 0, 0, 0)
        self.felder: list[tuple] = []  # (Feld, Achse, Attribut) – für aktualisieren()
        self.zusatz_felder: list[tuple] = []  # wie felder, aber ZahlFeld/Schalter im Bereich „Erweitert“
        self.cm_felder: list[tuple] = []
        raster = QGridLayout()
        for spalte, kopf in enumerate(["", "von", "bis", "Schritt", "Unterteilung"]):
            raster.addWidget(QLabel(kopf), 0, spalte)
        for spalte in (1, 2, 3, 4):
            raster.setColumnStretch(spalte, 1)
        raster.setColumnMinimumWidth(5, 6)  # Abstand: „in π“ gehört zur ganzen Achse, nicht zur Unterteilung
        raster.addWidget(QLabel("in π"), 0, 6, Qt.AlignmentFlag.AlignCenter)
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
            pi = QCheckBox()
            pi.setChecked(achse.pi_einheit)
            pi.setToolTip(f"{name}-Achse in Vielfachen von π einteilen (π/2, π, 3π/2 …) – z. B. für Sinus")
            pi.toggled.connect(lambda an, a=achse: self._pi_umschalten(a, an))
            raster.addWidget(pi, zeile, 6, Qt.AlignmentFlag.AlignCenter)
        self.form.addRow(raster)

        schrift = QComboBox()
        schrift.addItems(["mit Serifen", "ohne Serifen"])
        schrift.setCurrentIndex(0 if d.schrift == "serif" else 1)
        schrift.currentIndexChanged.connect(lambda i: self._setze(d, "schrift", ["serif", "sans"][i]))
        self.form.addRow("Schrift", schrift)

        groesse_zeile = QHBoxLayout()
        self.fest = QComboBox()
        self.fest.addItems(["Bildgröße", "Kästchengröße"])
        self.fest.setCurrentIndex(1 if d.kaestchen_cm else 0)
        self.fest.setToolTip("Was beim Zoomen auf dem Papier gleich bleibt:\n"
                             "Bildgröße: stufenlos zoomen, die Kästchen werden etwas größer oder kleiner\n"
                             "Kästchengröße: Kästchen wie im Heft, der Zoom springt zu runden Schritten (1, 2, 5, 10 …)")
        self.kaestchen = Zahl(d.kaestchen_cm or 0.5, minimum=0.1, maximum=5, schritt=0.1, dezimalen=2, einheit="cm")
        self.kaestchen.setToolTip("Breite eines Kästchens (eine Unterteilung) auf dem Papier")
        self.kaestchen.setVisible(bool(d.kaestchen_cm))
        self.fest.currentIndexChanged.connect(self._fest_geaendert)
        self.kaestchen.valueChanged.connect(self._fest_geaendert)
        groesse_zeile.addWidget(self.fest, 1)
        groesse_zeile.addWidget(self.kaestchen)
        self.form.addRow("Fest", groesse_zeile)

        for feld, achse, attr in self.felder:
            feld.pi_anzeige = achse.pi_einheit
            if isinstance(feld, SchrittZahl):
                feld.pi_modus(achse.pi_einheit)
            else:
                feld.lineEdit().setText(feld.textFromValue(feld.value()))

        erweitert = Aufklapper()
        tabelle = QGridLayout()
        tabelle.addWidget(QLabel("<i>x</i>"), 0, 1)
        tabelle.addWidget(QLabel("<i>y</i>"), 0, 2)
        zeilen = ["cm pro Schritt", "Skala erst ab", "Skala nur bis", "Gitter nur bei der Skala", "weitere Zahlen"]
        for zeile, text in enumerate(zeilen, start=1):
            tabelle.addWidget(QLabel(text), zeile, 0)
        for spalte, achse in enumerate((d.x, d.y), start=1):
            cm = Zahl(achse.cm_pro_schritt, minimum=0.1, maximum=10, schritt=0.1, einheit="cm")
            cm.valueChanged.connect(lambda w, a=achse: self._setze(a, "cm_pro_schritt", w))
            tabelle.addWidget(cm, 1, spalte)
            self.cm_felder.append((cm, achse))
            for zeile, attr in ((2, "skala_von"), (3, "skala_bis")):
                feld = ZahlFeld(getattr(achse, attr), "ganze Achse")
                feld.wert_geaendert.connect(lambda w, a=achse, n=attr: self._setze(a, n, w))
                tabelle.addWidget(feld, zeile, spalte)
                self.zusatz_felder.append((feld, achse, attr))
            nur = QCheckBox()
            nur.setChecked(achse.gitter_nur_in_skala)
            nur.toggled.connect(lambda an, a=achse: self._setze(a, "gitter_nur_in_skala", an))
            tabelle.addWidget(nur, 4, spalte)
            weitere = QLineEdit("; ".join(zahl_oder_pi(w) for w in achse.zusatzwerte))
            weitere.setPlaceholderText("z. B. pi/4")
            weitere.textEdited.connect(lambda t, a=achse, f=weitere: self._weitere_zahlen(a, f, t))
            tabelle.addWidget(weitere, 5, spalte)
        erweitert.form.addRow(tabelle)
        rand = QComboBox()
        rand.addItems(["geschlossene Linie", "Linien ragen hinaus"])
        rand.setToolTip("geschlossen: außen rundherum eine Linie, alle anderen enden genau dort\n"
                        "hinausragen: alle Linien gehen ein halbes Kästchen der Unterteilung weiter")
        rand.setCurrentIndex(1 if d.gitter.rand == "ueberstehend" else 0)
        rand.currentIndexChanged.connect(
            lambda i: self._setze(d.gitter, "rand", ["geschlossen", "ueberstehend"][i]))
        self.gitterrand = rand
        erweitert.form.addRow("Rand des Gitters", rand)
        # Bildgröße vorgeben: cm pro Schritt werden passend (und auf beiden Achsen gleich) berechnet
        groesse = QHBoxLayout()
        groesse.setSpacing(4)
        self.passen_b = Zahl(10, minimum=2, maximum=40, schritt=0.5, dezimalen=1, einheit="cm")
        self.passen_h = Zahl(8, minimum=2, maximum=40, schritt=0.5, dezimalen=1, einheit="cm")
        groesse.addWidget(self.passen_b, 1)
        groesse.addWidget(QLabel("×"))
        groesse.addWidget(self.passen_h, 1)
        einpassen = QPushButton("einpassen")
        einpassen.setToolTip("Bild so groß wie möglich, aber höchstens Breite × Höhe – Gitter bleibt quadratisch.\n"
                             "Bei sehr kleinen Kästchen werden die Schritte größer, z. B. 5 statt 1.")
        einpassen.clicked.connect(self._einpassen)
        groesse.addWidget(einpassen)
        self.nur_ohne_feste_kaestchen = [f for f, _ in self.cm_felder] + [self.passen_b, self.passen_h, einpassen]
        self._cm_sperren()
        erweitert.form.addRow("Bild höchstens", groesse)
        self.masse = hinweis("")
        erweitert.form.addRow(self.masse)
        self._masse_zeigen()
        self.geaendert.connect(self._masse_zeigen)
        erweitert.form.addRow(hinweis(
            "Gleiche „cm pro Schritt“ bei x und y ergeben ein quadratisches Gitter – auch wenn die Schritte "
            "verschieden sind (z. B. 1 und 10).<br>"
            "„Skala erst ab 0“ lässt links der y-Achse Platz, z. B. für einen Einheitskreis. "
            "Weitere Zahlen mit Semikolon trennen: pi/4; 3pi/4."))
        self.form.addRow(erweitert)

    def _setze(self, objekt, attr, wert) -> None:
        setattr(objekt, attr, wert)
        self.geaendert.emit()

    def _masse_zeigen(self) -> None:
        try:
            b, h = self.d.masse_cm()
        except Exception:  # z. B. gerade ungültige Eingabe
            return
        self.masse.setText(f"Aktuelle Bildgröße: {zahl_text(round(b, 1))} × {zahl_text(round(h, 1))} cm")

    def _einpassen(self) -> None:
        self.d.einpassen(self.passen_b.value(), self.passen_h.value())
        self.aktualisieren()  # auch die Schritte können sich geändert haben
        self.geaendert.emit()

    def cm_aktualisieren(self) -> None:
        for feld, achse in self.cm_felder:
            feld.blockSignals(True)
            feld.setValue(achse.cm_pro_schritt)
            feld.blockSignals(False)

    def _cm_sperren(self) -> None:
        """Bei fester Kästchengröße ergeben sich „cm pro Schritt“ und die Bildgröße von selbst."""
        for feld in self.nur_ohne_feste_kaestchen:
            feld.setEnabled(not self.d.kaestchen_cm)

    def _fest_geaendert(self, _=None) -> None:
        self.d.kaestchen_cm = round(self.kaestchen.value(), 3) if self.fest.currentIndex() == 1 else None
        self.kaestchen.setVisible(bool(self.d.kaestchen_cm))
        self._cm_sperren()
        self.groesse_geaendert.emit()

    def aktualisieren(self) -> None:
        """Felder nach Zoomen/Verschieben mit der Maus auf den neuen Stand bringen."""
        for feld, achse, attr in self.felder:
            feld.blockSignals(True)
            feld.setValue(getattr(achse, attr) or 0)
            feld.blockSignals(False)
        self.cm_aktualisieren()  # Zoomen passt auch die Kästchengröße an
        for feld, achse, attr in self.zusatz_felder:
            feld.setText(zahl_oder_pi(getattr(achse, attr)))

    def _pi_umschalten(self, achse, an: bool) -> None:
        """Achse auf Vielfache von π umstellen (oder zurück) und die Schritte passend wählen."""
        achse.pi_einheit = an
        einheit = math.pi / 2 if an else 1.0
        if an == (pi_kurz(achse.schritt) is None):  # Schritt passt nicht zur neuen Einteilung
            achse.schritt = einheit
            if achse.subschritt:
                achse.subschritt = einheit / 2
            achse.beschriftung_schritt = None
            # zurück zu ganzen Zahlen bzw. zu Vielfachen des Untergitters bei π
            raster = (achse.subschritt or achse.schritt) if an else achse.schritt
            achse.start = math.floor(achse.start / raster + 1e-9) * raster
            achse.ende = math.ceil(achse.ende / raster - 1e-9) * raster
        for feld, a, _ in self.felder:
            if a is achse:  # Anzeige umstellen, ohne dass das Feld seinen alten Wert zurückmeldet
                feld.blockSignals(True)
                feld.pi_modus(an)
                feld.blockSignals(False)
        self.aktualisieren()
        self.geaendert.emit()

    def _weitere_zahlen(self, achse, feld: QLineEdit, text: str) -> None:
        try:
            werte = tuple(zahl_aus_text(t) for t in text.split(";") if t.strip())
        except ValueError as fehler:
            feld.setStyleSheet(FEHLER_STIL)
            feld.setToolTip(str(fehler))
            return
        feld.setStyleSheet("")
        feld.setToolTip("")
        self._setze(achse, "zusatzwerte", werte)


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
    neue_funktion = Signal(str, str)  # (gewünschter Name oder "", Term) – z. B. „f′ zeichnen“

    def __init__(self, d: Diagramm, f: Funktion):
        super().__init__("Funktion")
        self.d, self.f = d, f

        self.name = QLineEdit(f.id)
        self.name.setMaxLength(12)
        self.name.textEdited.connect(self._name_aendern)
        self.form.addRow("Name", self.name)
        self.name_info = hinweis("")
        self.form.addRow(self.name_info)

        term_zeile = QHBoxLayout()
        self.term_label = QLabel(f"{f.id}(x) =")
        self.term = QLineEdit(f.term if isinstance(f.term, str) else "")
        self.term.setPlaceholderText("z. B. 0,5x^2 - 2")
        self.term.textEdited.connect(self._term_aendern)
        term_zeile.addWidget(self.term_label)
        term_zeile.addWidget(self.term)
        self.form.addRow("Term", term_zeile)
        # der Term wird jetzt im Kärtchen der Ebenenliste eingegeben (Doppelklick) – hier nur noch Fehler
        self.form.setRowVisible(term_zeile, False)
        self.term_fehler = hinweis("")
        self.term_fehler.setStyleSheet(fehler_textstil())
        self.term_fehler.hide()
        self.form.addRow(self.term_fehler)
        self.ableiten = QToolButton(text="Ableitung / Stammfunktion zeichnen")
        self.ableiten.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.ableiten.setMenu(QMenu(self.ableiten))
        self.ableiten.menu().aboutToShow.connect(self._ableiten_menue)
        self.form.addRow(self.ableiten)  # ganze Breite: braucht so weniger Platz
        self._name_info()

        self.farbe(f, "farbe", "Farbe")
        self.zahl(f, "staerke_pt", "Linienstärke", minimum=0.1, maximum=8, schritt=0.2, einheit="pt")
        self.auswahl(f, "linienstil", "Linienart", LINIENARTEN)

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
        self.kf_knopf = QPushButton()
        self._kf_bild(f.id)
        self.kf_knopf.setToolTip("Beschriftung K mit dem Namen der Funktion als Index")
        self.kf_knopf.clicked.connect(self._kf)
        self.beschriftung.setMinimumWidth(40)
        beschriftung.addWidget(self.beschriftung, 1)
        beschriftung.addWidget(self.kf_knopf)
        self.form.addRow("Beschriftung", beschriftung)
        self.optional_zahl(f, "beschriftung_x", "… bei x =", "automatisch")

        erweitert = Aufklapper()
        rand = {"kein": None, "voll ●": "voll", "offen ○": "offen"}
        self.auswahl(f, "rand_links", "Randpunkt links", rand, form=erweitert.form)
        self.auswahl(f, "rand_rechts", "Randpunkt rechts", rand, form=erweitert.form)
        self.schalter(f, "polstellen_linie", "Polstellen gestrichelt einzeichnen", form=erweitert.form)
        beschriftung_feinjustage(self, f, erweitert.form)
        self.aussen.addWidget(erweitert)
        self.ende()

    def _term_aendern(self, text: str) -> None:
        kontext = self.d.termkontext()
        bisher_gueltig = [a for a in self.d.funktionen
                          if a is not self.f and isinstance(a.term, str) and _gueltig(a, kontext)]
        kontext[self.f.id] = text  # mit dem neuen Term prüfen (Kreisbezüge über andere Funktionen)
        try:
            term_einlesen(text, kontext, name=self.f.id)
            for andere in bisher_gueltig:  # bleiben Funktionen gültig, die sich auf diese beziehen?
                term_einlesen(andere.term, kontext, name=andere.id)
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
                   and text not in FESTE_EBENEN and text not in RESERVIERTE_NAMEN)
        self.name.setStyleSheet("" if gueltig else FEHLER_STIL)
        self.name.setToolTip("" if gueltig else "Buchstabe am Anfang, eindeutig, keine Leerzeichen, "
                                                "nicht x, e, pi, sin …")
        if gueltig:
            alt = self.f.id
            if alt and alt != text:  # Bezüge mit umbenennen: f(x-2) → h(x-2), f'(x) → h'(x), F(x) → H(x)
                muster = re.compile(bezug_muster(alt))
                gross_alt = alt[0].upper() + alt[1:]
                gross_neu = text[0].upper() + text[1:] if text[0].islower() else None

                def neu_name(treffer):
                    if treffer.group(1) == alt:
                        return text
                    return gross_neu or treffer.group(1)

                belegt = {e.id for e in self.d.ebenen if not isinstance(e, str)}
                for andere in self.d.funktionen:
                    if andere is not self.f and isinstance(andere.term, str):
                        andere.term = muster.sub(neu_name, andere.term)
                        # die Stammfunktion selbst (Name F) heißt danach H
                        if andere.id == gross_alt and gross_neu and gross_neu not in belegt:
                            andere.id = gross_neu
            self.term_label.setText(f"{text}(x) =")
            self._kf_bild(text)
            self._setze(self.f, "id", text)
            self._name_info()

    def _name_info(self) -> None:
        """Hinweis, wenn der Name die Stammfunktion einer anderen Funktion bezeichnet (F zu f)."""
        andere = {g.id: g.term for g in self.d.funktionen if g is not self.f and g.id}
        zu = stammfunktions_namen(andere).get(self.f.id)
        self.name_info.setText(f"In Termen bedeutet {self.f.id}(x) die Stammfunktion von {zu} (mit C = 0). "
                               f"Mit dem Term {self.f.id}(x) wird sie gezeichnet." if zu else "")
        self.name_info.setVisible(bool(zu))

    def _ableiten_menue(self) -> None:
        menue = self.ableiten.menu()
        menue.clear()
        n = self.f.id
        for striche, zeichen in ((1, "′"), (2, "″"), (3, "‴")):
            menue.addAction(f"Ableitung {n}{zeichen}(x)",
                            lambda s=striche: self.neue_funktion.emit("", f"{n}{chr(39) * s}(x)"))
        if n[:1].islower():
            gross = n[0].upper() + n[1:]
            menue.addAction(f"Stammfunktion {gross}(x)  (C = 0)",
                            lambda: self.neue_funktion.emit(gross, f"{gross}(x)"))

    def _kf_bild(self, name: str) -> None:
        """Knopf zeigt K mit tiefgestelltem Funktionsnamen als Formel."""
        index = name if len(name) == 1 else rf"\mathrm{{{name}}}"
        try:
            bild = formel_bild(f"$K_{{{index}}}$", self.palette().color(QPalette.ColorRole.ButtonText).name(),
                               self.devicePixelRatioF())
            self.kf_knopf.setIcon(QIcon(bild))
            self.kf_knopf.setIconSize(bild.size() / bild.devicePixelRatio())
            self.kf_knopf.setText("")
        except ValueError:
            self.kf_knopf.setText(f"K_{name}")

    def _kf(self) -> None:
        text = f"$K_{{{self.f.id}}}$" if len(self.f.id) > 1 else f"$K_{self.f.id}$"
        self.beschriftung.setText(text)
        self._setze(self.f, "beschriftung", text)


POSITIONEN = {"oben rechts": "oben rechts", "oben": "oben", "oben links": "oben links", "links": "links",
              "unten links": "unten links", "unten": "unten", "unten rechts": "unten rechts",
              "rechts": "rechts"}


def _gueltig(f: Funktion, kontext: dict) -> bool:
    try:
        term_einlesen(f.term, kontext, name=f.id)
        return True
    except ValueError:
        return False


def funktions_text(f: Funktion) -> str:
    return f"{f.id}(x) = {f.term}"


class FehlerZeile(QLabel):
    def __init__(self):
        super().__init__()
        self.setWordWrap(True)
        self.setStyleSheet(fehler_textstil())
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
        for k in d.kreise:
            self.lage.addItem(f"auf dem Kreis {k.id}", k)
        traeger = p.kreis if p.kreis is not None else p.auf
        for i in range(self.lage.count()):
            if traeger is not None and self.lage.itemData(i) is traeger:
                self.lage.setCurrentIndex(i)
        self.lage.currentIndexChanged.connect(self._lage_aendern)
        self.form.addRow("Lage", self.lage)

        self.x = ZahlFeld(p.x, "")
        self.x.wert_geaendert.connect(lambda w: w is not None and self._setze(p, "x", w))
        self.form.addRow("x", self.x)
        self.y = ZahlFeld(p.y, "liegt auf der Funktion")
        self.y.wert_geaendert.connect(lambda w: w is not None and self._setze(p, "y", w))
        self.form.addRow("y", self.y)
        self.winkel = Zahl(p.winkel, minimum=-360, maximum=720, schritt=15, dezimalen=2, einheit="°")
        self.winkel.setToolTip("gemessen von der positiven x-Richtung, gegen den Uhrzeigersinn")
        self.winkel.valueChanged.connect(lambda w: self._setze(p, "winkel", w))
        self.form.addRow("Winkel", self.winkel)
        self._felder_zeigen()

        self.schalter(p, "koordinaten", "Koordinaten anzeigen, z. B. S (2|3)")
        self.auswahl(p, "position", "Beschriftung", POSITIONEN)
        self.auswahl(p, "stil", "Darstellung", {"voll ●": "voll", "offen ○": "offen", "Kreuz ×": "kreuz"})
        erweitert = Aufklapper()
        self.farbe(p, "farbe", "Farbe", form=erweitert.form)
        self.zahl(p, "groesse_mm", "Größe", form=erweitert.form, minimum=0.5, maximum=6, schritt=0.2,
                  einheit="mm")
        beschriftung_feinjustage(self, p, erweitert.form)
        self.aussen.addWidget(erweitert)
        self.form.addRow(hinweis("Indizes mit Unterstrich: S_1, P_{12}."))
        self.ende()

    def _felder_zeigen(self) -> None:
        auf_kreis = self.p.kreis is not None
        self.form.setRowVisible(self.x, not auf_kreis)
        self.form.setRowVisible(self.y, not auf_kreis)
        self.form.setRowVisible(self.winkel, auf_kreis)
        self.y.setEnabled(self.p.auf is None)

    def _lage_aendern(self) -> None:
        neu = self.lage.currentData()
        p = self.p
        if neu is None and (p.auf is not None or p.kreis is not None):
            x, y = self.d.punkt_lage(p)  # von „auf …“ zu „frei“: aktuelle Lage übernehmen
            p.x = round(x, 6)
            p.y = round(y, 6) if y == y else 0.0
            self.x.setText(zahl_oder_pi(p.x))
            self.y.setText(zahl_oder_pi(p.y))
        p.auf = neu if isinstance(neu, Funktion) else None
        p.kreis = neu if isinstance(neu, Kreis) else None
        if neu is not None:
            p.y = None
            self.y.setText("")
        self._felder_zeigen()
        self.geaendert.emit()

    def y_text(self) -> str:
        return zahl_oder_pi(self.p.y)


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
        self.ausserhalb = hinweis("Ein Teil des Dreiecks liegt außerhalb des Bildes – es wird am Rand "
                                  "abgeschnitten (Beschriftung nur, wenn ihre Kathete sichtbar ist).")
        self.form.addRow(self.ausserhalb)
        self.geaendert.connect(self._ausserhalb_pruefen)
        self._ausserhalb_pruefen()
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
        beschriftung_feinjustage(self, dr, erweitert.form)
        self.aussen.addWidget(erweitert)
        self.ende()

    def _ausserhalb_pruefen(self) -> None:
        self.ausserhalb.setVisible(not self.d.dreieck_im_bild(self.dr))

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


class GriechischeKnoepfe(QWidget):
    """α β γ δ unter dem Textfeld; δ verschwindet, wenn die linke Seite zu schmal ist."""

    gewaehlt = Signal(str)

    def __init__(self):
        super().__init__()
        zeile = QHBoxLayout(self)
        zeile.setContentsMargins(0, 0, 0, 0)
        zeile.setSpacing(4)
        self.knoepfe = []
        for name, zeichen in (("alpha", "α"), ("beta", "β"), ("gamma", "γ"), ("delta", "δ")):
            knopf = QPushButton(zeichen)
            knopf.setFixedWidth(36)
            knopf.clicked.connect(lambda _=False, n=name: self.gewaehlt.emit(n))
            zeile.addWidget(knopf)
            self.knoepfe.append(knopf)
        zeile.addStretch()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def _breite(self, anzahl: int) -> int:
        return anzahl * 36 + (anzahl - 1) * 4

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(self._breite(3), self.knoepfe[0].sizeHint().height())

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self._breite(4), self.knoepfe[0].sizeHint().height())

    def resizeEvent(self, event) -> None:  # noqa: N802
        self.knoepfe[3].setVisible(event.size().width() >= self._breite(4))
        super().resizeEvent(event)


class WinkelFormular(Formular):
    ARTEN = {"steigung": "Schnittwinkel mit der x-Achse", "schnitt": "Schnittwinkel zweier Geraden",
             "frei": "freier Winkel (Scheitel und zwei Punkte)", "kreis": "Winkel am Kreismittelpunkt"}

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
            wahl = UmbruchLayout()  # bei schmaler Seite untereinander
            for text, xor, tipp in (("Nebenwinkel", 1, "zum benachbarten Winkel (ergänzt sich zu 180°)"),
                                    ("Scheitelwinkel", 2, "zum gegenüberliegenden Winkel (gleich groß)")):
                knopf = QPushButton(text)
                knopf.setToolTip(tipp)
                knopf.clicked.connect(lambda _=False, x=xor: self._setze(w, "variante", (w.variante ^ x) % 4))
                wahl.addWidget(knopf)
            self.zurueck = QPushButton("Schnittwinkel")
            self.zurueck.setToolTip("zurück zum spitzen Schnittwinkel")
            self.zurueck.clicked.connect(lambda: self._setze(w, "variante", 0))
            wahl.addWidget(self.zurueck)
            self.form.addRow("anderer Winkel", wahl)
        elif w.art == "kreis":
            self.form.addRow("Kreis", kreis_auswahl(d, w.kreis, lambda k: self._pruefen_und_setzen("kreis", k)))
            self.zahl(w, "kreiswinkel", "Größe", minimum=-360, maximum=360, schritt=15, dezimalen=2, einheit="°")
        else:
            for attr, label in (("scheitel", "Scheitel"), ("punkt1", "1. Schenkel bis"),
                                ("punkt2", "2. Schenkel bis")):
                zeile = QHBoxLayout()
                for k in (0, 1):
                    feld = ZahlFeld(getattr(w, attr)[k])
                    feld.wert_geaendert.connect(lambda v, a=attr, k_=k: self._koordinate(a, k_, v))
                    zeile.addWidget(QLabel("xy"[k]))
                    zeile.addWidget(feld)
                self.form.addRow(label, zeile)
        self.form.addRow(self.fehler)

        self.beschriftung = QLineEdit(w.beschriftung or "")
        self.beschriftung.setPlaceholderText("keine")
        self.beschriftung.textEdited.connect(lambda t: self._setze(w, "beschriftung", t))
        self.form.addRow("Beschriftung", self.beschriftung)
        self.griechisch = GriechischeKnoepfe()
        self.griechisch.gewaehlt.connect(self._griechisch)
        self.form.addRow("", self.griechisch)
        self.schalter(w, "gradzahl", "Gradzahl anzeigen").setToolTip("auf dem Papier gemessen")
        if w.art == "frei":
            self.schalter(w, "schenkel", "Schenkel einzeichnen").setToolTip(
                "Strecken vom Scheitel zu den beiden Punkten")
        erweitert = Aufklapper()
        self.zahl(w, "radius_mm", "Radius", form=erweitert.form, minimum=2, maximum=40, schritt=1, einheit="mm")
        self.schalter(w, "fuellen", "Winkelfeld einfärben", form=erweitert.form)
        self.farbe(w, "farbe", "Farbe", form=erweitert.form)
        self.zahl(w, "staerke_pt", "Linienstärke", form=erweitert.form, minimum=0.2, maximum=4,
                  schritt=0.1, einheit="pt")
        beschriftung_feinjustage(self, w, erweitert.form)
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


def kreis_auswahl(d: Diagramm, aktuell, gewaehlt) -> QComboBox:
    feld = QComboBox()
    for k in d.kreise:
        feld.addItem(f"Kreis {k.id}", k)
        if k is aktuell:
            feld.setCurrentIndex(feld.count() - 1)
    feld.currentIndexChanged.connect(lambda i: gewaehlt(feld.itemData(i)))
    return feld


def platz_fuer_kreis(d: Diagramm, k: Kreis) -> None:
    """x-Achse nach links verlängern, bis der Kreis links der y-Achse ganz hineinpasst.
    Links vom Ursprung gibt es dann keine Skala und kein Gitter."""
    d.x.skala_von = 0.0 if d.x.skala_von is None else d.x.skala_von
    d.x.gitter_nur_in_skala = True
    x0 = d._achsen_lage()[0]
    links = x0 - d._mm_x(2 * d.kreis_radius_mm(k) + k.abstand_mm + 4)
    raster = d.x.subschritt or d.x.schritt
    d.x.start = math.floor(links / raster) * raster


def formel_bild(formel: str, farbe: str, faktor: float = 1.0) -> QPixmap:
    """mathtext-Formel als Bild mit durchsichtigem Hintergrund für ein QLabel."""
    import io

    from matplotlib.figure import Figure
    with matplotlib.rc_context({"mathtext.fontset": "stix", "font.size": 12}):
        fig = Figure(figsize=(0.01, 0.01))
        fig.text(0, 0, formel, color=farbe)
        puffer = io.BytesIO()
        fig.savefig(puffer, format="png", dpi=96 * faktor, transparent=True, bbox_inches="tight", pad_inches=0.02)
    bild = QPixmap()
    bild.loadFromData(puffer.getvalue(), "PNG")
    bild.setDevicePixelRatio(faktor)
    return bild


def beschriftung_feinjustage(formular: Formular, element, form) -> None:
    """Unter „Erweitert“: Beschriftung verschieben, Schriftgröße, Hintergrund."""
    zeile = QHBoxLayout()
    zeile.setSpacing(2)
    felder = []
    for i, zeichen, text in ((0, "↔", "nach rechts (negativ: nach links)"),
                             (1, "↕", "nach oben (negativ: nach unten)")):
        feld = Zahl(element.beschriftung_versatz[i], minimum=-100, maximum=100, schritt=0.5, dezimalen=1,
                    einheit="mm")
        feld.setToolTip("Beschriftung verschieben: " + text)
        pfeil = QLabel(zeichen)
        pfeil.setToolTip(feld.toolTip())
        if i == 1:
            zeile.addSpacing(10)  # Abstand zwischen den Paaren, damit jeder Pfeil bei seinem Feld steht
        zeile.addWidget(pfeil)
        zeile.addWidget(feld, 1)
        felder.append(feld)

    def versatz(_=None):
        formular._setze(element, "beschriftung_versatz", (felder[0].value(), felder[1].value()))

    for feld in felder:
        feld.valueChanged.connect(versatz)
    form.addRow("Beschriftung", zeile)
    d = getattr(formular, "d", None)
    standard = d.achsen.schriftgroesse_pt if d is not None else 11
    eigene = QCheckBox("eigene")
    eigene.setChecked(bool(element.beschriftung_groesse_pt))
    eigene.setToolTip("Aus: so groß wie die Zahlen an den Achsen")
    groesse = Zahl(element.beschriftung_groesse_pt or standard, minimum=4, maximum=40, schritt=1, dezimalen=1,
                   einheit="pt")
    groesse.setEnabled(eigene.isChecked())
    eigene.toggled.connect(lambda an: (groesse.setEnabled(an),
                                       formular._setze(element, "beschriftung_groesse_pt",
                                                       groesse.value() if an else None)))
    groesse.valueChanged.connect(lambda w: eigene.isChecked() and formular._setze(
        element, "beschriftung_groesse_pt", w))
    groessen_zeile = QHBoxLayout()
    groessen_zeile.addWidget(eigene)
    groessen_zeile.addWidget(groesse, 1)
    form.addRow("Schriftgröße", groessen_zeile)
    hintergrund = formular.schalter(element, "beschriftung_hintergrund", "weißer Hintergrund", form=form)
    hintergrund.setToolTip("Weißes Kästchen hinter der Beschriftung – gut lesbar über Gitter und Flächen")


def name_zeile(formular: Formular, element, platzhalter: str, strecke: bool = False) -> None:
    """Name (für die Ebenenliste) und Schalter „im Bild zeigen“ in einer Zeile."""
    zeile = QHBoxLayout()
    mit_strich = re.fullmatch(r"\$\\overline\{(.*)\}\$", element.name or "") if strecke else None
    name = QLineEdit(mit_strich.group(1) if mit_strich else element.name or "")
    name.setPlaceholderText(platzhalter)
    strich = QCheckBox("Strich über dem Namen") if strecke else None

    def uebernehmen():
        t = name.text().strip()
        if t and strich is not None and strich.isChecked():
            t = rf"$\overline{{{t.strip('$')}}}$"
        formular._setze(element, "name", t or None)

    name.textEdited.connect(uebernehmen)
    zeigen = QCheckBox("zeigen")
    zeigen.setToolTip("Namen auch im Bild zeigen (sonst nur in der Ebenenliste)")
    zeigen.setChecked(element.name_anzeigen)
    zeigen.toggled.connect(lambda an: formular._setze(element, "name_anzeigen", an))
    zeile.addWidget(name, 1)
    if strich is not None:  # AB → $\overline{AB}$: Kästchen, im Feld steht weiter nur AB
        strich.setChecked(mit_strich is not None)
        strich.setToolTip("Schreibweise für Strecken, z. B. A̅B̅")

        def umschalten():
            if strich.isChecked() and not name.text().strip():  # Name aus den Endpunkten, falls sie Punkte sind
                enden = [p.name if a == "an_punkt" and p is not None else None
                         for a, p in ((element.art1, element.bezug1), (element.art2, element.bezug2))]
                if all(enden):
                    name.setText("".join(enden))
                else:
                    name.setFocus()  # gleich lostippen
            uebernehmen()

        strich.clicked.connect(umschalten)
    zeile.addWidget(zeigen)
    formular.form.addRow("Name", zeile)
    if strich is not None:
        formular.form.addRow("", strich)


PFEILFORMEN = {"gefüllt": "gefuellt", "offen": "offen"}


def pfeil_laenge(formular: Formular, element, form) -> None:
    formular.zahl(element, "pfeil_mm", "Pfeillänge", form=form, minimum=1, maximum=20, schritt=0.5,
                  einheit="mm").setToolTip("Länge der Pfeilspitze")


class KreisFormular(Formular):
    def __init__(self, d: Diagramm, k: Kreis):
        super().__init__("Kreis")
        self.d, self.k = d, k
        name_zeile(self, k, "z. B. k")
        links = QCheckBox("links neben der y-Achse (z. B. Einheitskreis)")
        links.setChecked(k.links_an_y_achse)
        links.toggled.connect(self._links_umschalten)
        self.form.addRow("", links)
        zeile = QHBoxLayout()
        self.mitte = []
        for i in (0, 1):
            feld = ZahlFeld(k.mittelpunkt[i])
            feld.wert_geaendert.connect(lambda w, i_=i: self._mitte(i_, w))
            zeile.addWidget(QLabel("xy"[i]))
            zeile.addWidget(feld)
            self.mitte.append(feld)
        self.mitte_zeile = QWidget()
        self.mitte_zeile.setLayout(zeile)
        zeile.setContentsMargins(0, 0, 0, 0)
        self.form.addRow("Mittelpunkt", self.mitte_zeile)
        self.form.setRowVisible(self.mitte_zeile, not k.links_an_y_achse)

        radius = QHBoxLayout()
        feld = ZahlFeld(k.radius)
        feld.wert_geaendert.connect(lambda w: w is not None and w > 0 and self._setze(k, "radius", w))
        radius.addWidget(feld)
        einheit = QComboBox()
        einheiten = {"Einheiten der y-Achse": "y", "Einheiten der x-Achse": "x", "cm": "cm"}
        einheit.addItems(list(einheiten))
        einheit.setCurrentIndex(list(einheiten.values()).index(k.radius_einheit))
        einheit.currentIndexChanged.connect(lambda i: self._setze(k, "radius_einheit", list(einheiten.values())[i]))
        radius.addWidget(einheit)
        self.form.addRow("Radius", radius)

        self.farbe(k, "farbe", "Farbe")
        self.zahl(k, "staerke_pt", "Linienstärke", minimum=0.1, maximum=8, schritt=0.2, einheit="pt")
        self.auswahl(k, "linienstil", "Linienart", LINIENARTEN)
        knopf = QPushButton("Platz links der y-Achse schaffen")
        knopf.setToolTip("x-Achse nach links verlängern, damit der Kreis ganz zu sehen ist")
        knopf.clicked.connect(lambda: (platz_fuer_kreis(d, k), self.geaendert.emit()))
        self.form.addRow("", knopf)

        erweitert = Aufklapper()
        self.zahl(k, "abstand_mm", "Abstand zur y-Achse", form=erweitert.form, minimum=0, maximum=60,
                  schritt=1, einheit="mm")
        self.schalter(k, "fuellen", "Kreisfläche leicht einfärben", form=erweitert.form)
        beschriftung_feinjustage(self, k, erweitert.form)
        self.aussen.addWidget(erweitert)
        self.form.addRow(hinweis("Der Kreis bleibt auf dem Papier rund, auch wenn x- und y-Achse "
                                 "verschieden eingeteilt sind."))
        self.ende()

    def _links_umschalten(self, an: bool) -> None:
        if not an:  # bisherige Lage als festen Mittelpunkt übernehmen
            mx, my = self.d.kreis_mitte(self.k)
            self.k.mittelpunkt = (round(mx, 6), round(my, 6))
            for feld, wert in zip(self.mitte, self.k.mittelpunkt):
                feld.setText(zahl_oder_pi(wert))
        self.form.setRowVisible(self.mitte_zeile, not an)
        self._setze(self.k, "links_an_y_achse", an)

    def _mitte(self, i: int, wert) -> None:
        if wert is None:
            return
        mitte = list(self.k.mittelpunkt)
        mitte[i] = wert
        self._setze(self.k, "mittelpunkt", tuple(mitte))


ENDPUNKT_ARTEN = {"an_punkt": "an einem Punkt (P, Q …)", "frei": "frei (x und y)", "kreis": "auf einem Kreis", "mitte": "Kreismittelpunkt",
                  "funktion": "auf einer Funktion", "lot": "Lot auf die x-Achse"}


class StreckeFormular(Formular):
    def __init__(self, d: Diagramm, s: Strecke):
        super().__init__("Strecke")
        self.d, self.s = d, s
        name_zeile(self, s, "z. B. s, s_1 oder AB", strecke=True)
        self.fehler = FehlerZeile()
        self.zeilen: dict[int, dict[str, QWidget]] = {}
        for i in (1, 2):
            self._endpunkt(i)
        self.form.addRow(self.fehler)
        self.farbe(s, "farbe", "Farbe")
        self.zahl(s, "staerke_pt", "Linienstärke", minimum=0.1, maximum=8, schritt=0.2, einheit="pt")
        self.auswahl(s, "linienstil", "Linienart", LINIENARTEN)
        wo_feld = self.auswahl(s, "pfeil", "Pfeilspitze", {"keine": "keine", "an Endpunkt 1": "anfang",
                                                 "an Endpunkt 2": "ende", "an beiden Enden": "beide"})
        form_feld = self.auswahl(s, "pfeil_stil", "Form", PFEILFORMEN)
        erweitert = Aufklapper()
        pfeil_laenge(self, s, erweitert.form)
        self.form.setRowVisible(form_feld, s.pfeil != "keine")
        wo_feld.currentIndexChanged.connect(lambda _: self.form.setRowVisible(form_feld, s.pfeil != "keine"))
        beschriftung_feinjustage(self, s, erweitert.form)
        self.aussen.addWidget(erweitert)
        self.form.addRow(hinweis("Beispiel Einheitskreis: Endpunkt 1 auf dem Kreis bei 60°, "
                                 "Endpunkt 2 als Lot auf die x-Achse ergibt die Sinus-Strecke."))
        self.ende()

    def _endpunkt(self, i: int) -> None:
        s, d = self.s, self.d
        art = QComboBox()
        moeglich = [a for a in ENDPUNKT_ARTEN
                    if (a not in ("kreis", "mitte") or d.kreise) and (a != "funktion" or d.funktionen)
                    and (a != "an_punkt" or d.punkte)]
        if getattr(s, f"art{i}") not in moeglich:
            moeglich.append(getattr(s, f"art{i}"))
        for a in moeglich:
            art.addItem(ENDPUNKT_ARTEN[a], a)
        art.setCurrentIndex(moeglich.index(getattr(s, f"art{i}")))
        art.currentIndexChanged.connect(lambda _, i_=i, c=art: self._art(i_, c.currentData()))
        self.form.addRow(QLabel(f"<b>Endpunkt {i}</b>"))
        self.form.addRow("Art", art)

        felder: dict[str, QWidget] = {}
        punkt = getattr(s, f"punkt{i}") or (0.0, 0.0)
        zeile = QHBoxLayout()
        zeile.setContentsMargins(0, 0, 0, 0)
        for k in (0, 1):
            feld = ZahlFeld(punkt[k])
            feld.wert_geaendert.connect(lambda w, i_=i, k_=k: self._punkt(i_, k_, w))
            zeile.addWidget(QLabel("xy"[k]))
            zeile.addWidget(feld)
        felder["punkt"] = QWidget()
        felder["punkt"].setLayout(zeile)
        self.form.addRow("Punkt", felder["punkt"])

        felder["kreis"] = kreis_auswahl(d, getattr(s, f"kreis{i}"),
                                        lambda k, i_=i: self._pruefen_und_setzen(f"kreis{i_}", k))
        self.form.addRow("Kreis", felder["kreis"])
        felder["winkel"] = Zahl(getattr(s, f"winkel{i}"), minimum=-360, maximum=720, schritt=15,
                                dezimalen=2, einheit="°")
        felder["winkel"].valueChanged.connect(lambda w, i_=i: self._pruefen_und_setzen(f"winkel{i_}", w))
        self.form.addRow("Winkel", felder["winkel"])

        funktion = QComboBox()
        for f in d.funktionen:
            funktion.addItem(funktions_text(f), f)
            if f is getattr(s, f"funktion{i}"):
                funktion.setCurrentIndex(funktion.count() - 1)
        funktion.currentIndexChanged.connect(
            lambda _, i_=i, c=funktion: self._pruefen_und_setzen(f"funktion{i_}", c.currentData()))
        felder["funktion"] = funktion
        self.form.addRow("Funktion", funktion)
        bezug = QComboBox()
        for p in d.punkte:
            bezug.addItem(f"Punkt {p.name or p.id}", p)
            if p is getattr(s, f"bezug{i}"):
                bezug.setCurrentIndex(bezug.count() - 1)
        bezug.currentIndexChanged.connect(
            lambda _, i_=i, c=bezug: self._pruefen_und_setzen(f"bezug{i_}", c.currentData()))
        felder["bezug"] = bezug
        self.form.addRow("Punkt", bezug)
        felder["x"] = ZahlFeld(getattr(s, f"x{i}"))
        felder["x"].wert_geaendert.connect(lambda w, i_=i: w is not None and self._pruefen_und_setzen(f"x{i_}", w))
        self.form.addRow("bei x =", felder["x"])
        self.zeilen[i] = felder
        self._sichtbar(i)

    def _sichtbar(self, i: int) -> None:
        art = getattr(self.s, f"art{i}")
        noetig = {"frei": {"punkt"}, "kreis": {"kreis", "winkel"}, "mitte": {"kreis"},
                  "funktion": {"funktion", "x"}, "lot": set(), "an_punkt": {"bezug"}}[art]
        for name, feld in self.zeilen[i].items():
            self.form.setRowVisible(feld, name in noetig)

    def _art(self, i: int, art: str) -> None:
        s = self.s
        alt = {n: getattr(s, n) for n in (f"art{i}", f"punkt{i}", f"kreis{i}", f"funktion{i}", f"bezug{i}")}
        if art == "frei" and getattr(s, f"punkt{i}") is None:
            try:  # bisherige Lage als Startwert
                x, y = self.d._endpunkt(s, i)
            except ValueError:
                x, y = 0.0, 0.0
            setattr(s, f"punkt{i}", (round(x, 6), round(y, 6)))
        if art in ("kreis", "mitte") and getattr(s, f"kreis{i}") is None and self.d.kreise:
            setattr(s, f"kreis{i}", self.d.kreise[0])
        if art == "funktion" and getattr(s, f"funktion{i}") is None and self.d.funktionen:
            setattr(s, f"funktion{i}", self.d.funktionen[0])
        if art == "an_punkt" and getattr(s, f"bezug{i}") is None and self.d.punkte:
            setattr(s, f"bezug{i}", self.d.punkte[0])
        setattr(s, f"art{i}", art)
        try:
            self.d.strecken_punkte(s)
        except ValueError as fehler:
            for n, w in alt.items():
                setattr(s, n, w)
            self.fehler.zeigen(str(fehler))
            return
        self.fehler.zeigen(None)
        punkt = getattr(s, f"punkt{i}")
        if punkt is not None:
            felder = self.zeilen[i]["punkt"].findChildren(ZahlFeld)
            for feld, wert in zip(felder, punkt):
                feld.setText(zahl_oder_pi(wert))
        self._sichtbar(i)
        self.geaendert.emit()

    def _punkt(self, i: int, k: int, wert) -> None:
        if wert is None:
            return
        punkt = list(getattr(self.s, f"punkt{i}") or (0.0, 0.0))
        punkt[k] = wert
        self._pruefen_und_setzen(f"punkt{i}", tuple(punkt))

    def _pruefen_und_setzen(self, attr, neu) -> None:
        alt = getattr(self.s, attr)
        setattr(self.s, attr, neu)
        try:
            self.d.strecken_punkte(self.s)
        except ValueError as fehler:
            setattr(self.s, attr, alt)
            self.fehler.zeigen(str(fehler))
            return
        self.fehler.zeigen(None)
        self.geaendert.emit()


class VektorFormular(Formular):
    def __init__(self, d: Diagramm, v: Vektor):
        super().__init__("Vektor")
        self.d, self.v = d, v
        name_zeile(self, v, "z. B. a, F_G oder AB")

        self.beginn, self.schluss = QComboBox(), QComboBox()
        self.beginn.currentIndexChanged.connect(lambda i: self._ende_setzen(False, i))
        self.schluss.currentIndexChanged.connect(lambda i: self._ende_setzen(True, i))
        self.form.addRow("Anfang", self.beginn)
        self.anfang, self.anfang_zeile = self._paar("xy", v.anfang, self._anfang_aendern)
        self.form.addRow("Punkt", self.anfang_zeile)
        self.form.addRow("Spitze", self.schluss)

        self.komponenten, zeile = self._paar("xy", (v.dx, v.dy), self._komponente_aendern)
        self.komponenten_zeile = zeile
        zeile.setToolTip("So weit geht der Vektor nach rechts (x) und nach oben (y); negativ: links bzw. unten")
        self.form.addRow("Komponenten", zeile)
        self.laenge = Zahl(0, minimum=0, schritt=0.5)
        self.winkel = Zahl(0, minimum=-360, maximum=360, schritt=15, dezimalen=2, einheit="°")
        self.winkel.setToolTip("gemessen von der positiven x-Richtung, gegen den Uhrzeigersinn")
        self._lage_zeigen()
        self.laenge.valueChanged.connect(self._polar_aendern)
        self.winkel.valueChanged.connect(self._polar_aendern)
        self.form.addRow("Länge", self.laenge)
        self.form.addRow("Winkel", self.winkel)
        if not math.isclose(d._mm_pro_x(), d._mm_pro_y(), rel_tol=1e-6):
            self.form.addRow(hinweis("Die Achsen sind verschieden eingeteilt: Länge und Winkel gelten für die "
                                     "Koordinaten, auf dem Papier sehen sie anders aus."))

        self.farbe(v, "farbe", "Farbe")
        self.zahl(v, "staerke_pt", "Linienstärke", minimum=0.1, maximum=8, schritt=0.2, einheit="pt")
        self.auswahl(v, "linienstil", "Linienart", LINIENARTEN)
        self.auswahl(v, "pfeil_stil", "Pfeilspitze", PFEILFORMEN)
        erweitert = Aufklapper()
        pfeil_laenge(self, v, erweitert.form)
        beschriftung_feinjustage(self, v, erweitert.form)
        self.aussen.addWidget(erweitert)
        self.form.addRow(hinweis("Der Pfeil über dem Namen kommt von selbst dazu."))
        self.ende()

    def _paar(self, zeichen, werte, aendern) -> tuple[list[ZahlFeld], QWidget]:
        """Zwei Zahlenfelder nebeneinander in einer Zeile."""
        zeile = QHBoxLayout()
        zeile.setContentsMargins(0, 0, 0, 0)
        felder = []
        for i in (0, 1):
            feld = ZahlFeld(werte[i])
            feld.wert_geaendert.connect(lambda w, i_=i: w is not None and aendern(i_, w))
            zeile.addWidget(QLabel(zeichen[i]))
            zeile.addWidget(feld)
            felder.append(feld)
        behaelter = QWidget()
        behaelter.setLayout(zeile)
        return felder, behaelter

    # Mögliche Lagen für Anfang bzw. Spitze: (Text, Element oder None, Teil des Vektors, Anfang aus dem Ende?)
    def _moeglich(self, ende: bool) -> list[tuple]:
        from .hauptfenster import lesbar
        v = self.v
        liste = [("aus den Komponenten" if ende else "frei (x und y)", None, "spitze", False)]
        if not ende and v.ende_bezug is not None:
            liste.append(("ergibt sich aus der Spitze", None, "spitze", True))
        liste += [(f"am Punkt {p.name or p.id}", p, "spitze", False) for p in self.d.punkte]
        for w in self.d.vektoren:
            if w is not v:
                name = lesbar(w.name) or w.id
                liste += [(f"an der Spitze von {name}", w, "spitze", False), (f"am Anfang von {name}", w, "anfang", False)]
        return [m for m in liste if self._geht(ende, m)]

    def _geht(self, ende: bool, moeglichkeit) -> bool:
        """Probeweise setzen: Vektoren dürfen nicht im Kreis voneinander abhängen."""
        namen = ("bezug", "bezug_teil", "ende_bezug", "ende_teil", "anfang_aus_ende")
        alt = [getattr(self.v, n) for n in namen]
        self._zuordnen(ende, moeglichkeit)
        try:
            for w in self.d.vektoren:
                self.d.vektor_punkte(w)
            return True
        except ValueError:
            return False
        finally:
            for n, wert in zip(namen, alt):
                setattr(self.v, n, wert)

    def _zuordnen(self, ende: bool, moeglichkeit) -> None:
        _, element, teil, aus_ende = moeglichkeit
        v = self.v
        if ende:
            v.ende_bezug, v.ende_teil = element, teil
            if element is None:
                v.anfang_aus_ende = False
        else:
            v.bezug, v.bezug_teil, v.anfang_aus_ende = element, teil, aus_ende

    def _ende_setzen(self, ende: bool, nummer: int) -> None:
        v = self.v
        (x1, y1), (x2, y2) = self.d.vektor_punkte(v)  # bisherige Lage, damit beim Lösen nichts springt
        if all(math.isfinite(w) for w in (x1, y1, x2, y2)):
            v.anfang = (round(x1, 9), round(y1, 9))
            v.dx, v.dy = round(x2 - x1, 9), round(y2 - y1, 9)
        self._zuordnen(ende, self.moeglich[ende][nummer])
        self._lage_zeigen()
        self.geaendert.emit()

    def _lage_zeigen(self) -> None:
        """Auswahllisten und Felder an den Vektor anpassen."""
        v = self.v
        self.moeglich = {}
        for ende, feld, element, teil in ((False, self.beginn, v.bezug, v.bezug_teil),
                                          (True, self.schluss, v.ende_bezug, v.ende_teil)):
            liste = self.moeglich[ende] = self._moeglich(ende)
            feld.blockSignals(True)
            feld.clear()
            feld.addItems([m[0] for m in liste])
            for i, (_, el, t, aus_ende) in enumerate(liste):
                if (not ende and v.anfang_aus_ende and aus_ende
                        or not (not ende and v.anfang_aus_ende) and not aus_ende and el is element
                        and (not isinstance(el, Vektor) or t == teil)):
                    feld.setCurrentIndex(i)
            feld.blockSignals(False)
        frei = v.bezug is None and not v.anfang_aus_ende
        self.form.setRowVisible(self.anfang_zeile, frei)
        fest = v.ende_bezug is not None and not v.anfang_aus_ende  # beide Enden sitzen fest
        for feld in (self.komponenten_zeile, self.laenge, self.winkel):
            feld.setEnabled(not fest)
        if fest:  # nur zur Anzeige
            (x1, y1), (x2, y2) = self.d.vektor_punkte(v)
            if all(math.isfinite(w) for w in (x1, y1, x2, y2)):
                v.dx, v.dy = round(x2 - x1, 9), round(y2 - y1, 9)
        for felder, werte in ((self.anfang, v.anfang), (self.komponenten, (v.dx, v.dy))):
            for feld, wert in zip(felder, werte):
                feld.setText(zahl_oder_pi(wert))
        self._polar_zeigen()

    def _anfang_aendern(self, i: int, wert: float) -> None:
        anfang = list(self.v.anfang)
        anfang[i] = wert
        self._setze(self.v, "anfang", tuple(anfang))

    def _komponente_aendern(self, i: int, wert: float) -> None:
        setattr(self.v, ("dx", "dy")[i], wert)
        self._polar_zeigen()
        self.geaendert.emit()

    def _polar_zeigen(self) -> None:
        """Länge und Winkel aus den Komponenten; beim Nullvektor bleibt der Winkel stehen."""
        laenge = math.hypot(self.v.dx, self.v.dy)
        paare = [(self.laenge, laenge)]
        if laenge:
            paare.append((self.winkel, math.degrees(math.atan2(self.v.dy, self.v.dx))))
        for feld, wert in paare:
            feld.blockSignals(True)
            feld.setValue(wert)
            feld.blockSignals(False)

    def _polar_aendern(self) -> None:
        t = math.radians(self.winkel.value())
        # runden, damit z. B. bei 90° genau 0 herauskommt
        self.v.dx = round(self.laenge.value() * math.cos(t), 9)
        self.v.dy = round(self.laenge.value() * math.sin(t), 9)
        for feld, wert in zip(self.komponenten, (self.v.dx, self.v.dy)):
            feld.setText(zahl_oder_pi(wert))
        self.geaendert.emit()


class FlaecheFormular(Formular):
    STREIFEN = {"Fläche": "", "Untersumme": "unter", "Obersumme": "ober", "Unter- und Obersumme": "beide"}
    BESCHRIFTUNG = {"keine": "", "Summe (U, O = …)": "summe", "Flächeninhalt (A ≈ …)": "inhalt", "Integral mit Grenzen": "integral",
                    "Integral mit Wert (∫ … = …)": "integral_wert", "eigener Text": None}

    def __init__(self, d: Diagramm, fl: Flaeche):
        super().__init__("Fläche (Integral)")
        self.d, self.fl = d, fl
        oben = QComboBox()
        for f in d.funktionen:
            oben.addItem(funktions_text(f), f)
            if f is fl.oben:
                oben.setCurrentIndex(oben.count() - 1)
        oben.currentIndexChanged.connect(lambda i: self._setze(fl, "oben", oben.itemData(i)))
        self.form.addRow("zwischen", oben)
        unten = QComboBox()
        unten.addItem("der x-Achse", None)
        for f in d.funktionen:
            unten.addItem(funktions_text(f), f)
            if f is fl.unten:
                unten.setCurrentIndex(unten.count() - 1)
        unten.currentIndexChanged.connect(lambda i: (self._setze(fl, "unten", unten.itemData(i)), streifen_zeigen()))
        self.form.addRow("und", unten)

        darstellung = QComboBox()
        darstellung.addItems(list(self.STREIFEN))
        darstellung.setCurrentIndex(list(self.STREIFEN.values()).index(fl.streifen))
        darstellung.setToolTip("Unter- und Obersumme nähern das Integral durch Rechtecke an.\n"
                               "Sie gibt es nur zwischen einer Funktion und der x-Achse.")
        self.form.addRow("Darstellung", darstellung)
        anzahl = Zahl(fl.streifen_anzahl, minimum=1, maximum=200, schritt=1, dezimalen=0)
        anzahl.valueChanged.connect(lambda w: (self._setze(fl, "streifen_anzahl", round(w)), streifen_melden()))
        self.form.addRow("Streifen", anzahl)
        farbe_ober = self.farbe(fl, "farbe_ober", "Obersumme")
        farbe_unter = self.farbe(fl, "farbe_unter", "Untersumme")

        grenzen = QHBoxLayout()
        self.grenzen = []
        for attr in ("von", "bis"):
            feld = ZahlFeld(getattr(fl, attr))
            feld.wert_geaendert.connect(lambda w, a=attr: w is not None and self._setze(fl, a, w))
            grenzen.addWidget(QLabel(attr))
            grenzen.addWidget(feld)
            self.grenzen.append(feld)
        self.form.addRow("x", grenzen)
        knopf = QPushButton("Grenzen an die Schnittstellen setzen")
        knopf.setToolTip("Sucht die Schnittpunkte der beiden Kurven (bzw. die Nullstellen) im Bild")
        knopf.clicked.connect(self._schnittstellen)
        self.form.addRow("", knopf)
        self.meldung = FehlerZeile()
        self.form.addRow(self.meldung)

        betrag = self.schalter(fl, "betrag", "Flächeninhalt berechnen (Betrag)")
        betrag.setToolTip("An: Flächeninhalt – Teile unter der x-Achse bzw. unter der anderen Kurve zählen "
                          "positiv, im Integral steht dann |…|.\nAus: Wert des Integrals – kann negativ oder 0 "
                          "sein, wenn sich Teilflächen aufheben.")

        zeile = QHBoxLayout()
        art = QComboBox()
        art.addItems(list(self.BESCHRIFTUNG))
        werte = list(self.BESCHRIFTUNG.values())

        def inhalt_erlauben() -> None:
            """„A ≈ …“ gibt es nur beim Flächeninhalt, „U, O = …“ nur bei Streifen; sonst passend wechseln."""
            inhalt, summe = werte.index("inhalt"), werte.index("summe")
            art.model().item(inhalt).setEnabled(fl.mit_betrag)
            art.model().item(summe).setEnabled(bool(fl.summe))
            if art.currentIndex() == inhalt and not fl.mit_betrag:
                art.setCurrentIndex(summe if fl.summe else werte.index("integral_wert"))
            elif art.currentIndex() == summe and not fl.summe:
                art.setCurrentIndex(inhalt if fl.mit_betrag else werte.index("integral_wert"))

        def streifen_melden() -> None:
            self.meldung.zeigen("Hier ist die Funktion nicht überall definiert oder sie wird unendlich groß – "
                                "dort gibt es keine Unter- und Obersumme."
                                if fl.summe and d.streifen_hoehen(fl) is None else None)

        def streifen_zeigen() -> None:
            darstellung.setEnabled(fl.unten is None)
            self.form.setRowVisible(anzahl, bool(fl.summe))
            self.form.setRowVisible(farbe_ober, fl.summe in ("ober", "beide"))
            self.form.setRowVisible(farbe_unter, fl.summe in ("unter", "beide"))
            erweitert.form.setRowVisible(farbzeile, not fl.summe)  # die Summen haben eigene Farben
            self.form.setRowVisible(betrag, not fl.summe)
            inhalt_erlauben()
            streifen_melden()

        def darstellung_geaendert(i: int) -> None:
            fl.streifen = list(self.STREIFEN.values())[i]
            streifen_zeigen()
            self.geaendert.emit()

        darstellung.currentIndexChanged.connect(darstellung_geaendert)
        betrag.toggled.connect(lambda _: inhalt_erlauben())
        eigener = fl.beschriftung not in werte
        art.setCurrentIndex(len(werte) - 1 if eigener else werte.index(fl.beschriftung))
        text = QLineEdit(fl.beschriftung if eigener else "")
        text.setPlaceholderText("z. B. $A_1$")
        text.setVisible(eigener)

        def uebernehmen():
            wert = werte[art.currentIndex()]
            text.setVisible(wert is None)
            self._setze(fl, "beschriftung", text.text() if wert is None else wert)

        art.currentIndexChanged.connect(uebernehmen)
        text.textEdited.connect(uebernehmen)
        zeile.addWidget(art)
        zeile.addWidget(text, 1)
        self.form.addRow("Beschriftung", zeile)
        self.schalter(fl, "schraffur", "schraffieren (gut für Schwarz-Weiß-Druck)")

        erweitert = Aufklapper()
        eigene = QCheckBox("eigene Farbe")
        eigene.setChecked(fl.farbe is not None)
        farbknopf = FarbKnopf(fl.farbe or (fl.oben.farbe if fl.oben else None) or "black")
        farbknopf.setEnabled(fl.farbe is not None)
        eigene.toggled.connect(lambda an: (farbknopf.setEnabled(an),
                                           self._setze(fl, "farbe", farbknopf.farbe if an else None)))
        farbknopf.farbe_geaendert.connect(lambda f: self._setze(fl, "farbe", f))
        farbzeile = QHBoxLayout()
        farbzeile.addWidget(eigene)
        farbzeile.addWidget(farbknopf)
        farbzeile.addStretch()
        erweitert.form.addRow("Farbe", farbzeile)
        streifen_zeigen()
        oben.currentIndexChanged.connect(lambda _: streifen_melden())
        for feld in self.grenzen:
            feld.wert_geaendert.connect(lambda _: streifen_melden())
        deckkraft = Zahl(fl.deckkraft * 100, minimum=0, maximum=100, schritt=5, dezimalen=0, einheit="%")
        deckkraft.valueChanged.connect(lambda w: self._setze(fl, "deckkraft", w / 100))
        erweitert.form.addRow("Deckkraft", deckkraft)
        self.schalter(fl, "schraffur_umgekehrt", "Schraffur andersherum (\\\\\\ statt ///)", form=erweitert.form)
        beschriftung_feinjustage(self, fl, erweitert.form)
        self.aussen.addWidget(erweitert)
        self.form.addRow(hinweis("Im Integral steht die zuerst gewählte Funktion vorne. Das Kärtchen zeigt "
                                 "Integral und Wert."))
        self.ende()

    def _schnittstellen(self) -> None:
        d, fl = self.d, self.fl
        stellen = d.schnittstellen(fl.oben, fl.unten, d.x.start, d.x.ende)
        if len(stellen) < 2:
            self.meldung.zeigen("Im Bild gibt es keine zwei Schnittstellen – bitte die Grenzen selbst eingeben.")
            return
        mitte = (fl.von + fl.bis) / 2
        paare = list(zip(stellen[:-1], stellen[1:]))
        von, bis = min(paare, key=lambda p: 0 if p[0] <= mitte <= p[1] else min(abs(p[0] - mitte), abs(p[1] - mitte)))
        fl.von, fl.bis = round(von, 6), round(bis, 6)
        for feld, wert in zip(self.grenzen, (fl.von, fl.bis)):
            feld.setText(zahl_oder_pi(wert))
        self.meldung.zeigen(None)
        self.geaendert.emit()


SIGMA_AUSWAHL = {"1σ-Bereich (μ ± σ)": "sigma1", "2σ-Bereich (μ ± 2σ)": "sigma2", "3σ-Bereich (μ ± 3σ)": "sigma3"}


class VerteilungFormular(Formular):
    """Gemeinsames der Formulare für Binomial- und Normalverteilung (self.v ist die Verteilung)."""
    verteilung_geaendert = Signal(bool)  # Kennwerte geändert; True: Bereich mit anpassen
    MARKIERT: dict[str, str] = {}
    MIT_K = False  # eine einzelne Grenze heißt k (ganzzahlig) statt a oder b

    def _hervorheben(self, **zahl) -> None:
        ganz = zahl.get("dezimalen") == 0
        self.markiert = self.auswahl(self.v, "markiert", "Hervorheben", self.MARKIERT)
        self.markiert.currentIndexChanged.connect(lambda _: self._zeigen())
        zeile = QHBoxLayout()
        zeile.setContentsMargins(0, 0, 0, 0)
        self.grenzen = {}
        for attr in ("von", "bis"):
            wort = QLabel()
            feld = Zahl(getattr(self.v, attr), **zahl)
            feld.valueChanged.connect(lambda w, a=attr: self._setze(self.v, a, round(w) if ganz else round(w, 12)))
            zeile.addWidget(wort)
            zeile.addWidget(feld, 1)
            self.grenzen[attr] = (wort, feld)
        self.grenzen_zeile = QWidget()
        self.grenzen_zeile.setLayout(zeile)
        self.form.addRow("", self.grenzen_zeile)
        self.sigma_text = hinweis("")
        self.form.addRow("", self.sigma_text)

    def _im_bild(self) -> None:
        im_bild = QHBoxLayout()
        kaestchen = []
        for attr, text, tipp in (("wert_anzeigen", "P(…)", "Wahrscheinlichkeit des hervorgehobenen Bereichs"),
                                 ("mu_anzeigen", "μ", "Erwartungswert (Mittelwert)"),
                                 ("sigma_anzeigen", "σ", "Standardabweichung")):
            feld = QCheckBox(text)
            feld.setToolTip(tipp + " ins Bild schreiben")
            feld.setChecked(getattr(self.v, attr))
            feld.toggled.connect(lambda an, a=attr: self._setze(self.v, a, an))
            im_bild.addWidget(feld)
            kaestchen.append(feld)
        im_bild.addStretch()
        self.wert, self.mu, self.sigma = kaestchen
        self.form.addRow("Beschriftung", im_bild)

    def _deckkraft(self, form) -> None:
        feld = Zahl(self.v.deckkraft * 100, minimum=0, maximum=100, schritt=5, dezimalen=0, einheit="%")
        feld.valueChanged.connect(lambda w: self._setze(self.v, "deckkraft", w / 100))
        form.addRow("Deckkraft", feld)

    def _parameter(self, attr: str, wert) -> None:
        # nur mitführen, wenn der Bereich noch der automatische ist – sonst hat ihn jemand eingestellt
        anpassen = autofokus.passt_genau(self.d)
        setattr(self.v, attr, wert)
        self._zeigen()
        self.verteilung_geaendert.emit(anpassen)

    def _zeigen(self) -> None:
        b = self.v
        an = bool(b.markiert)
        sigma = b.sigma_grenzen()
        self.form.setRowVisible(self.grenzen_zeile, an and sigma is None)
        self.form.setRowVisible(self.sigma_text, sigma is not None)
        if sigma is not None:
            text = f"von {zahl_text(round(sigma[0], 4))} bis {zahl_text(round(sigma[1], 4))}"
            if isinstance(b, Binomial):
                text += ", also k = {} bis {}".format(*b.grenzen())
            self.sigma_text.setText(text)
        self.wert.setEnabled(an)
        for feld in (self.farbe_markiert, self.schraffur):
            self.form.setRowVisible(feld, an)
        zwischen = b.markiert == "zwischen"
        for attr, wort, noetig in (("von", "a =", b.markiert in ("gleich", "mindestens", "zwischen")),
                                   ("bis", "b =", b.markiert in ("hoechstens", "zwischen"))):
            self.grenzen[attr][0].setText(wort if zwischen or not self.MIT_K else "k =")
            for teil in self.grenzen[attr]:
                teil.setVisible(noetig)


class BinomialFormular(VerteilungFormular):
    MIT_K = True
    MARKIERT = {"nichts": "", "P(X = k)": "gleich", "P(X ≤ k)": "hoechstens", "P(X ≥ k)": "mindestens",
                "P(a ≤ X ≤ b)": "zwischen", **SIGMA_AUSWAHL}

    def __init__(self, d: Diagramm, b: Binomial):
        super().__init__("Binomialverteilung")
        self.d, self.v = d, b
        self.n = Zahl(b.n, minimum=1, maximum=1000, schritt=1, dezimalen=0)
        self.n.valueChanged.connect(lambda w: self._parameter("n", round(w)))
        self.form.addRow("n", self.n)
        self.p = Zahl(b.p, minimum=0, maximum=1, schritt=0.05, dezimalen=4)
        self.p.setToolTip("Trefferwahrscheinlichkeit, z. B. 0,3 oder 1/6")
        self.p.valueChanged.connect(lambda w: self._parameter("p", round(w, 12)))
        self.form.addRow("p", self.p)
        self.kennwerte = hinweis("")
        self.form.addRow("", self.kennwerte)

        self._hervorheben(minimum=0, maximum=1000, schritt=1, dezimalen=0)
        self._im_bild()
        self.farbe(b, "farbe", "Farbe")
        self.farbe_markiert = self.farbe(b, "farbe_markiert", "Bereich")
        self.schraffur = self.schalter(b, "schraffur", "Bereich schraffieren (Schwarz-Weiß-Druck)")
        self.schalter(b, "normalkurve", "Glockenkurve (Normalverteilung) dazu").setToolTip(
            "Dichte der Normalverteilung mit gleichem μ und σ – folgt n und p")

        erweitert = Aufklapper()
        self.zahl(b, "breite", "Balkenbreite", form=erweitert.form, minimum=0.05, maximum=1, schritt=0.1).setToolTip(
            "Bei 1 berühren sich die Balken, und ihre Fläche ist die Wahrscheinlichkeit")
        self._deckkraft(erweitert.form)
        self.farbe(b, "farbe_normalkurve", "Glockenkurve", form=erweitert.form)
        self.schalter(b, "schraffur_umgekehrt", "Schraffur andersherum (\\\\\\ statt ///)", form=erweitert.form)
        beschriftung_feinjustage(self, b, erweitert.form)
        self.aussen.addWidget(erweitert)
        self._zeigen()
        self.ende()

    def _zeigen(self) -> None:
        super()._zeigen()
        b = self.v
        self.kennwerte.setText(f"μ = {zahl_text(round(b.mu, 4))}, σ {'=' if abs(b.sigma - round(b.sigma, 4)) < 1e-9 else '≈'} "
                               f"{zahl_text(round(b.sigma, 4))}")


class NormalFormular(VerteilungFormular):
    MARKIERT = {"nichts": "", "P(X ≤ b)": "hoechstens", "P(X ≥ a)": "mindestens", "P(a ≤ X ≤ b)": "zwischen",
                **SIGMA_AUSWAHL}

    def __init__(self, d: Diagramm, v: Normal):
        super().__init__("Normalverteilung")
        self.d, self.v = d, v
        self.mu_feld = Zahl(v.mu, minimum=-100_000, maximum=100_000, schritt=1, dezimalen=4)
        self.mu_feld.setToolTip("Erwartungswert (Mittelwert): Stelle des Hochpunkts")
        self.mu_feld.valueChanged.connect(lambda w: self._kennwert("mu", w))
        self.form.addRow("μ", self.mu_feld)
        self.sigma_feld = Zahl(v.sigma, minimum=0.01, maximum=10_000, schritt=0.1, dezimalen=4)
        self.sigma_feld.setToolTip("Standardabweichung (nicht die Varianz σ²)")
        self.sigma_feld.valueChanged.connect(lambda w: self._kennwert("sigma", w))
        self.form.addRow("σ", self.sigma_feld)

        self._hervorheben(schritt=0.5, dezimalen=4)
        self._im_bild()
        self.farbe(v, "farbe", "Farbe")
        self.farbe_markiert = self.farbe(v, "farbe_markiert", "Bereich")
        self.schraffur = self.schalter(v, "schraffur", "Bereich schraffieren (Schwarz-Weiß-Druck)")

        erweitert = Aufklapper()
        self.zahl(v, "staerke_pt", "Linienstärke", form=erweitert.form, minimum=0.2, maximum=10, schritt=0.25,
                  einheit="pt")
        self._deckkraft(erweitert.form)
        self.schalter(v, "schraffur_umgekehrt", "Schraffur andersherum (\\\\\\ statt ///)", form=erweitert.form)
        beschriftung_feinjustage(self, v, erweitert.form)
        self.aussen.addWidget(erweitert)
        self._zeigen()
        self.ende()

    def _kennwert(self, attr: str, wert: float) -> None:
        v = self.v
        if not v.markiert or v.sigma_grenzen():  # a und b sind noch nicht in Gebrauch: a und b passend zu μ und σ vorbelegen
            werte = {"mu": v.mu, "sigma": v.sigma, attr: wert}
            v.von = round(werte["mu"] - werte["sigma"], 2)
            v.bis = round(werte["mu"] + werte["sigma"], 2)
            for a, (_, feld) in self.grenzen.items():
                feld.blockSignals(True)
                feld.setValue(getattr(v, a))
                feld.blockSignals(False)
        self._parameter(attr, round(wert, 12))


class SpaeterFormular(Formular):
    def __init__(self, titel: str):
        super().__init__(titel)
        self.form.addRow(hinweis("Dieses Element lässt sich im nächsten Ausbauschritt hier bearbeiten. "
                                 "Es wird angezeigt und beim Speichern erhalten."))
        self.ende()


class TextFormular(Formular):
    LAGEN = {"an Koordinaten (x | y)": "koordinaten", "fest im Bild (mm von links oben)": "papier",
             "über einer Funktion": "funktion"}

    def __init__(self, d: Diagramm, t: Text):
        super().__init__("Text")
        self.d, self.t = d, t
        self.text_feld = QLineEdit(t.text)
        self.text_feld.setPlaceholderText("z. B. beschleunigt oder $v_0$")
        self.text_feld.textEdited.connect(lambda w: self._setze(t, "text", w))
        self.form.addRow("Text", self.text_feld)

        lagen = {k: v for k, v in self.LAGEN.items() if v != "funktion" or d.funktionen}
        self.lage = QComboBox()
        self.lage.addItems(list(lagen))
        self.lage.setCurrentIndex(list(lagen.values()).index(t.lage) if t.lage in lagen.values() else 0)
        self.lage.currentIndexChanged.connect(lambda i: self._lage_wechseln(list(lagen.values())[i]))
        self.form.addRow("Lage", self.lage)

        self.koord = QHBoxLayout()
        self.kx, self.ky = ZahlFeld(t.x), ZahlFeld(t.y)
        for name, feld, attr in (("x", self.kx, "x"), ("y", self.ky, "y")):
            feld.wert_geaendert.connect(lambda w, a=attr: w is not None and self._setze(t, a, w))
            self.koord.addWidget(QLabel(name))
            self.koord.addWidget(feld, 1)
        self.form.addRow("Stelle", self.koord)
        self.papier = QHBoxLayout()
        self.mx = Zahl(t.x, minimum=-50, maximum=500, schritt=1, dezimalen=1, einheit="mm")
        self.my = Zahl(t.y, minimum=-50, maximum=500, schritt=1, dezimalen=1, einheit="mm")
        for name, feld, attr in (("→", self.mx, "x"), ("↓", self.my, "y")):
            feld.valueChanged.connect(lambda w, a=attr: self._setze(t, a, w))
            self.papier.addWidget(QLabel(name))
            self.papier.addWidget(feld, 1)
        self.form.addRow("von links oben", self.papier)
        self.funktion = QComboBox()
        for f in d.funktionen:
            self.funktion.addItem(funktions_text(f), f)
            if f is t.funktion:
                self.funktion.setCurrentIndex(self.funktion.count() - 1)
        self.funktion.currentIndexChanged.connect(lambda i: self._setze(t, "funktion", self.funktion.itemData(i)))
        self.form.addRow("Funktion", self.funktion)
        self.fx = ZahlFeld(t.x)
        self.fx.wert_geaendert.connect(lambda w: w is not None and self._setze(t, "x", w))
        self.form.addRow("bei x =", self.fx)
        self.entlang = self.schalter(t, "entlang", "entlang der Kurve drehen")
        self.zahl(t, "winkel", "Drehung", minimum=-180, maximum=180, schritt=5, dezimalen=1, einheit="°")
        self.farbe(t, "farbe", "Farbe")
        self.auswahl(t, "schrift", "Schrift", {"wie das Diagramm": None, "mit Serifen": "serif",
                                              "ohne Serifen": "sans"})
        beschriftung_feinjustage(self, t, self.form)
        self.form.addRow(hinweis("Formeln mit $…$, z. B. $v_0$ oder $\\Delta s$. „Fest im Bild“ bleibt beim "
                                 "Verschieben des Ausschnitts an seiner Stelle."))
        self._zeilen_zeigen()
        self.ende()

    def _zeilen_zeigen(self) -> None:
        lage = self.t.lage
        self.form.setRowVisible(self.koord, lage == "koordinaten")
        self.form.setRowVisible(self.papier, lage == "papier")
        for w in (self.funktion, self.fx, self.entlang):
            self.form.setRowVisible(w, lage == "funktion")

    def _lage_wechseln(self, lage: str) -> None:
        """Text bleibt beim Wechsel der Lage-Art möglichst an derselben Stelle im Bild."""
        d, t = self.d, self.t
        try:
            x, y = d.text_lage(t)
        except (ValueError, TypeError):
            x, y = (d.x.start + d.x.ende) / 2, (d.y.start + d.y.ende) / 2
        if lage == "papier":
            t.x, t.y = round((x - d.x.start) * d._mm_pro_x(), 1), round((d.y.ende - y) * d._mm_pro_y(), 1)
        else:
            t.x, t.y = round(x, 4), round(y, 4)
        if lage == "funktion" and t.funktion is None and d.funktionen:
            t.funktion = d.funktionen[0]
        t.lage = lage
        for feld, wert in ((self.kx, t.x), (self.ky, t.y), (self.fx, t.x)):
            feld.setText(zahl_oder_pi(wert))
        for feld, wert in ((self.mx, t.x), (self.my, t.y)):
            feld.blockSignals(True)
            feld.setValue(wert)
            feld.blockSignals(False)
        self._zeilen_zeigen()
        self.geaendert.emit()


class BereichFormular(Formular):
    def __init__(self, d: Diagramm, b: Bereich):
        super().__init__("Hilfslinien / Bereich")
        self.auswahl(b, "richtung", "Linien", {"senkrecht (x = …)": "senkrecht", "waagrecht (y = …)": "waagrecht"})
        von = ZahlFeld(b.von)
        von.wert_geaendert.connect(lambda w: w is not None and self._setze(b, "von", w))
        self.form.addRow("bei", von)
        self.optional_zahl(b, "bis", "und bei", "nur eine Linie")
        self.schalter(b, "linien", "Hilfslinien zeichnen")
        self.farbe(b, "farbe", "Farbe")
        deckkraft = Zahl(b.deckkraft * 100, minimum=0, maximum=100, schritt=5, dezimalen=0, einheit="%")
        deckkraft.valueChanged.connect(lambda w: self._setze(b, "deckkraft", w / 100))
        self.form.addRow("Bereich einfärben", deckkraft)
        self.auswahl(b, "linienstil", "Linienart", LINIENARTEN)
        self.zahl(b, "staerke_pt", "Linienstärke", minimum=0.1, maximum=5, schritt=0.1, einheit="pt")
        self.form.addRow(hinweis("Die Linien reichen immer bis zum Bildrand. Deckkraft 0 %: nur die Linien, "
                                 "ohne Farbe dazwischen."))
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
    if isinstance(element, Kreis):
        return KreisFormular(d, element)
    if isinstance(element, Strecke):
        return StreckeFormular(d, element)
    if isinstance(element, Vektor):
        return VektorFormular(d, element)
    if isinstance(element, Flaeche):
        return FlaecheFormular(d, element)
    if isinstance(element, Binomial):
        return BinomialFormular(d, element)
    if isinstance(element, Normal):
        return NormalFormular(d, element)
    if isinstance(element, Text):
        return TextFormular(d, element)
    if isinstance(element, Bereich):
        return BereichFormular(d, element)
    return SpaeterFormular(type(element).__name__)
