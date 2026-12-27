"""Live-Vorschau: zeichnet das Diagramm kurz nach jeder Änderung neu.

Mausrad: zoomen (um die Mausposition) · Ziehen mit der linken Maustaste: verschieben.
Beim Zoomen werden die Schrittweiten mit angepasst, damit das Gitter etwa gleich dicht bleibt, und die
Kästchengröße (cm pro Schritt), damit das Bild gleich groß bleibt – sonst würden Schrift und Linien im
Verhältnis zum Bild mal größer und mal kleiner.
Bei fester Kästchengröße (Diagramm.kaestchen_cm) springt der Zoom stattdessen von einer runden Schrittweite
zur nächsten (1 · 2 · 5 · 10 …): So bleiben Anzahl und Größe der Kästchen und damit auch das Bild gleich.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QToolButton, QVBoxLayout, QWidget

from ..autofokus import unterteilung_angleichen
from ..diagramm import RAND_CM, Diagramm
from .eingaben import PI_SCHRITTE, RUNDE_SCHRITTE

MAX_GROESSE_CM = 150  # größere Diagramme sind fast immer ein Tippfehler (z. B. Schritt 0,01)
VOLLES_BILD_CM = 11.5  # so groß (mit Rand) füllt ein Bild die Vorschau; kleinere erscheinen auch kleiner
ZOOM_PRO_RASTE = 1.2
ZOOM_STUFEN = [round(m * 10.0 ** e, 6) for e in range(-3, 5) for m in (1, 2, 5)]  # bei fester Kästchengröße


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


def runder_schritt(wunsch: float, pi: bool = False) -> float:
    """Der runde Schrittwert (… 1 · 2 · 2,5 · 5 · 10 …), der `wunsch` am nächsten kommt –
    bei einer π-Achse ein passendes Vielfaches von π (… π/4 · π/2 · π · 2π …)."""
    return min(PI_SCHRITTE if pi else RUNDE_SCHRITTE, key=lambda s: abs(math.log(s / wunsch)))


def _feinster(achse) -> float:
    return achse.subschritt or achse.schritt


def nicht_unter_null(d: Diagramm) -> bool:
    """Wahrscheinlichkeiten sind nie negativ: Mit einer Verteilung schiebt und zoomt die Maus nicht unter
    die x-Achse (über die Felder „von/bis“ geht es weiterhin)."""
    return any(v.sichtbar for v in d.verteilungen)


def _einrasten(wert: float, raster: float, runden=round) -> float:
    return round(runden(wert / raster - 1e-9 if runden is math.ceil else wert / raster + 1e-9) * raster, 10)


class Vorschau(QWidget):
    bereich_geaendert = Signal()  # nach Zoomen oder Verschieben mit der Maus
    hinweis_knopf = Signal()      # Knopf in der Hinweisleiste (z. B. „Bereich anpassen“)
    hinweis_weg = Signal()        # Hinweisleiste mit × geschlossen

    def __init__(self):
        super().__init__()
        self.diagramm: Diagramm | None = None
        self.bild = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.bild.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.bild.setStyleSheet("background: white; border: 1px solid #ccc;")
        self.bild.setMouseTracking(True)
        self.bild.setCursor(Qt.CursorShape.OpenHandCursor)
        self.bild.installEventFilter(self)
        self.hilfe = QLabel("Mausrad: zoomen · Ziehen: verschieben · Strg+Z: rückgängig")
        self.hilfe.setStyleSheet("color: #888; font-size: 9pt;")
        self.meldung = QLabel()
        self.meldung.setWordWrap(True)
        self.meldung.setStyleSheet("color: #c0392b;")
        self.meldung.hide()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.bild, 1)
        layout.addWidget(self._hinweisleiste())
        layout.addWidget(self.meldung)
        layout.addWidget(self.hilfe)
        self._pixmap: QPixmap | None = None
        self._lage = (0.0, 0.0, 1.0, 1.0)  # Zeichenbereich im Bild (Anteile)
        self._bereich = (0.0, 1.0, 0.0, 1.0)  # x/y-Bereich, als das Bild gezeichnet wurde
        self._ziehen: tuple | None = None
        self._zoom_basis: dict | None = None
        self._stufen_rest = 0.0  # noch nicht verbrauchte Drehung des Mausrads (Zoom in Stufen)
        self._massstab: dict | None = None  # Kästchen- und Bildgröße vor dem Zoomen
        self._timer = QTimer(self, singleShot=True, interval=150)
        self._timer.timeout.connect(self.jetzt_zeichnen)

    # ------------------------------------------------------------------ Hinweisleiste

    def _hinweisleiste(self) -> QFrame:
        self.leiste = QFrame()
        self.leiste.setObjectName("hinweisleiste")
        self.leiste.setStyleSheet("#hinweisleiste { border: 1px solid #d4a017; border-radius: 4px; }")
        zeile = QHBoxLayout(self.leiste)
        zeile.setContentsMargins(8, 3, 3, 3)
        self.leiste_text = QLabel()
        self.leiste_text.setWordWrap(True)
        self.leiste_knopf = QPushButton()
        self.leiste_knopf.clicked.connect(self.hinweis_knopf)
        schliessen = QToolButton(text="×")
        schliessen.setAutoRaise(True)
        schliessen.setToolTip("Hinweis ausblenden")
        schliessen.clicked.connect(lambda: (self.leiste.hide(), self.hinweis_weg.emit()))
        zeile.addWidget(self.leiste_text, 1)
        zeile.addWidget(self.leiste_knopf)
        zeile.addWidget(schliessen)
        self.leiste.hide()
        return self.leiste

    def hinweis(self, text: str | None, knopf: str | None = None) -> None:
        """Hinweis unter der Vorschau zeigen (None: ausblenden)."""
        if not text:
            self.leiste.hide()
            return
        self.leiste_text.setText(text)
        self.leiste_knopf.setText(knopf or "")
        self.leiste_knopf.setVisible(bool(knopf))
        self.leiste.show()

    # ------------------------------------------------------------------ Zeichnen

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
            daten, lage = d.bild_mit_lage("png", dpi=dpi)
        except Exception as fehler:  # Vorschau soll nie abstürzen, sondern den Fehler zeigen
            self.meldung.setText(f"Vorschau nicht möglich: {fehler}")
            self.meldung.show()
            return
        self.meldung.hide()
        pixmap = QPixmap()
        pixmap.loadFromData(daten, "PNG")
        self._pixmap = pixmap
        self._lage = lage
        self._breite_cm = d._breite_cm() / lage[2]  # Breite des ganzen Bildes auf dem Papier
        self._bereich = (d.x.start, d.x.ende, d.y.start, d.y.ende)
        self._anpassen()

    def _anpassen(self) -> None:
        if self._pixmap is None or self._pixmap.isNull():
            return
        verhaeltnis = self.devicePixelRatioF()  # für hochauflösende Bildschirme
        # Kleine Bilder nicht auf Fenstergröße aufblasen: Sonst sähe es nach „einpassen“ so aus,
        # als wäre die Schrift gewachsen, dabei ist nur das Bild kleiner geworden
        pixel_pro_cm = min(self.bild.width(), self.bild.height()) / VOLLES_BILD_CM
        b = max(1, round(self._breite_cm * pixel_pro_cm))
        h = max(1, round(b * self._pixmap.height() / self._pixmap.width()))
        platz = self.bild.size().boundedTo(QSize(b, h))
        skaliert = self._pixmap.scaled(platz * verhaeltnis,
                                       Qt.AspectRatioMode.KeepAspectRatio,
                                       Qt.TransformationMode.SmoothTransformation)
        skaliert.setDevicePixelRatio(verhaeltnis)
        self.bild.setPixmap(skaliert)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._anpassen()
        self._timer.start()  # nach Größenänderung in passender Auflösung neu zeichnen

    # ------------------------------------------------------------------ Maus → Koordinaten

    def _zeichenbereich_pixel(self) -> tuple[float, float, float, float] | None:
        """Lage des Zeichenbereichs im Vorschaufenster: links, oben, Breite, Höhe (Pixel)."""
        pixmap = self.bild.pixmap()
        if pixmap is None or pixmap.isNull():
            return None
        b = pixmap.width() / pixmap.devicePixelRatio()
        h = pixmap.height() / pixmap.devicePixelRatio()
        x0 = (self.bild.width() - b) / 2
        y0 = (self.bild.height() - h) / 2
        links, oben, breite, hoehe = self._lage
        return x0 + links * b, y0 + oben * h, breite * b, hoehe * h

    def koordinaten(self, pos: QPointF) -> tuple[float, float] | None:
        """Mausposition → (x, y) im Koordinatensystem, so wie es gerade angezeigt wird."""
        rahmen = self._zeichenbereich_pixel()
        if rahmen is None:
            return None
        links, oben, breite, hoehe = rahmen
        xs, xe, ys, ye = self._bereich
        return (xs + (pos.x() - links) / breite * (xe - xs),
                ye - (pos.y() - oben) / hoehe * (ye - ys))

    # ------------------------------------------------------------------ Zoomen und Verschieben

    def zoomen(self, faktor: float, mitte: tuple[float, float] | None = None) -> None:
        """faktor < 1: hineinzoomen. Schrittweiten werden so angepasst, dass das Gitter etwa gleich dicht bleibt."""
        d = self.diagramm
        if d is None:
            return
        if d.kaestchen_cm:
            self._stufen_rest += math.log(faktor) / math.log(ZOOM_PRO_RASTE)
            stufen = int(self._stufen_rest + math.copysign(1e-6, self._stufen_rest))
            self._stufen_rest -= stufen
            for _ in range(abs(stufen)):
                self._zoom_stufe(1 if stufen > 0 else -1, mitte)
            return
        massstab = self._massstab_merken()
        if self._zoom_basis is None or self._zoom_basis["ausgabe"] != self._bereich_jetzt():
            # neue Zoom-Folge: ungerundeten Bereich und Gitterdichte merken
            self._zoom_basis = {
                "roh": {a: [achse.start, achse.ende] for a, achse in (("x", d.x), ("y", d.y))},
                "anzahl": massstab["anzahl"],
                "verhaeltnis": {a: ((achse.subschritt or 0) / achse.schritt,
                                    (achse.beschriftung_schritt or 0) / achse.schritt)
                                for a, achse in (("x", d.x), ("y", d.y))},
            }
        basis = self._zoom_basis
        if mitte is None:
            mitte = ((d.x.start + d.x.ende) / 2, (d.y.start + d.y.ende) / 2)
        for a, achse, m in (("x", d.x, mitte[0]), ("y", d.y, mitte[1])):
            start, ende = basis["roh"][a]
            start, ende = m - (m - start) * faktor, m + (ende - m) * faktor
            if a == "y" and start < 0 <= achse.start and nicht_unter_null(d):
                start, ende = 0.0, ende - start
            basis["roh"][a] = [start, ende]
            pi = achse.pi_einheit
            schritt = runder_schritt((ende - start) / basis["anzahl"][a], pi)
            sub, zahlen = basis["verhaeltnis"][a]
            achse.schritt = schritt
            achse.subschritt = runder_schritt(schritt * sub, pi) if sub else None
            achse.beschriftung_schritt = runder_schritt(schritt * zahlen, pi) if zahlen else None
        # Untergitter quadratisch halten (gleich viele Unterteilungen auf beiden Achsen)
        sub_x = basis["verhaeltnis"]["x"][0]
        unterteilung_angleichen(d, round(1 / sub_x) if sub_x else None)
        for a, achse in (("x", d.x), ("y", d.y)):
            start, ende = basis["roh"][a]
            raster = _feinster(achse)
            achse.start = _einrasten(start, raster, math.floor)
            achse.ende = _einrasten(ende, raster, math.ceil)
        basis["ausgabe"] = self._bereich_jetzt()
        # Kästchen so groß wählen, dass das Bild wieder in die Größe vor dem Zoomen passt
        d.x.cm_pro_schritt, d.y.cm_pro_schritt = cx, cy = massstab["vorher"]
        faktor = min(massstab["groesse"][0] / d._breite_cm(), massstab["groesse"][1] / d._hoehe_cm())
        d.x.cm_pro_schritt, d.y.cm_pro_schritt = round(cx * faktor, 4), round(cy * faktor, 4)
        massstab["cm"], massstab["stand"] = self._cm(d), self._stand(d)
        self.bereich_geaendert.emit()

    def _zoom_stufe(self, richtung: int, mitte: tuple[float, float] | None) -> None:
        """Nächste runde Schrittweite (+1: herauszoomen); Anzahl und Größe der Kästchen bleiben gleich."""
        d = self.diagramm
        neu = []
        for achse in (d.x, d.y):
            stufen = PI_SCHRITTE if achse.pi_einheit else ZOOM_STUFEN
            weitere = [s for s in stufen if (s > achse.schritt * 1.001 if richtung > 0 else s < achse.schritt * 0.999)]
            if not weitere:
                return
            neu.append(weitere[0] if richtung > 0 else weitere[-1])
        for i, (achse, schritt) in enumerate(zip((d.x, d.y), neu)):
            verhaeltnis = schritt / achse.schritt
            m = mitte[i] if mitte else (achse.start + achse.ende) / 2
            breite = (achse.ende - achse.start) * verhaeltnis
            achse.schritt = schritt
            if achse.subschritt:
                achse.subschritt = round(achse.subschritt * verhaeltnis, 12)
            if achse.beschriftung_schritt:
                achse.beschriftung_schritt = round(achse.beschriftung_schritt * verhaeltnis, 12)
            unten = _einrasten(m - (m - achse.start) * verhaeltnis, _feinster(achse))
            if achse is d.y and unten < 0 <= achse.start and nicht_unter_null(d):
                unten = 0.0
            achse.start = unten
            achse.ende = round(achse.start + breite, 10)
        self.bereich_geaendert.emit()

    @staticmethod
    def _cm(d: Diagramm) -> tuple:
        return d.x.cm_pro_schritt, d.y.cm_pro_schritt

    @staticmethod
    def _stand(d: Diagramm) -> tuple:
        return tuple(round(w, 6) for w in (d.x.schritt, d.y.schritt, d._breite_cm(), d._hoehe_cm()))

    def _massstab_merken(self) -> dict:
        d, m = self.diagramm, self._massstab
        if m is None or m["cm"] != self._cm(d):  # erstes Zoomen oder Kästchengröße von Hand geändert
            m = self._massstab = {"vorher": self._cm(d), "cm": self._cm(d), "stand": None}
        if m["stand"] != self._stand(d):  # Bereich oder Schritte inzwischen von Hand geändert
            m["stand"] = self._stand(d)
            m["groesse"] = d._breite_cm(), d._hoehe_cm()
            m["anzahl"] = {a: (achse.ende - achse.start) / achse.schritt for a, achse in (("x", d.x), ("y", d.y))}
        return m

    def massstab_vergessen(self) -> None:  # anderes Diagramm
        self._massstab = self._zoom_basis = None
        self._stufen_rest = 0.0

    def massstab_zuruecksetzen(self, d: Diagramm) -> None:
        """Kästchengröße wieder wie vor dem Zoomen (falls sie seitdem nicht von Hand geändert wurde)."""
        m, self._massstab = self._massstab, None
        if m is not None and m["cm"] == self._cm(d):
            d.x.cm_pro_schritt, d.y.cm_pro_schritt = m["vorher"]

    def _bereich_jetzt(self) -> tuple:
        d = self.diagramm
        return (d.x.start, d.x.ende, d.x.schritt, d.y.start, d.y.ende, d.y.schritt)

    def verschieben(self, dx: float, dy: float, ausgang: tuple[float, float, float, float]) -> None:
        """Bereich `ausgang` (x_start, x_ende, y_start, y_ende) um dx, dy verschieben, am Raster eingerastet."""
        d = self.diagramm
        xs, xe, ys, ye = ausgang
        rx, ry = _feinster(d.x), _feinster(d.y)
        dx = _einrasten(dx, rx)
        dy = _einrasten(dy, ry)
        if nicht_unter_null(d):  # war der Bereich schon (von Hand eingestellt) negativ, dann nicht noch tiefer
            dy = max(dy, min(0.0, -ys))
        neu = (xs + dx, xe + dx, ys + dy, ye + dy)
        if neu != (d.x.start, d.x.ende, d.y.start, d.y.ende):
            d.x.start, d.x.ende, d.y.start, d.y.ende = (round(v, 10) for v in neu)
            self.bereich_geaendert.emit()

    def eventFilter(self, objekt, ereignis) -> bool:  # noqa: N802
        if objekt is not self.bild or self.diagramm is None:
            return False
        art = ereignis.type()
        if art == ereignis.Type.Wheel:
            rasten = ereignis.angleDelta().y() / 120
            if rasten:
                mitte = self.koordinaten(ereignis.position())
                self.zoomen(ZOOM_PRO_RASTE ** (-rasten), mitte)
            return True
        if art == ereignis.Type.MouseButtonPress and ereignis.button() == Qt.MouseButton.LeftButton:
            rahmen = self._zeichenbereich_pixel()
            if rahmen:
                d = self.diagramm
                self._ziehen = (ereignis.position(), (d.x.start, d.x.ende, d.y.start, d.y.ende), rahmen)
                self.bild.setCursor(Qt.CursorShape.ClosedHandCursor)
            return True
        if art == ereignis.Type.MouseMove and self._ziehen:
            start_pos, ausgang, rahmen = self._ziehen
            xs, xe, ys, ye = ausgang
            dx = -(ereignis.position().x() - start_pos.x()) / rahmen[2] * (xe - xs)
            dy = (ereignis.position().y() - start_pos.y()) / rahmen[3] * (ye - ys)
            self.verschieben(dx, dy, ausgang)
            return True
        if art == ereignis.Type.MouseButtonRelease and self._ziehen:
            self._ziehen = None
            self.bild.setCursor(Qt.CursorShape.OpenHandCursor)
            return True
        return False
