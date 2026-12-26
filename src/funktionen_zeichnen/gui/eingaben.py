"""Eingabefelder mit deutscher Zahlenschreibweise."""

from __future__ import annotations

import math
import re

from PySide6.QtCore import QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QSplitter,
    QSplitterHandle,
    QColorDialog,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..term import zahl_einlesen

# Nur ein roter Rahmen: Hintergrund und Schrift bleiben wie im System eingestellt,
# damit der Text auch im dunklen Windows-Design lesbar bleibt.
FEHLER_STIL = "border: 2px solid #e5534b; border-radius: 3px; padding: 1px;"


def fehler_textstil() -> str:
    """Rote Schrift für Fehlermeldungen – im dunklen Design heller, damit sie gut lesbar ist."""
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    dunkel = app is not None and app.palette().window().color().lightness() < 128
    return "color: #ff8a80;" if dunkel else "color: #c0392b;"


def zahl_anzeigen(wert: float, dezimalen: int = 4) -> str:
    text = f"{wert:.{dezimalen}f}"
    if "." in text:  # nur Nachkommanullen weg – sonst würde aus 10 eine 1
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text.replace(".", ",")


def pi_kurz(wert: float) -> str | None:
    """Vielfaches von π als kurzer Text fürs Eingabefeld: 3π/2, π, −π/4; sonst None."""
    from fractions import Fraction
    q = wert / math.pi
    bruch = Fraction(q).limit_denominator(24)
    if abs(float(bruch) - q) > 1e-9:
        return None
    if bruch == 0:
        return "0"
    p, n = bruch.numerator, bruch.denominator
    zaehler = "π" if abs(p) == 1 else f"{abs(p)}π"
    return ("-" if p < 0 else "") + (zaehler if n == 1 else f"{zaehler}/{n}")


def zahl_aus_text(text: str) -> float:
    """„1,5“, „-2“, „pi/2“, „3π/2“, „sqrt(2)“ → Zahl (ValueError, wenn nicht lesbar)."""
    return zahl_einlesen(text.replace("π", "pi"))


class Zahl(QDoubleSpinBox):
    """Zahlenfeld mit Pfeilen und Dezimalkomma; nimmt auch „pi/2“ an.

    Intern mit 12 Nachkommastellen (sonst würde π/2 auf 1,571 gerundet),
    angezeigt mit `dezimalen` Stellen – oder als Vielfaches von π, wenn `pi_anzeige` an ist.
    """

    def __init__(self, wert: float, minimum: float = -1e6, maximum: float = 1e6,
                 schritt: float = 1.0, dezimalen: int = 3, einheit: str = "", pi_anzeige: bool = False):
        super().__init__()
        self.anzeige_dezimalen = dezimalen
        self.pi_anzeige = pi_anzeige
        self.setDecimals(12)
        self.setRange(minimum, maximum)
        self.setSingleStep(schritt)
        if einheit:
            self.setSuffix(f" {einheit}")
        self.setValue(wert)
        self.setAccelerated(True)

    def textFromValue(self, wert: float) -> str:  # noqa: N802 (Qt-Name)
        if self.pi_anzeige:
            text = pi_kurz(wert)
            if text is not None:
                return text
        return zahl_anzeigen(wert, self.anzeige_dezimalen)

    def valueFromText(self, text: str) -> float:  # noqa: N802
        try:
            return zahl_aus_text(text.removesuffix(self.suffix()).strip())
        except ValueError:
            return self.value()

    def validate(self, text, pos):  # Komma, Punkt und Ausdrücke wie „pi/2“ erlauben
        from PySide6.QtGui import QValidator
        roh = text.removesuffix(self.suffix()).strip()
        if not roh or roh in ("-", ",", "."):
            return QValidator.State.Intermediate, text, pos
        if not re.fullmatch(r"[0-9a-zA-Zπ+\-*/^().,\s]*", roh):
            return QValidator.State.Invalid, text, pos
        try:
            wert = zahl_aus_text(roh)
        except ValueError:
            return QValidator.State.Intermediate, text, pos  # vielleicht noch nicht fertig getippt
        if not self.minimum() <= wert <= self.maximum():
            return QValidator.State.Intermediate, text, pos
        return QValidator.State.Acceptable, text, pos

    def pi_modus(self, an: bool) -> None:
        self.pi_anzeige = an
        self.setSingleStep(math.pi / 2 if an else 1.0)
        self.lineEdit().setText(self.textFromValue(self.value()))


RUNDE_SCHRITTE = sorted({round(m * 10.0 ** e, 6) for e in range(-3, 5) for m in (1, 2, 2.5, 5)})
PI_SCHRITTE = [m * math.pi for m in (1 / 12, 1 / 8, 1 / 6, 1 / 4, 1 / 3, 1 / 2, 1, 2, 4, 5, 10, 20, 50)]


