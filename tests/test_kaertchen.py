import os

import pytest
from PySide6.QtWidgets import QApplication

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from funktionen_zeichnen.gui.formel import term_latex  # noqa: E402
from test_gui import fenster  # noqa: E402,F401 (Fixture)


@pytest.mark.parametrize("term, latex", [
    ("0,5x^2-2", r"0{,}5x^{2} - 2"),
    ("(x^2-1)/(x-2)", r"\dfrac{x^{2} - 1}{x - 2}"),
    ("sqrt(x+1)", r"\sqrt{x + 1}"),
    ("e^(-x)", r"e^{-x}"),
    ("2*3", r"2 \cdot 3"),
    ("f'(x)", r"f\prime(x)"),
    ("x^(1/2)", r"x^{\frac{1}{2}}"),
    ("-(x+1)^2", r"-(x + 1)^{2}"),
    ("abs(x)", r"|x|"),
])
def test_term_als_formel(term, latex):
    assert term_latex(term) == latex


def test_unlesbarer_term_ergibt_none():
    assert term_latex("sqrt(x+") is None
    assert term_latex("2+*") is None


def test_alle_formeln_lassen_sich_zeichnen():
    from funktionen_zeichnen.gui.formel import formel_png
    for t in ("sin(pi/2*x)", "Kosten(x)", "g(x;2)", "2pi x", "wurzel(x)^3", "x sin(x)", "cos(x)^2"):
        assert formel_png(f"$f(x) = {term_latex(t)}$", "black", 50).startswith(b"\x89PNG")


def test_term_im_kaertchen_bearbeiten(fenster):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    fenster.funktion_hinzufuegen()
    f = fenster.d.funktionen[-1]
    karte = fenster.liste.kaertchen(fenster.liste.currentRow())
    assert karte.bearbeitet()  # neue Funktion: gleich tippen können
    karte.eingabe.setText("")
    QTest.keyClicks(karte.eingabe, "x^2-1")
    assert f.term == "x^2-1"
    QTest.keyClicks(karte.eingabe, "+(")
    assert f.term == "x^2-1" and karte._fehler and "Klammer" in karte.vorschau.text()
    QTest.keyClick(karte.eingabe, Qt.Key.Key_Escape)  # abbrechen: zurück zum Term vor dem Bearbeiten
    assert not karte.bearbeitet() and f.term == "x" and not karte._fehler
    karte.bearbeiten()
    karte.eingabe.setText("")
    QTest.keyClicks(karte.eingabe, "0,5x^2")
    QTest.keyClick(karte.eingabe, Qt.Key.Key_Return)
    assert not karte.bearbeitet() and f.term == "0,5x^2"
    assert not karte.anzeige.pixmap().isNull()  # als Formel angezeigt


def test_kaertchen_haekchen(fenster):
    fenster.funktion_hinzufuegen()
    f = fenster.d.funktionen[-1]
    karte = fenster.liste.kaertchen(fenster.liste.currentRow())
    karte.beenden()
    karte.haekchen.setChecked(False)
    assert f.sichtbar is False
    zeile = next(i for i in range(fenster.liste.count())
                 if fenster.liste.item(i).data(0x0100) == "gitter")
    fenster.liste.kaertchen(zeile).haekchen.setChecked(False)
    assert not fenster.d.ist_sichtbar("gitter")


def test_funktionsname_vor_der_eingabe(fenster):  # noqa: F811
    fenster.funktion_hinzufuegen()
    karte = fenster.liste.kaertchen(fenster.liste.currentRow())
    assert not karte.eingabe_zeile.isHidden() and not karte.name.pixmap().isNull()
    karte.beenden()
    assert karte.eingabe_zeile.isHidden()


def test_kaertchen_inhalt_steht_links(fenster):  # noqa: F811
    fenster.show()
    fenster.funktion_hinzufuegen()
    QApplication.processEvents()
    karten = [fenster.liste.kaertchen(i) for i in range(fenster.liste.count())]
    stellen = [k.haekchen.x() for k in karten]
    assert max(stellen) - min(stellen) <= 1  # untereinander (Auswahlrahmen ist 1 Pixel breiter)
    assert max(stellen) < 60


def test_eingabe_zeigt_erst_hilfe_dann_formel_ganz(fenster):  # noqa: F811
    from PySide6.QtTest import QTest

    from funktionen_zeichnen.gui.kaertchen import KURZHILFE
    fenster.show()
    fenster.funktion_hinzufuegen()
    karte = fenster.liste.kaertchen(0)
    karte.beenden()
    for _ in range(2):  # beim ersten und beim späteren Bearbeiten gleich
        karte.bearbeiten()
        QApplication.processEvents()
        assert karte.vorschau.text() == KURZHILFE
        QTest.keyClicks(karte.eingabe, "1/(x-2)")
        QApplication.processEvents()
        assert not karte.vorschau.pixmap().isNull()
        assert karte.vorschau.height() >= karte.vorschau.pixmap().deviceIndependentSize().height() - 1
        assert karte.vorschau.geometry().bottom() < karte.height()
        karte.beenden()


def test_klick_auf_fragezeichen_beendet_eingabe_nicht(fenster):  # noqa: F811
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QToolTip
    fenster.show()
    fenster.activateWindow()
    fenster.funktion_hinzufuegen()
    QApplication.processEvents()
    karte = fenster.liste.kaertchen(0)
    assert karte.eingabe.hasFocus()
    QTest.mouseClick(karte.hilfe_knopf, Qt.MouseButton.LeftButton)
    QApplication.processEvents()
    assert karte.bearbeitet() and karte.eingabe.hasFocus()
    assert QToolTip.isVisible() and "Stammfunktion" in QToolTip.text()
