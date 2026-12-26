"""Bilder für die Kurzanleitung neu erzeugen (nach Änderungen an der Oberfläche):

    QT_QPA_PLATFORM=offscreen QT_SCALE_FACTOR=2 .venv/bin/python anleitung/bilder_erzeugen.py
"""
import os
import time
from pathlib import Path

from PySide6.QtCore import QLocale, QPoint, QRectF, QSettings, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QApplication, QToolBar

QSettings.setValue = lambda *_: None  # eigene Einstellungen nicht verändern
QSettings.value = lambda self, key, default=None: default

from funktionen_zeichnen import Achse, Diagramm, laden  # noqa: E402
from funktionen_zeichnen.gui.hauptfenster import Hauptfenster  # noqa: E402

ORDNER = Path(__file__).parent / "bilder"


def achsen(x, y):
    return dict(x=Achse(*x, subschritt=0.5), y=Achse(*y, subschritt=0.5))


def beispiele() -> None:
    d = Diagramm(**achsen((-1, 5), (-1, 5)))
    f = d.funktion("0,5x+1", beschriftung="$K_f$", beschriftung_x=4.4)
    d.steigungsdreieck(f, 1, 3)
    d.speichern(ORDNER / "beispiel_steigung.png")

    d = Diagramm(**achsen((-2, 4), (-1, 5)))
    f = d.funktion("-x^2+2x+3", beschriftung="$K_f$", beschriftung_x=2.2)
    g = d.funktion("x+1", beschriftung="$K_g$", beschriftung_x=3.3)
    d.flaeche(f, -1, 2, unten=g, beschriftung="inhalt", beschriftung_versatz=(2.5, 6))
    d.speichern(ORDNER / "beispiel_flaeche.png")

    laden(Path(__file__).parent.parent / "beispiele" / "einheitskreis.toml").speichern(
        ORDNER / "beispiel_einheitskreis.png")


def fenster_bild() -> None:
    app = QApplication([])
    app.setStyle("Fusion")
    QLocale.setDefault(QLocale(QLocale.Language.German, QLocale.Country.Germany))
    fenster = Hauptfenster()
    d = fenster.d
    f = d.funktion("0,5x^2-2", beschriftung="$K_f$")
    d.funktion("0,5x+1", beschriftung="$K_g$", beschriftung_x=4.4)
    d.punkt(-2, auf=f, name="N")
    fenster._liste_fuellen(auswahl=f)
    fenster._etwas_geaendert()
    fenster.show()
    fenster.resize(1120, 760)
    app.processEvents()
    fenster.liste.scrollToTop()
    ende = time.time() + 1.5
    while time.time() < ende:
        app.processEvents()
    bild = fenster.grab()
    p = QPainter(bild)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setFont(QFont("Sans", 13, QFont.Weight.Bold))

    def nummer(n, widget, x, y):
        ort = widget.mapTo(fenster, QPoint(0, 0)) + QPoint(x, y)
        kreis = QRectF(ort.x() - 14, ort.y() - 14, 28, 28)
        p.setPen(QPen(QColor("white"), 2))
        p.setBrush(QColor("#c0392b"))
        p.drawEllipse(kreis)
        p.drawText(kreis, Qt.AlignmentFlag.AlignCenter, str(n))

    leiste = fenster.findChild(QToolBar)
    nummer(1, fenster.knopf_funktion, 24, 17)
    nummer(2, fenster.liste, 300, 95)
    nummer(3, fenster.eigenschaften, 300, 14)
    nummer(4, fenster.koordinaten, 300, 12)
    nummer(5, fenster.vorschau, 60, 60)
    nummer(6, leiste, leiste.widgetForAction(leiste.actions()[-3]).geometry().right() + 24, 19)
    p.end()
    bild.save(str(ORDNER / "fenster.png"))


if __name__ == "__main__":
    beispiele()
    fenster_bild()
    os._exit(0)
