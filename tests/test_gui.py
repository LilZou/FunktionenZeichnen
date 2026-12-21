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
