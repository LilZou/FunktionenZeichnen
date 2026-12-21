"""Live-Vorschau: zeichnet das Diagramm kurz nach jeder Änderung neu."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

from ..diagramm import RAND_CM, Diagramm

MAX_GROESSE_CM = 150  # größere Diagramme sind fast immer ein Tippfehler (z. B. Schritt 0,01)


def pruefe_groesse(d: Diagramm) -> None:
    for name, achse in (("x", d.x), ("y", d.y)):
        if achse.ende <= achse.start:
            raise ValueError(f"{name}-Achse: „bis“ muss größer sein als „von“")
    b, h = d._breite_cm(), d._hoehe_cm()
    if max(b, h) > MAX_GROESSE_CM:
        raise ValueError(f"Das Diagramm wäre {b:.0f} × {h:.0f} cm groß. "
                         "Schritt größer oder „cm pro Schritt“ kleiner wählen.")
    for achse in (d.x, d.y):
        if achse.subschritt and (achse.ende - achse.start) / achse.subschritt > 2000:
            raise ValueError("Die Unterteilung ist zu fein für diesen Bereich")


class Vorschau(QWidget):
    def __init__(self):
        super().__init__()
        self.diagramm: Diagramm | None = None
        self.bild = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.bild.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.bild.setStyleSheet("background: white; border: 1px solid #ccc;")
        self.meldung = QLabel()
        self.meldung.setWordWrap(True)
        self.meldung.setStyleSheet("color: #c0392b;")
        self.meldung.hide()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.bild, 1)
        layout.addWidget(self.meldung)
        self._pixmap: QPixmap | None = None
        self._timer = QTimer(self, singleShot=True, interval=150)
        self._timer.timeout.connect(self.jetzt_zeichnen)

    def zeichnen(self, d: Diagramm) -> None:
        """Neuzeichnen vormerken (mehrere schnelle Änderungen ergeben nur ein Neuzeichnen)."""
        self.diagramm = d
        self._timer.start()

    def jetzt_zeichnen(self) -> None:
        d = self.diagramm
        if d is None:
            return
        try:
            pruefe_groesse(d)
            # Auflösung so wählen, dass das Bild etwa die doppelte Fenstergröße hat (scharf, aber schnell)
            breite_zoll = (d._breite_cm() + RAND_CM) / 2.54
            hoehe_zoll = (d._hoehe_cm() + RAND_CM) / 2.54
            ziel = 2 * max(self.bild.width(), 200), 2 * max(self.bild.height(), 200)
            dpi = max(40, min(300, ziel[0] / breite_zoll, ziel[1] / hoehe_zoll))
            daten = d.bild_bytes("png", dpi=dpi)
        except Exception as fehler:  # Vorschau soll nie abstürzen, sondern den Fehler zeigen
            self.meldung.setText(f"Vorschau nicht möglich: {fehler}")
            self.meldung.show()
            return
        self.meldung.hide()
        pixmap = QPixmap()
        pixmap.loadFromData(daten, "PNG")
        self._pixmap = pixmap
        self._anpassen()

    def _anpassen(self) -> None:
        if self._pixmap is None or self._pixmap.isNull():
            return
        verhaeltnis = self.devicePixelRatioF()  # für hochauflösende Bildschirme
        skaliert = self._pixmap.scaled(self.bild.size() * verhaeltnis,
                                       Qt.AspectRatioMode.KeepAspectRatio,
                                       Qt.TransformationMode.SmoothTransformation)
        skaliert.setDevicePixelRatio(verhaeltnis)
        self.bild.setPixmap(skaliert)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._anpassen()
        self._timer.start()  # nach Größenänderung in passender Auflösung neu zeichnen
