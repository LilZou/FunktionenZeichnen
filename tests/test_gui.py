"""Rauchtest der Oberfläche ohne Bildschirm (Qt „offscreen“)."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QLocale  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from funktionen_zeichnen import laden  # noqa: E402
from funktionen_zeichnen.gui.eigenschaften import FunktionFormular  # noqa: E402
from funktionen_zeichnen.gui.hauptfenster import Hauptfenster  # noqa: E402


@pytest.fixture
def fenster(tmp_path, monkeypatch):
    QLocale.setDefault(QLocale(QLocale.Language.German, QLocale.Country.Germany))
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    monkeypatch.setattr("PySide6.QtCore.QSettings.value", lambda self, key, default=None: str(tmp_path))
    f = Hauptfenster()
    f.geaendert = False
    yield f
    f.geaendert = False
    f.close()
    app.processEvents()


def test_funktion_anlegen_bearbeiten_speichern(fenster, tmp_path):
    fenster.funktion_hinzufuegen()
    formular = fenster.eigenschaften.widget()
    assert isinstance(formular, FunktionFormular)
    formular.term.setText("0,5x^2 - 2")
    formular._term_aendern("0,5x^2 - 2")
    assert fenster.d.funktionen[0].term == "0,5x^2 - 2"
    assert fenster.liste.currentItem().text() == "f(x) = 0,5x^2 - 2"

    formular._term_aendern("xsin(x)")                # ungültig: Diagramm behält den alten Term
    assert fenster.d.funktionen[0].term == "0,5x^2 - 2"

    fenster.vorschau.jetzt_zeichnen()
    assert not fenster.vorschau.meldung.isVisibleTo(fenster.vorschau)
    assert fenster.vorschau._pixmap is not None and not fenster.vorschau._pixmap.isNull()

    fenster.pfad = tmp_path / "test.toml"
    assert fenster.speichern()
    assert laden(tmp_path / "test.toml").funktionen[0].term == "0,5x^2 - 2"
    assert not fenster.geaendert


def test_ebenen_verschieben_und_entfernen(fenster):
    fenster.funktion_hinzufuegen()
    f = fenster.d.funktionen[0]
    fenster.d.punkt(1, auf=f, name="P")
    fenster._liste_fuellen(auswahl=f)
    vorher = fenster.d._index(f)
    fenster._verschieben(+1)
    assert fenster.d._index(f) == vorher + 1
    fenster._liste_fuellen(auswahl=f)
    from PySide6.QtWidgets import QMessageBox
    import unittest.mock as mock
    with mock.patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
        fenster.entfernen()
    assert fenster.d.funktionen == [] and fenster.d.punkte == []   # abhängiger Punkt mit entfernt


def test_kopieren_in_zwischenablage(fenster):
    fenster.funktion_hinzufuegen()
    fenster.kopieren()
    daten = QGuiApplication.clipboard().mimeData()
    assert daten.hasImage()
    assert bytes(daten.data("image/svg+xml")).startswith(b"<?xml")


def test_zu_grosses_diagramm_meldet_fehler(fenster):
    fenster.d.x.schritt = 0.01
    fenster.vorschau.zeichnen(fenster.d)
    fenster.vorschau.jetzt_zeichnen()
    assert "groß" in fenster.vorschau.meldung.text()


def test_schrittfeld_springt_durch_runde_werte(fenster):
    from funktionen_zeichnen.gui.eingaben import SchrittZahl
    feld = SchrittZahl(1)
    werte = []
    for _ in range(4):
        feld.stepBy(-1)
        werte.append(feld.value())
    assert werte == [0.5, 0.25, 0.2, 0.1]
    feld.setValue(0.7)                       # eingetippter Wert
    feld.stepBy(1)
    assert feld.value() == 1
    feld.stepBy(2)
    assert feld.value() == 2.5
    unter = SchrittZahl(0.1, null_erlaubt=True)
    unter.stepBy(-1)
    assert unter.value() == 0.05
    unter.stepBy(-100)                       # ganz nach unten: 0 (wird im Formular als „keine“ angezeigt)
    assert unter.value() == 0


def test_elemente_hinzufuegen_und_bearbeiten(fenster):
    from unittest import mock

    from PySide6.QtWidgets import QMessageBox

    from funktionen_zeichnen.gui.eigenschaften import DreieckFormular, PunktFormular, WinkelFormular

    with mock.patch.object(QMessageBox, "information") as hinweis:
        fenster.dreieck_hinzufuegen()              # ohne Funktion: Hinweis statt Absturz
        assert hinweis.called
    fenster.funktion_hinzufuegen()
    f = fenster.d.funktionen[0]
    f.term = "0,5x + 1"
    fenster.funktion_hinzufuegen()
    g = fenster.d.funktionen[1]
    g.term = "-x + 4"

    fenster.punkt_hinzufuegen()
    assert isinstance(fenster.eigenschaften.widget(), PunktFormular)
    p = fenster.d.punkte[0]
    assert p.name == "P" and p.auf is g
    formular = fenster.eigenschaften.widget()
    formular.lage.setCurrentIndex(0)               # „frei“: y wird aus der Funktion übernommen
    assert p.auf is None and p.y == pytest.approx(-p.x + 4)

    fenster.dreieck_hinzufuegen()
    assert isinstance(fenster.eigenschaften.widget(), DreieckFormular)
    fenster.steigungswinkel_hinzufuegen()
    fenster.schnittwinkel_hinzufuegen()
    fenster.freier_winkel_hinzufuegen()
    assert len(fenster.d.winkel_liste) == 3 and len(fenster.d.dreiecke) == 1

    # Winkel: Wechsel auf eine Nicht-Gerade wird abgelehnt
    fenster.funktion_hinzufuegen()
    fenster.d.funktionen[2].term = "x^2"
    w = next(w for w in fenster.d.winkel_liste if w.art == "steigung")
    fenster._liste_fuellen(auswahl=w)
    formular = fenster.eigenschaften.widget()
    assert isinstance(formular, WinkelFormular)
    from PySide6.QtWidgets import QComboBox
    auswahl = formular.findChild(QComboBox)
    auswahl.setCurrentIndex(2)                     # die Parabel
    assert w.geraden[0] is not fenster.d.funktionen[2]
    assert "keine Gerade" in formular.fehler.text()

    fenster.vorschau.jetzt_zeichnen()
    assert not fenster.vorschau.meldung.text().startswith("Vorschau nicht möglich")


def test_ziehen_uebernimmt_reihenfolge(fenster):
    fenster.funktion_hinzufuegen()
    fenster.funktion_hinzufuegen()
    f, g = fenster.d.funktionen
    # „Ziehen“ nachstellen: oberstes Element (g) ans Ende der Liste verschieben
    item = fenster.liste.takeItem(0)
    fenster.liste.addItem(item)
    fenster._nach_ziehen()
    assert fenster.d.ebenen[0] is g
    assert fenster.d.funktionen == [g, f]