class SchrittZahl(Zahl):
    """Für Schrittweiten: die Pfeile springen durch runde Werte (… 0,5 · 1 · 2 · 2,5 · 5 · 10 …),
    im π-Modus durch Vielfache von π (… π/4 · π/3 · π/2 · π · 2π …).

    Eintippen lässt sich jeder Wert. Mit `null_erlaubt` ist 0 der kleinste Wert (z. B. „keine“).
    """

    def __init__(self, wert: float, null_erlaubt: bool = False, einheit: str = "", pi_anzeige: bool = False):
        self.null_erlaubt = null_erlaubt
        self.werte = self._liste(pi_anzeige)
        super().__init__(wert, minimum=0.0 if null_erlaubt else 0.0001, maximum=RUNDE_SCHRITTE[-1],
                         einheit=einheit, pi_anzeige=pi_anzeige)

    def _liste(self, pi: bool) -> list[float]:
        return ([0.0] if self.null_erlaubt else []) + (PI_SCHRITTE if pi else RUNDE_SCHRITTE)

    def pi_modus(self, an: bool) -> None:
        self.werte = self._liste(an)
        self.pi_anzeige = an
        self.lineEdit().setText(self.textFromValue(self.value()))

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


def zahl_oder_pi(wert: float | None) -> str:
    """Anzeige im Eingabefeld: Vielfache von π als „3π/2“, sonst Dezimalzahl mit Komma."""
    if wert is None:
        return ""
    return (pi_kurz(wert) if wert else None) or zahl_anzeigen(wert, 6)


class ZahlFeld(QLineEdit):
    """Freies Zahlenfeld: „1,5“, „pi/2“, „sqrt(2)“; leer = keine Angabe (None)."""

    wert_geaendert = Signal(object)

    def __init__(self, wert: float | None, leer_text: str = ""):
        super().__init__(zahl_oder_pi(wert))
        self.setPlaceholderText(leer_text)
        self.textEdited.connect(self._pruefen)

    def wert(self) -> float | None:
        text = self.text().strip()
        return None if not text else zahl_aus_text(text)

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


class _Griff(QSplitterHandle):
    """Trennleiste mit sichtbarem Griff (Windows zeichnet von sich aus keinen)."""

    def paintEvent(self, event):  # noqa: N802
        from PySide6.QtGui import QPainter
        maler = QPainter(self)
        maler.setRenderHint(QPainter.RenderHint.Antialiasing)
        maler.setPen(Qt.PenStyle.NoPen)
        farbe = self.palette().color(QPalette.ColorRole.Mid)
        if self.underMouse():
            farbe = self.palette().color(QPalette.ColorRole.Highlight)
        maler.setBrush(farbe)
        r = self.rect()
        if self.orientation() == Qt.Orientation.Vertical:  # waagrechte Leiste zwischen oben und unten
            maler.drawRoundedRect(r.center().x() - 24, r.center().y() - 2, 48, 4, 2, 2)
        else:
            maler.drawRoundedRect(r.center().x() - 2, r.center().y() - 24, 4, 48, 2, 2)

    def mouseDoubleClickEvent(self, event):  # noqa: N802
        self.splitter().griff_doppelklick.emit()

    def enterEvent(self, event):  # noqa: N802
        self.update()

    def leaveEvent(self, event):  # noqa: N802
        self.update()


class GriffSplitter(QSplitter):
    """QSplitter mit gut sichtbarem Griff; Bereiche lassen sich nicht ganz wegschieben."""

    griff_doppelklick = Signal()

    def __init__(self, richtung=Qt.Orientation.Horizontal, parent=None):
        super().__init__(richtung, parent)
        self.setHandleWidth(12)
        self.setChildrenCollapsible(False)  # sonst verschwindet z. B. die linke Seite ohne Spur

    def createHandle(self):  # noqa: N802
        griff = _Griff(self.orientation(), self)
        griff.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        return griff


class UmbruchLayout(QLayout):
    """Reiht Knöpfe nebeneinander; was nicht mehr passt, rutscht in die nächste Zeile."""

    def __init__(self, parent=None, abstand: int = 4):
        super().__init__(parent)
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(abstand)
        self._teile = []

    def addItem(self, item):  # noqa: N802
        self._teile.append(item)

    def count(self):
        return len(self._teile)

    def itemAt(self, i):  # noqa: N802
        return self._teile[i] if 0 <= i < len(self._teile) else None

    def takeAt(self, i):  # noqa: N802
        return self._teile.pop(i) if 0 <= i < len(self._teile) else None

    def expandingDirections(self):  # noqa: N802
        return Qt.Orientation.Horizontal

    def hasHeightForWidth(self):  # noqa: N802
        return True

    def heightForWidth(self, breite):  # noqa: N802
        return self._anordnen(QRect(0, 0, breite, 0), False)

    def setGeometry(self, rechteck):  # noqa: N802
        super().setGeometry(rechteck)
        self._anordnen(rechteck, True)

    def minimumSize(self):  # noqa: N802
        groessen = [t.minimumSize() for t in self._teile]
        return QSize(max((g.width() for g in groessen), default=0), max((g.height() for g in groessen), default=0))

    def sizeHint(self):  # noqa: N802
        groessen = [t.sizeHint() for t in self._teile]
        return QSize(sum(g.width() for g in groessen) + self.spacing() * max(len(groessen) - 1, 0),
                     max((g.height() for g in groessen), default=0))

    def _anordnen(self, r: QRect, setzen: bool) -> int:
        x, y, zeilenhoehe = r.x(), r.y(), 0
        for teil in self._teile:
            g = teil.sizeHint()
            if x > r.x() and x + g.width() > r.x() + r.width():
                x, y, zeilenhoehe = r.x(), y + zeilenhoehe + self.spacing(), 0
            if setzen:
                teil.setGeometry(QRect(QPoint(x, y), g))
            x += g.width() + self.spacing()
            zeilenhoehe = max(zeilenhoehe, g.height())
        return y + zeilenhoehe - r.y()
