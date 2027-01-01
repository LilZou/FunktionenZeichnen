"""Helle oder dunkle Oberfläche: Voreinstellung vom System, umschaltbar mit dem Schalter ☀/☾.

Diese Datei gibt es gleich auch in „Schülerfotos“ – Änderungen bitte in beiden Programmen machen.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, QRectF, QSettings, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import QAbstractButton, QApplication, QSizePolicy, QWidget

SCHLUESSEL = "oberflaeche"  # „hell“, „dunkel“ oder nicht gesetzt (wie das System)


def ist_dunkel() -> bool:
    app = QApplication.instance()
    return app is not None and app.palette().color(QPalette.ColorRole.Window).lightness() < 128


def _palette(dunkel: bool) -> QPalette:
    """Ersatz, falls das System den Wechsel der Farben nicht selbst beherrscht."""
    rolle, gruppe = QPalette.ColorRole, QPalette.ColorGroup
    p = QPalette(QColor("#32353a" if dunkel else "#f0f0f0"), QColor("#26282c" if dunkel else "#f5f5f5"))
    text = QColor("#eceef1" if dunkel else "#1d1f22")
    grau = QColor("#8a9099" if dunkel else "#8c8c8c")
    p.setColor(rolle.Base, QColor("#1d1f22" if dunkel else "#ffffff"))
    p.setColor(rolle.AlternateBase, QColor("#26282c" if dunkel else "#f5f5f5"))
    p.setColor(rolle.ToolTipBase, QColor("#32353a" if dunkel else "#ffffff"))
    for r in (rolle.WindowText, rolle.Text, rolle.ButtonText, rolle.ToolTipText):
        p.setColor(r, text)
        p.setColor(gruppe.Disabled, r, grau)
    p.setColor(rolle.PlaceholderText, grau)
    p.setColor(rolle.Highlight, QColor("#3d8fd1" if dunkel else "#2f7ebc"))
    p.setColor(rolle.HighlightedText, QColor("#ffffff"))
    p.setColor(rolle.Link, QColor("#6cb2f0" if dunkel else "#1f66a8"))
    return p


def anwenden(einstellungen: QSettings) -> None:
    """Gespeicherte Wahl einstellen; ohne Wahl gilt das System."""
    wahl = einstellungen.value(SCHLUESSEL, "")
    if wahl in ("hell", "dunkel"):
        setzen(wahl == "dunkel")


def setzen(dunkel: bool) -> None:
    app = QApplication.instance()
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark if dunkel else Qt.ColorScheme.Light)
    app.setPalette(QPalette())  # eigene Farben vom letzten Mal weg, dann gelten die des Systems
    if ist_dunkel() != dunkel:
        app.setPalette(_palette(dunkel))


def stile_auffrischen(fenster: QWidget) -> None:
    """Teile mit eigenem Stil behalten sonst nach dem Wechsel die alte Schriftfarbe."""
    for teil in [fenster, *fenster.findChildren(QWidget)]:
        if stil := teil.styleSheet():
            teil.setStyleSheet("")
            teil.setStyleSheet(stil)


class Schalter(QAbstractButton):
    """Kleiner Schiebeschalter mit Sonne und Mond, wie in den Web-Apps."""

    def __init__(self, einstellungen: QSettings, parent=None):
        super().__init__(parent)
        self.einstellungen = einstellungen
        self.setCheckable(True)
        self.setAccessibleName("Dunkle Oberfläche")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._abgleichen()
        self.clicked.connect(self._umschalten)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(52, 28)

    def _abgleichen(self) -> None:
        self.setChecked(ist_dunkel())
        self.setToolTip(f"Oberfläche auf {'hell' if self.isChecked() else 'dunkel'} umschalten")

    def _umschalten(self, dunkel: bool) -> None:
        self.einstellungen.setValue(SCHLUESSEL, "dunkel" if dunkel else "hell")
        setzen(dunkel)
        self._abgleichen()

    def changeEvent(self, event) -> None:  # noqa: N802 – auch wenn das System umschaltet
        super().changeEvent(event)
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange):
            self._abgleichen()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        dunkel, pal = self.isChecked(), self.palette()
        rahmen = pal.color(QPalette.ColorRole.Highlight if self.hasFocus() or self.underMouse()
                           else QPalette.ColorRole.PlaceholderText)
        p.setPen(QPen(rahmen, 1.2))
        p.setBrush(pal.color(QPalette.ColorRole.Base))
        p.drawRoundedRect(QRectF(1, 1, 50, 26), 13, 13)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#c9d6ee" if dunkel else "#ffd257"))
        p.drawEllipse(QRectF(27 if dunkel else 3, 3, 22, 22))
        leise = pal.color(QPalette.ColorRole.PlaceholderText)
        # Sonne
        farbe = leise if dunkel else QColor("#5a3d00")
        p.setBrush(farbe)
        p.drawEllipse(QPointF(14, 14), 3.2, 3.2)
        p.setPen(QPen(farbe, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for i in range(8):
            p.save()
            p.translate(14, 14)
            p.rotate(45 * i)
            p.drawLine(QPointF(5.2, 0), QPointF(6.9, 0))
            p.restore()
        # Mond: Kreis, aus dem ein zweiter Kreis ausgeschnitten ist
        voll, weg = QPainterPath(), QPainterPath()
        voll.addEllipse(QPointF(38, 14), 6.2, 6.2)
        weg.addEllipse(QPointF(41, 11.4), 5.2, 5.2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#1b2433") if dunkel else leise)
        p.drawPath(voll.subtracted(weg))

    def enterEvent(self, event) -> None:  # noqa: N802
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        super().leaveEvent(event)
        self.update()
