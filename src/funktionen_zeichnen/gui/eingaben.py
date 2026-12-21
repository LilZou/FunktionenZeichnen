"""Eingabefelder mit deutscher Zahlenschreibweise."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..term import zahl_einlesen

FEHLER_STIL = "border: 1px solid #c0392b; background: #fdecea;"


def zahl_anzeigen(wert: float, dezimalen: int = 4) -> str:
    text = f"{wert:.{dezimalen}f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text.replace(".", ",")


class Zahl(QDoubleSpinBox):
    """Zahlenfeld mit Pfeilen, Dezimalkomma und ohne überflüssige Nullen."""

    def __init__(self, wert: float, minimum: float = -1e6, maximum: float = 1e6,
                 schritt: float = 1.0, dezimalen: int = 3, einheit: str = ""):
        super().__init__()
        self.setDecimals(dezimalen)
        self.setRange(minimum, maximum)
        self.setSingleStep(schritt)
        if einheit:
            self.setSuffix(f" {einheit}")
        self.setValue(wert)
        self.setAccelerated(True)

    def textFromValue(self, wert: float) -> str:  # noqa: N802 (Qt-Name)
        return zahl_anzeigen(wert, self.decimals())

    def valueFromText(self, text: str) -> float:  # noqa: N802
        text = text.removesuffix(self.suffix()).strip().replace(",", ".")
        try:
            return float(text)
        except ValueError:
            return self.value()

    def validate(self, text, pos):  # Komma und Punkt erlauben
        from PySide6.QtGui import QValidator
        roh = text.removesuffix(self.suffix()).strip().replace(",", ".")
        if roh in ("", "-", ".", "-."):
            return QValidator.State.Intermediate, text, pos
        try:
            float(roh)
            return QValidator.State.Acceptable, text, pos
        except ValueError:
            return QValidator.State.Invalid, text, pos


RUNDE_SCHRITTE = sorted({round(m * 10.0 ** e, 6) for e in range(-3, 5) for m in (1, 2, 2.5, 5)})


class SchrittZahl(Zahl):
    """Für Schrittweiten: die Pfeile springen durch runde Werte (… 0,5 · 1 · 2 · 2,5 · 5 · 10 …).

    Eintippen lässt sich jeder Wert. Mit `null_erlaubt` ist 0 der kleinste Wert (z. B. „keine“).
    """

    def __init__(self, wert: float, null_erlaubt: bool = False, einheit: str = ""):
        self.werte = ([0.0] if null_erlaubt else []) + RUNDE_SCHRITTE
        super().__init__(wert, minimum=self.werte[0], maximum=self.werte[-1], einheit=einheit)

    def stepBy(self, schritte: int) -> None:  # noqa: N802 (Qt-Name)
        aktuell = self.value()
        if schritte > 0:
            groessere = [w for w in self.werte if w > aktuell + 1e-9]
            ziel = groessere[min(schritte, len(groessere)) - 1] if groessere else aktuell
        else:
            kleinere = [w for w in self.werte if w < aktuell - 1e-9]
            ziel = kleinere[max(-min(-schritte, len(kleinere)), -len(kleinere))] if kleinere else aktuell
        self.setValue(ziel)

    def stepEnabled(self):  # noqa: N802
        from PySide6.QtWidgets import QAbstractSpinBox
        return QAbstractSpinBox.StepEnabledFlag.StepUpEnabled | QAbstractSpinBox.StepEnabledFlag.StepDownEnabled


class ZahlFeld(QLineEdit):
    """Freies Zahlenfeld: „1,5“, „pi/2“, „sqrt(2)“; leer = keine Angabe (None)."""

    wert_geaendert = Signal(object)

    def __init__(self, wert: float | None, leer_text: str = ""):
        super().__init__("" if wert is None else zahl_anzeigen(wert, 6))
        self.setPlaceholderText(leer_text)
        self.textEdited.connect(self._pruefen)

    def wert(self) -> float | None:
        text = self.text().strip()
        return None if not text else zahl_einlesen(text)

    def _pruefen(self) -> None:
        try:
            wert = self.wert()
        except ValueError as fehler:
            self.setStyleSheet(FEHLER_STIL)
            self.setToolTip(str(fehler))
            return
        self.setStyleSheet("")
        self.setToolTip("")
        self.wert_geaendert.emit(wert)


class FarbKnopf(QPushButton):
    farbe_geaendert = Signal(str)

    def __init__(self, farbe: str):
        super().__init__()
        self.setFixedWidth(60)
        self._setze(farbe)
        self.clicked.connect(self._waehlen)

    def _setze(self, farbe: str) -> None:
        self.farbe = QColor(farbe).name()
        # Selektor nur für den Knopf selbst – sonst erbt der Farbdialog die Hintergrundfarbe
        self.setStyleSheet(f"FarbKnopf {{ background: {self.farbe}; border: 1px solid #555; min-height: 20px; }}")

    def _waehlen(self) -> None:
        neu = QColorDialog.getColor(QColor(self.farbe), self.window(), "Farbe wählen")
        if neu.isValid():
            self._setze(neu.name())
            self.farbe_geaendert.emit(self.farbe)


class Aufklapper(QWidget):
    """„▸ Erweitert“: blendet seltene Einstellungen ein und aus."""

    def __init__(self, titel: str = "Erweitert"):
        super().__init__()
        self.knopf = QToolButton(text=titel, checkable=True)
        self.knopf.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.knopf.setArrowType(Qt.ArrowType.RightArrow)
        self.knopf.setStyleSheet("QToolButton { border: none; font-weight: bold; }")
        self.inhalt = QWidget()
        self.form = QFormLayout(self.inhalt)
        self.form.setContentsMargins(12, 0, 0, 0)
        self.inhalt.setVisible(False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 6, 0, 0)
        layout.addWidget(self.knopf)
        layout.addWidget(self.inhalt)
        self.knopf.toggled.connect(self._umschalten)

    def _umschalten(self, offen: bool) -> None:
        self.knopf.setArrowType(Qt.ArrowType.DownArrow if offen else Qt.ArrowType.RightArrow)
        self.inhalt.setVisible(offen)


def hinweis(text: str) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setStyleSheet("color: #666; font-size: 9pt;")
    return label
