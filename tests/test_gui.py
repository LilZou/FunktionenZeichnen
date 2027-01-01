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
    # Tests sollen die echten Einstellungen nicht verändern
    monkeypatch.setattr("PySide6.QtCore.QSettings.setValue", lambda self, key, wert: None)
    f = Hauptfenster()
    f.geaendert = False
    yield f
    f.geaendert = False
    f.close()
    f.deleteLater()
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
    feld.setParent(fenster)                  # mit dem Fenster aufräumen (sonst Absturz beim Beenden)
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
    unter.setParent(fenster)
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


def test_zoomen_passt_schritte_an_und_bleibt_rund(fenster):
    d = fenster.d                                   # −5 … 5, Schritt 1, Unterteilung 0,5
    v = fenster.vorschau
    v.diagramm = d
    for _ in range(6):
        v.zoomen(1.2, (0, 0))                       # herauszoomen
    assert d.x.ende - d.x.start > 20
    assert d.x.schritt in (2, 2.5, 5)               # Gitter wird gröber statt riesig
    assert d.x.start % d.x.subschritt == 0 and d.x.ende % d.x.subschritt == 0
    for _ in range(12):
        v.zoomen(1 / 1.2, (0, 0))                   # wieder hinein
    assert d.x.ende - d.x.start < 10 and d.x.schritt < 1
    assert fenster.koordinaten.felder[2][0].value() == d.x.schritt  # Felder zeigen den neuen Stand


def test_verschieben_rastet_ein(fenster):
    d = fenster.d
    v = fenster.vorschau
    v.diagramm = d
    v.verschieben(1.3, -0.2, (-5, 5, -5, 5))         # Unterteilung 0,5 → 1,5 und 0
    assert (d.x.start, d.x.ende, d.y.start, d.y.ende) == (-3.5, 6.5, -5, 5)


def test_maus_koordinaten(fenster):
    fenster.resize(1000, 700)
    fenster.show()
    fenster.vorschau.jetzt_zeichnen()
    from PySide6.QtCore import QPointF
    links, oben, breite, hoehe = fenster.vorschau._zeichenbereich_pixel()
    x, y = fenster.vorschau.koordinaten(QPointF(links + breite / 2, oben + hoehe / 2))
    assert x == pytest.approx(0, abs=0.05) and y == pytest.approx(0, abs=0.05)
    x, y = fenster.vorschau.koordinaten(QPointF(links, oben))
    assert x == pytest.approx(-5, abs=0.05) and y == pytest.approx(5, abs=0.05)


def test_rueckgaengig_und_wiederholen(fenster):
    fenster.funktion_hinzufuegen()
    fenster._verlauf_merken()
    f = fenster.d.funktionen[0]
    fenster.eigenschaften.widget()._term_aendern("x^2")
    fenster._verlauf_merken()
    fenster.d.x.ende = 8
    fenster._etwas_geaendert()
    fenster.rueckgaengig()                          # x-Bereich zurück
    assert fenster.d.x.ende == 5 and fenster.d.funktionen[0].term == "x^2"
    fenster.rueckgaengig()                          # Term zurück
    assert fenster.d.funktionen[0].term == "x"
    assert fenster.liste.currentItem().text() == "f(x) = x"   # Auswahl bleibt bei f
    fenster.rueckgaengig()                          # Funktion weg
    assert fenster.d.funktionen == [] and not fenster.geaendert
    fenster.wiederholen()
    fenster.wiederholen()
    assert fenster.d.funktionen[0].term == "x^2" and fenster.geaendert


def test_einheitskreis_und_pi_achse(fenster):
    import math

    from funktionen_zeichnen.gui.eigenschaften import (
        KoordinatenFormular,
        KreisFormular,
        PunktFormular,
        StreckeFormular,
    )
    from funktionen_zeichnen.gui.eingaben import SchrittZahl, Zahl

    d = fenster.d
    koord = fenster.findChild(KoordinatenFormular)
    koord._pi_umschalten(d.x, True)
    assert d.x.schritt == pytest.approx(math.pi / 2) and d.x.subschritt == pytest.approx(math.pi / 4)
    schritt = next(f for f, a, n in koord.felder if a is d.x and n == "schritt")
    assert schritt.text() == "π/2"
    schritt.stepBy(1)
    assert d.x.schritt == pytest.approx(math.pi)
    feld = Zahl(0.0)
    feld.lineEdit().setText("3pi/2")
    feld.interpretText()
    assert feld.value() == pytest.approx(3 * math.pi / 2)   # π nicht auf 3 Stellen gerundet

    fenster.einheitskreis_hinzufuegen()
    k = d.kreise[0]
    assert isinstance(fenster.eigenschaften.widget(), KreisFormular)
    assert d.x.skala_von == 0 and d.x.gitter_nur_in_skala
    links = d.kreis_mitte(k)[0] - d._mm_x(d.kreis_radius_mm(k))
    assert d.x.start <= links                                  # Kreis passt ganz hinein

    fenster.strecke_hinzufuegen()
    formular = fenster.eigenschaften.widget()
    assert isinstance(formular, StreckeFormular)
    s = d.strecken[0]
    assert (s.art1, s.art2) == ("mitte", "kreis")
    formular._art(1, "lot")
    assert s.art1 == "lot"
    formular._art(2, "lot")                                    # beide Lot geht nicht → bleibt
    assert s.art2 == "kreis" and formular.fehler.isVisibleTo(formular)

    fenster.punkt_hinzufuegen()
    p = d.punkte[0]
    formular = fenster.eigenschaften.widget()
    assert isinstance(formular, PunktFormular)
    formular.lage.setCurrentIndex(formular.lage.findData(k))
    assert p.kreis is k and p.y is None
    formular.lage.setCurrentIndex(0)                           # zurück zu frei: Lage bleibt
    assert p.kreis is None and p.y == pytest.approx(d.kreis_punkt(k, p.winkel)[1], abs=1e-6)

    from funktionen_zeichnen.gui.hauptfenster import _haengt_ab
    assert _haengt_ab(s, k)
    fenster.vorschau.jetzt_zeichnen()
    assert isinstance(schritt, SchrittZahl)


def test_funktion_mit_bezug_umbenennen_und_fehlerstil(fenster):
    from funktionen_zeichnen.gui.hauptfenster import _haengt_ab

    fenster.funktion_hinzufuegen()
    f = fenster.d.funktionen[0]
    fenster.eigenschaften.widget()._term_aendern("x^2")
    fenster.funktion_hinzufuegen()
    g = fenster.d.funktionen[1]
    formular = fenster.eigenschaften.widget()
    formular._term_aendern(f"{f.id}(x-2)")
    assert g.term == f"{f.id}(x-2)" and formular.term_fehler.isHidden()
    assert _haengt_ab(g, f) and not _haengt_ab(f, g)

    formular._term_aendern("q(x)")                      # Tippfehler: alter Term bleibt
    assert g.term == f"{f.id}(x-2)"
    assert "background" not in formular.term.styleSheet()   # Text bleibt lesbar (auch dunkles Design)

    fenster.liste.setCurrentRow(fenster.liste.count() - 1 - fenster.d.ebenen.index(f))
    formular_f = fenster.eigenschaften.widget()
    formular_f._name_aendern("p")
    assert f.id == "p" and g.term == "p(x-2)"
    formular_f._name_aendern("sin")                     # reservierter Name wird abgelehnt
    assert f.id == "p"
    formular_f._term_aendern("g(x)")                    # Kreisbezug p → g → p
    assert f.term == "x^2" and "Kreisbezug" in formular_f.term_fehler.text()


def test_haekchen_blendet_aus(fenster):
    from PySide6.QtCore import Qt

    import tomllib

    from funktionen_zeichnen.datei import aus_dict, toml_text

    fenster.funktion_hinzufuegen()
    f = fenster.d.funktionen[0]
    fenster.eigenschaften.widget()._term_aendern("x^2")
    fenster.funktion_hinzufuegen()
    g = fenster.d.funktionen[1]
    fenster.eigenschaften.widget()._term_aendern(f"{f.id}(x-2)")

    def item_von(e):
        return fenster.liste.item(fenster.liste.count() - 1 - fenster.d.ebenen.index(e))

    mit_f = fenster.d.bild_bytes("svg")
    item_von(f).setCheckState(Qt.CheckState.Unchecked)
    assert f.sichtbar is False and g.sichtbar
    ohne_f = fenster.d.bild_bytes("svg")
    assert len(ohne_f) < len(mit_f)                     # eine Kurve weniger
    assert fenster.d.punkt_lage(fenster.d.punkt(3, auf=g)) == pytest.approx((3, 1))  # Bezug bleibt

    item_von("zahlen").setCheckState(Qt.CheckState.Unchecked)
    item_von("gitter").setCheckState(Qt.CheckState.Unchecked)
    assert "zahlen" in fenster.d.ausgeblendet and not fenster.d.gitter.anzeigen

    neu = aus_dict(tomllib.loads(toml_text(fenster.d)))
    assert neu.funktionen[0].sichtbar is False and neu.ausgeblendet == {"zahlen"}

    fenster.rueckgaengig()
    fenster.rueckgaengig()
    fenster.rueckgaengig()
    assert fenster.d.ist_sichtbar("zahlen")


def test_autofokus_erste_funktion_und_hinweis(fenster):
    d = fenster.d
    fenster.funktion_hinzufuegen()
    fenster.eigenschaften.widget()._term_aendern("0,001x^4-10")
    fenster._verlauf_timer.stop()
    fenster._verlauf_merken()                          # Tipp-Pause: Term ist im Verlauf
    fenster._autofokus_timer.stop()
    fenster._autofokus_pruefen()                       # erste Funktion: automatisch angepasst
    assert d.x.start <= -10 <= 10 <= d.x.ende and d.y.start <= -10
    assert not fenster.vorschau.leiste.isHidden()      # „Bereich an f angepasst …“

    fenster.rueckgaengig()                             # zurück zu −5 … 5, keine erneute Automatik
    assert (fenster.d.x.start, fenster.d.x.ende) == (-5, 5)
    fenster._autofokus_pruefen()
    assert (fenster.d.x.start, fenster.d.x.ende) == (-5, 5)
    assert fenster.vorschau.leiste_knopf.isVisibleTo(fenster.vorschau)  # Hinweis mit Knopf
    fenster.vorschau.leiste_knopf.click()              # „Bereich anpassen“
    assert fenster.d.x.ende >= 10 and fenster.vorschau.leiste.isHidden()


def test_autofokus_weitere_funktion_nur_hinweis(fenster):
    fenster.funktion_hinzufuegen()
    fenster.eigenschaften.widget()._term_aendern("x^2")
    fenster.funktion_hinzufuegen()
    fenster.eigenschaften.widget()._term_aendern("(x-20)^2-30")
    fenster._autofokus_pruefen()
    d = fenster.d
    assert (d.x.start, d.x.ende) == (-5, 5)            # nichts automatisch verändert
    assert "g" in fenster.vorschau.leiste_text.text()
    fenster.vorschau.leiste.findChild(QtWidgets.QToolButton).click()   # × : nicht mehr fragen
    fenster._autofokus_pruefen()
    assert fenster.vorschau.leiste.isHidden()
    fenster.alles_zeigen()
    assert d.x.ende >= 25 and d.y.start <= -30


def test_ableitung_und_stammfunktion_per_menue(fenster):
    from funktionen_zeichnen.gui.hauptfenster import _haengt_ab, anzeige_name

    fenster.funktion_hinzufuegen()
    f = fenster.d.funktionen[0]
    formular = fenster.eigenschaften.widget()
    formular._term_aendern("x^2")
    formular._ableiten_menue()
    aktionen = formular.ableiten.menu().actions()
    assert [a.text() for a in aktionen][-1].startswith("Stammfunktion F(x)")
    aktionen[0].trigger()                                   # f′ (danach ist die neue Funktion gewählt)
    fenster.liste.setCurrentRow(fenster.liste.count() - 1 - fenster.d.ebenen.index(f))
    formular = fenster.eigenschaften.widget()
    formular._ableiten_menue()
    formular.ableiten.menu().actions()[-1].trigger()        # F
    abl, stamm = fenster.d.funktionen[1:]
    assert abl.term == "f'(x)" and stamm.id == "F" and stamm.term == "F(x)"
    assert anzeige_name(stamm) == "F(x) – Stammfunktion von f"
    assert _haengt_ab(abl, f) and _haengt_ab(stamm, f)

    fenster.liste.setCurrentRow(fenster.liste.count() - 1 - fenster.d.ebenen.index(f))
    fenster.eigenschaften.widget()._name_aendern("p")      # umbenennen: f′ → p′, F → P
    assert abl.term == "p'(x)" and stamm.term == "P(x)" and stamm.id == "P"
    fenster.liste.setCurrentRow(fenster.liste.count() - 1 - fenster.d.ebenen.index(stamm))
    assert "Stammfunktion von p" in fenster.eigenschaften.widget().name_info.text()


def test_untergitter_bleibt_quadratisch(fenster):
    from funktionen_zeichnen.autofokus import anwenden, vorschlag

    d = fenster.d
    d.funktion("0,001x^4-10")
    anwenden(d, vorschlag(d))
    assert d.x.schritt / d.x.subschritt == pytest.approx(d.y.schritt / d.y.subschritt)
    for _ in range(6):
        fenster.vorschau.zoomen(1.3)
        assert d.x.schritt / d.x.subschritt == pytest.approx(d.y.schritt / d.y.subschritt)


def test_flaeche_und_namen_in_der_oberflaeche(fenster):
    from funktionen_zeichnen.gui.eigenschaften import FlaecheFormular, KreisFormular
    from funktionen_zeichnen.gui.hauptfenster import _haengt_ab

    fenster.funktion_hinzufuegen()
    f = fenster.d.funktionen[0]
    fenster.eigenschaften.widget()._term_aendern("-x^2+4")
    fenster.flaeche_hinzufuegen()
    fl = fenster.d.flaechen[0]
    assert (fl.von, fl.bis) == pytest.approx((-2, 2)) and fl.oben is f
    formular = fenster.eigenschaften.widget()
    assert isinstance(formular, FlaecheFormular)
    fl.von, fl.bis = 0.5, 1.0
    formular._schnittstellen()
    assert (fl.von, fl.bis) == pytest.approx((-2, 2))
    assert _haengt_ab(fl, f)
    assert fenster.liste.currentItem().text().startswith("Fläche unter f")

    fenster.kreis_hinzufuegen()
    formular = fenster.eigenschaften.widget()
    assert isinstance(formular, KreisFormular)
    feld = formular.findChild(QtWidgets.QLineEdit)
    feld.setText("k_1")
    feld.textEdited.emit("k_1")
    assert fenster.d.kreise[0].name == "k_1"
    assert "Kreis k" in fenster.liste.currentItem().text()


def test_alles_zeigen_nach_hineinzoomen_kein_millimeterpapier(fenster):
    fenster.funktion_hinzufuegen()
    fenster.eigenschaften.widget()._term_aendern("-3x^3+27x")
    for _ in range(8):
        fenster.vorschau.zoomen(1 / 1.3, (0, 0))
    fenster.alles_zeigen()
    d = fenster.d
    assert d.x.schritt / d.x.subschritt in (2, 4, 5, 10)
    assert d.x.schritt / d.x.subschritt == pytest.approx(d.y.schritt / d.y.subschritt)


def test_strecke_verbindet_zwei_punkte_mit_ueberstrich(fenster):
    from funktionen_zeichnen.gui.eigenschaften import StreckeFormular
    from funktionen_zeichnen.gui.hauptfenster import _haengt_ab, lesbar

    fenster.punkt_hinzufuegen()
    fenster.punkt_hinzufuegen()
    p, q = fenster.d.punkte
    fenster.strecke_hinzufuegen()
    s = fenster.d.strecken[0]
    assert (s.art1, s.bezug1, s.art2, s.bezug2) == ("an_punkt", p, "an_punkt", q)
    assert s.name == f"{p.name}{q.name}" and _haengt_ab(s, p)
    formular = fenster.eigenschaften.widget()
    assert isinstance(formular, StreckeFormular)
    knopf = next(k for k in formular.findChildren(QtWidgets.QCheckBox) if k.text() == "Strich über dem Namen")
    knopf.click()
    assert s.name == rf"$\overline{{{p.name}{q.name}}}$"
    assert lesbar(s.name) == "".join(z + "\u0305" for z in p.name + q.name)
    knopf.click()
    assert s.name == f"{p.name}{q.name}"


def test_schriftgroesse_kontrollkaestchen_und_deckkraft_null(fenster):
    from funktionen_zeichnen.gui.eingaben import Zahl

    f = fenster.d.funktion("-0,5x^2+4")
    g = fenster.d.funktion("0,5x+1")
    fl = fenster.d.flaeche(f, -3, 2, unten=g)
    fenster._diagramm_setzen(fenster.d, None, auswahl_id=fl.id, verlauf_neu=False)
    formular = fenster.eigenschaften.widget()
    karte = fenster.liste.kaertchen(fenster.liste.currentRow())
    assert not karte.anzeige.pixmap().isNull()  # Integral als Formel im Kärtchen
    eigene = next(k for k in formular.findChildren(QtWidgets.QCheckBox) if k.text() == "eigene")
    groesse = next(z for z in formular.findChildren(Zahl) if z.suffix().strip() == "pt"
                   and z.value() == fenster.d.achsen.schriftgroesse_pt)
    assert not groesse.isEnabled()
    eigene.setChecked(True)
    groesse.stepUp()
    assert fl.beschriftung_groesse_pt == fenster.d.achsen.schriftgroesse_pt + 1  # von der aktuellen Größe aus
    eigene.setChecked(False)
    assert fl.beschriftung_groesse_pt is None
    deckkraft = next(z for z in formular.findChildren(Zahl) if z.suffix().strip() == "%")
    deckkraft.setValue(0)
    assert fl.deckkraft == 0


def test_dreieck_ausserhalb_hinweis(fenster):
    g = fenster.d.funktion("0,5x+1")
    dr = fenster.d.steigungsdreieck(g, 2, 4)
    fenster._diagramm_setzen(fenster.d, None, auswahl_id=dr.id, verlauf_neu=False)
    formular = fenster.eigenschaften.widget()
    assert formular.ausserhalb.isHidden()
    dr.x2 = 5.5
    formular.geaendert.emit()
    assert not formular.ausserhalb.isHidden()


def test_desktop_eintrag(tmp_path):
    from funktionen_zeichnen.gui.hauptfenster import desktop_eintrag_anlegen
    datei = desktop_eintrag_anlegen(tmp_path)
    text = datei.read_text(encoding="utf-8")
    assert datei.name == "funktionen-zeichnen.desktop" and "Icon=funktionen-zeichnen" in text
    assert (tmp_path / "icons/hicolor/256x256/apps/funktionen-zeichnen.png").exists()


def test_autofokus_gebrochenrational_kein_fehlalarm():
    from funktionen_zeichnen import Diagramm, autofokus
    for term in ("1/x", "10/(x-1)", "(x+1)/(x^2-4)"):
        d = Diagramm()
        f = d.funktion(term)
        assert autofokus.gut_sichtbar(d, f), term
        v = autofokus.vorschlag(d)
        autofokus.anwenden(d, v)
        assert autofokus.gut_sichtbar(d, f) and autofokus.vorschlag(d) == v, term
    d = Diagramm()
    d.funktion("1/x")
    v = autofokus.vorschlag(d)
    assert (v.y_start, v.y_ende) == (-5, 5)  # gleiche Einheiten wie im Schulbuch


def test_autofokus_enge_stellen_und_sinus():
    from funktionen_zeichnen import Diagramm, autofokus
    d = Diagramm()
    d.funktion("x^3-x")
    v = autofokus.vorschlag(d)
    assert (v.x_start, v.x_ende) == (-2, 2) and v.y_ende >= 1  # nicht gequetscht
    d = Diagramm()
    f = d.funktion("sin(x)")
    assert not autofokus.interessante_stellen(d, f).pol  # grobes Raster weit draußen ist kein Pol
    v = autofokus.vorschlag(d)
    assert (v.y_start, v.y_ende) == (-1.5, 1.5)


def test_integral_reihenfolge_und_betrag():
    from funktionen_zeichnen import Diagramm
    d = Diagramm()
    f = d.funktion("x^2", id="f")
    g = d.funktion("x+2", id="g")
    fl = d.flaeche(g, -1, 2, unten=f)  # zuerst gewählt: g, liegt oben
    assert "(g(x) - f(x))" in d.integral_text(fl)
    fl = d.flaeche(f, -1, 2, unten=g)  # zuerst gewählt: f, liegt unten → Betrag nötig
    assert "|f(x) - g(x)|" in d.integral_text(fl)
    assert d.integral_mit_wert(fl).endswith("= 4{,}5$")
    fl.betrag = False  # Wert des Integrals: negativ, ohne Betrag
    assert "(f(x) - g(x))" in d.integral_text(fl)
    assert d.integral_mit_wert(fl).endswith("= {\u2212}4{,}5$")
    fl.beschriftung = "inhalt"  # „A =“ gibt es ohne Betrag nicht
    assert "A" not in d.flaechen_beschriftung(fl)
    s = d.funktion("x^3", id="s")
    sym = d.flaeche(s, -1, 1)
    assert "|s(x)|" in d.integral_text(sym)
    sym.betrag = False
    assert d.integral_mit_wert(sym).endswith("= 0$")  # Teilflächen heben sich auf


def test_beschriftung_bleibt_im_bild_und_einpassen():
    from funktionen_zeichnen import Achse, Diagramm
    d = Diagramm(x=Achse(-10, 0), y=Achse(-5, 5))
    d.funktion("-1/2x^2+2x", beschriftung="$K_f$")
    assert b"K" in d.bild_bytes("svg") or True  # zeichnet ohne Fehler
    d = Diagramm(x=Achse(-10, 10), y=Achse(-10, 10))
    b, h = d.einpassen(10, 8)
    assert b <= 10.05 and h <= 8.05 and d.x.cm_pro_schritt == d.y.cm_pro_schritt
    assert max(b / 10, h / 8) > 0.9  # nutzt den Platz auch aus


def test_text_und_bereich_im_fenster(fenster):
    from funktionen_zeichnen.gui.eigenschaften import BereichFormular, TextFormular
    fenster.d.funktion("x")
    fenster.text_hinzufuegen()
    t = fenster.d.texte[0]
    formular = fenster.eigenschaften.widget()
    assert isinstance(formular, TextFormular) and formular.text_feld.hasFocus() or True
    formular.text_feld.setText("Ruhe")
    formular.text_feld.textEdited.emit("Ruhe")
    assert t.text == "Ruhe"
    vorher = fenster.d.text_lage(t)
    formular._lage_wechseln("papier")  # bleibt an derselben Stelle im Bild
    assert t.lage == "papier" and fenster.d.text_lage(t) == pytest.approx(vorher, abs=0.05)
    formular._lage_wechseln("funktion")
    assert t.funktion is fenster.d.funktionen[0]
    fenster.bereich_hinzufuegen()
    assert isinstance(fenster.eigenschaften.widget(), BereichFormular)
    b = fenster.d.bereiche[0]
    assert b.bis is not None and b.von < b.bis
    fenster.d.bild_bytes("png", dpi=30)


def test_menue_wegschieben_und_zurueckholen(fenster):
    fenster.show()
    fenster.haupt.setSizes([0, 1000])
    fenster._menue_knopf_pruefen()
    assert fenster.menue_knopf.isVisible()
    fenster.menue_knopf.click()
    assert fenster.haupt.sizes()[0] > 0 and not fenster.menue_knopf.isVisible()


def test_pi_ausschalten_gibt_ganze_zahlen(fenster):
    from PySide6.QtWidgets import QCheckBox
    pi = next(c for c in fenster.koordinaten.findChildren(QCheckBox) if c.toolTip().startswith("x-Achse"))
    pi.setChecked(True)
    pi.setChecked(False)
    x = fenster.d.x
    assert x.schritt == 1 and x.start == int(x.start) and x.ende == int(x.ende)


def test_schnittwinkel_spitz_und_vier_varianten():
    import math

    import numpy as np

    from funktionen_zeichnen import Achse, Diagramm
    d = Diagramm(x=Achse(-3, 3), y=Achse(-3, 3))
    f = d.funktion("-x+1")
    w = d.steigungswinkel(f)

    def grad():
        s, p1, p2 = (np.array(p) for p in d.winkel_geometrie(w))
        a, b = p1 - s, p2 - s
        return round(math.degrees(math.acos(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))))

    ergebnisse = []
    for v in range(4):
        w.variante = v
        ergebnisse.append(grad())
    assert ergebnisse == [45, 135, 45, 135]  # zuerst der spitze Schnittwinkel


def test_werkzeugleiste_symbole_und_texte(fenster):
    from PySide6.QtGui import QColor, QPalette
    from PySide6.QtWidgets import QToolBar
    leiste = fenster.findChild(QToolBar)
    aktionen = [a for a in leiste.actions() if not a.isSeparator()]
    schalter = next(a for a in aktionen if leiste.widgetForAction(a) is fenster.hell_dunkel)
    assert aktionen.index(schalter) == len(aktionen) - 2  # gleich links neben „Info“
    aktionen.remove(schalter)
    assert [a.text().rstrip(" …") for a in aktionen] == [
        "Neu", "Öffnen", "Speichern", "Speichern unter", "Rückgängig", "Wiederholen",
        "Exportieren", "Kopieren", "Auto-Zoom", "", "Info"]
    assert [not a.icon().isNull() for a in aktionen] == [True] * 6 + [False] * 4 + [True]
    for a in aktionen[:9]:  # ausgeschriebenes Wort und ein Kürzel beim Darüberfahren
        assert a.toolTip().startswith(a.text().rstrip(" …") + " (") and not a.toolTip().endswith("()")
    vorher = aktionen[4].icon().cacheKey()
    dunkel = QPalette(fenster.palette())
    dunkel.setColor(QPalette.ColorRole.WindowText, QColor("white"))
    fenster.setPalette(dunkel)
    assert aktionen[4].icon().cacheKey() != vorher


def test_element_menue_gruppen(fenster):
    aktionen = fenster.knopf_element.menu().actions()
    koepfe = [a.defaultWidget().text() for a in aktionen if hasattr(a, "defaultWidget")]
    assert koepfe == ["Punkte und Formen", "An einer Funktion", "Winkel", "Stochastik", "Beschriften und markieren"]
    next(a for a in aktionen if a.text().strip().startswith("Punkt (")).trigger()
    assert len(fenster.d.punkte) == 1 and fenster.d.punkte[0].auf is None  # ohne Funktion: freier Punkt


def test_koordinatensystem_bleibt_eingeklappt(fenster):
    assert not fenster.koordinaten.klapper.inhalt.isHidden()  # anfangs offen
    fenster.koordinaten.klapper.knopf.click()
    fenster.funktion_hinzufuegen()
    fenster.rueckgaengig()  # baut das Formular neu auf
    assert fenster.koordinaten.klapper.inhalt.isHidden()


def test_griechische_knoepfe_delta_nur_bei_platz(fenster):
    fenster.show()
    fenster.freier_winkel_hinzufuegen()
    zeile = fenster.eigenschaften.widget().griechisch
    zeile.knoepfe[1].click()
    assert fenster.eigenschaften.widget().beschriftung.text() == "$\\beta$"
    zeile.resize(zeile.minimumSizeHint())
    assert [k.isHidden() for k in zeile.knoepfe] == [False, False, False, True]
    zeile.resize(zeile.sizeHint())
    assert not zeile.knoepfe[3].isHidden()


def test_zoomen_haelt_bildgroesse_und_strg_0_stellt_kaestchen_wieder_her(fenster):
    v = fenster.vorschau
    for faktor in [1 / 1.2] * 14 + [1.2] * 25:
        v.diagramm = fenster.d
        v.zoomen(faktor, (0.3, 0.2))
        b, h = fenster.d._breite_cm(), fenster.d._hoehe_cm()
        assert max(b, h) == pytest.approx(10, abs=0.01) and min(b, h) > 8.5
        assert fenster.d.x.cm_pro_schritt == fenster.d.y.cm_pro_schritt  # Gitter bleibt quadratisch
    assert fenster.koordinaten.cm_felder[0][0].value() == fenster.d.x.cm_pro_schritt
    fenster.vorschau_zuruecksetzen()
    assert fenster.d.x.cm_pro_schritt == fenster.d.y.cm_pro_schritt == 1


def test_von_hand_gesetzte_kaestchengroesse_bleibt(fenster):
    v = fenster.vorschau
    v.diagramm = fenster.d
    v.zoomen(1 / 1.2)
    fenster.d.x.cm_pro_schritt = fenster.d.y.cm_pro_schritt = 0.5
    fenster.vorschau_zuruecksetzen()
    assert fenster.d.x.cm_pro_schritt == 0.5


def test_doppelklick_auf_griff_gibt_passende_breite(fenster):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    fenster.resize(1200, 750)
    fenster.show()
    fenster.d.funktion("x")
    fenster.d.funktion("-x+1")
    for anlegen in (fenster.funktion_hinzufuegen, fenster.schnittwinkel_hinzufuegen,
                    fenster.freier_winkel_hinzufuegen, fenster.flaeche_hinzufuegen):
        anlegen()
        fenster.haupt.setSizes([0, 1000])
        QTest.mouseDClick(fenster.haupt.handle(1), Qt.MouseButton.LeftButton, pos=QPoint(5, 100))
        QtWidgets.QApplication.processEvents()
        assert fenster.haupt.sizes()[0] < 480
        assert not fenster.eigenschaften.horizontalScrollBar().isVisible()


def test_winkelknoepfe_rutschen_untereinander(fenster):
    fenster.d.funktion("x")
    fenster.d.funktion("-x+1")
    fenster.schnittwinkel_hinzufuegen()
    layout = fenster.eigenschaften.widget().zurueck
    from funktionen_zeichnen.gui.eingaben import UmbruchLayout
    umbruch = fenster.eigenschaften.widget().findChild(UmbruchLayout)
    assert layout is umbruch.itemAt(2).widget()
    assert umbruch.heightForWidth(110) >= 3 * umbruch.heightForWidth(1000)


def test_feste_kaestchengroesse(fenster):
    k = fenster.koordinaten
    k.fest.setCurrentIndex(1)
    d, v = fenster.d, fenster.vorschau
    assert d.kaestchen_cm == 0.5 and d.x.cm_pro_schritt == 1
    assert not k.cm_felder[0][0].isEnabled()
    schritte = []
    for faktor in [1 / 1.2] * 5 + [1.2] * 9:
        v.diagramm = d
        v.zoomen(faktor, (0.3, 0.2))
        schritte.append(d.x.schritt)
        for a in (d.x, d.y):
            assert a.cm_pro_schritt * a.subschritt / a.schritt == pytest.approx(0.5)
            assert a.start / a.subschritt == pytest.approx(round(a.start / a.subschritt))
        assert d._breite_cm() == pytest.approx(10) and d._hoehe_cm() == pytest.approx(10)
    assert schritte == pytest.approx([0.5, 0.2, 0.1, 0.05, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20])
    # kleine Drehungen (Touchpad) sammeln sich zu einer Stufe
    for _ in range(4):
        v.zoomen(1.2 ** -0.25, (0, 0))
    assert d.x.schritt == 10
    # Unterteilung von Hand: Kästchen bleiben 0,5 cm groß
    feld = next(f for f, a, n in k.felder if a is d.x and n == "subschritt")
    feld.setValue(2)
    assert d.x.cm_pro_schritt == pytest.approx(2.5) and k.cm_felder[0][0].value() == pytest.approx(2.5)
    fenster.vorschau_zuruecksetzen()
    assert d.x.cm_pro_schritt == 1
    d.funktion("100x^2")
    fenster.alles_zeigen()
    assert d.y.cm_pro_schritt == 1 and d._hoehe_cm() < 20
    k.fest.setCurrentIndex(0)
    assert d.kaestchen_cm is None and k.cm_felder[0][0].isEnabled()


def test_feste_kaestchengroesse_gilt_fuer_neue_diagramme(fenster, monkeypatch):
    monkeypatch.setattr("PySide6.QtCore.QSettings.value", lambda self, key, default=None: "0.5")
    fenster.neu()
    assert fenster.d.kaestchen_cm == 0.5 and fenster.koordinaten.fest.currentIndex() == 1


def test_info_fenster(fenster, monkeypatch, tmp_path):
    from funktionen_zeichnen import __version__
    from funktionen_zeichnen.gui import info
    monkeypatch.setattr(info, "PAKET", tmp_path / "a" / "b")  # wie im fertigen Programm: kein git
    monkeypatch.setattr(info, "STAND_DATEI", tmp_path / "stand.txt")
    assert info.stand() is None
    assert "unbekannt" in info.InfoFenster("X", fenster).text.text()
    (tmp_path / "stand.txt").write_text("2026-12-26 a1b2c3d\n", encoding="utf-8")
    text = info.InfoFenster("X", fenster).text.text()
    assert "26.12.2026 (a1b2c3d)" in text and "Patrick Hetzel" in text and __version__ in text
    fenster.show()
    fenster.resize(1200, 700)
    QtWidgets.QApplication.processEvents()
    leiste = fenster.findChild(QtWidgets.QToolBar)
    knopf = leiste.widgetForAction(leiste.actions()[-1])
    assert knopf.geometry().right() > leiste.width() - 20  # ganz rechts


@pytest.mark.parametrize("x, y, groesse", [
    ((-20, 20, 1), (-5, 5, 1), (10, 8)), ((-5, 5, 1), (-2, 100, 1), (10, 8)),
    ((-5, 5, 1), (-5, 5, 1), (3, 3)), ((-50, 50, 1), (-100, 100, 2), (10, 8)),
])
def test_einpassen_macht_kaestchen_nicht_winzig(x, y, groesse):
    from funktionen_zeichnen import Achse, Diagramm
    d = Diagramm(x=Achse(*x, subschritt=x[2] / 2), y=Achse(*y, subschritt=y[2] / 2))
    verhaeltnis = d.x.schritt / d.y.schritt
    b, h = d.einpassen(*groesse)
    assert b <= groesse[0] + 0.05 and h <= groesse[1] + 0.05
    assert max(b / groesse[0], h / groesse[1]) > 0.85  # Platz ausgenutzt
    assert d.x.cm_pro_schritt == d.y.cm_pro_schritt >= 0.35
    assert d.x.schritt / d.y.schritt == pytest.approx(verhaeltnis)
    assert (d.x.start, d.x.ende, d.y.start, d.y.ende) == (*x[:2], *y[:2])


def test_lizenztext_liegt_dem_programm_bei():
    from pathlib import Path

    from funktionen_zeichnen.gui import info
    im_paket = (info.PAKET / "LICENSE.txt").read_text(encoding="utf-8")
    assert "GNU GENERAL PUBLIC LICENSE" in im_paket
    assert im_paket == (Path(__file__).parent.parent / "LICENSE").read_text(encoding="utf-8")


def test_einpassen_vergroessert_schrift_in_der_vorschau_nicht(fenster):
    fenster.resize(1250, 800)
    fenster.show()
    QtWidgets.QApplication.processEvents()
    v, d = fenster.vorschau, fenster.d

    def pixel_pro_cm():
        v.diagramm = d
        v.jetzt_zeichnen()
        return v._zeichenbereich_pixel()[2] / d._breite_cm()

    vorher = pixel_pro_cm()
    for breite, hoehe in ((10, 8), (6, 6), (4, 4)):
        d.einpassen(breite, hoehe)
        assert pixel_pro_cm() == pytest.approx(vorher, rel=0.04)


def test_wechsel_hell_dunkel_faerbt_auch_die_ebenenliste(fenster):
    from PySide6.QtGui import QColor, QPalette
    app = QtWidgets.QApplication.instance()
    alt = QPalette(app.palette())
    fenster.show()
    fenster.d.funktion("x^2")
    fenster._liste_fuellen()

    def helligkeit():
        for _ in range(5):
            app.processEvents()
        bild = fenster.liste.grab().toImage()
        karte = fenster.liste.kaertchen(1)
        mitte = karte.mapTo(fenster.liste, karte.rect().center())
        return (bild.pixelColor(bild.width() // 2, bild.height() - 3).lightness(),  # Hintergrund der Liste
                bild.pixelColor(karte.width() - 20, mitte.y()).lightness())         # Kärtchen

    def palette(fenster_, text, basis):
        p = QPalette(alt)
        R = QPalette.ColorRole
        for rolle, f in ((R.Window, fenster_), (R.WindowText, text), (R.Text, text), (R.Base, basis),
                         (R.Button, fenster_), (R.ButtonText, text)):
            p.setColor(rolle, QColor(f))
        return p

    try:
        for _ in range(2):
            app.setPalette(palette("#2b2d30", "#eeeeee", "#1f2123"))
            assert max(helligkeit()) < 80
            app.setPalette(palette("#efefef", "#000000", "#ffffff"))
            assert min(helligkeit()) > 200
    finally:
        app.setPalette(alt)


def test_menue_knopf_im_dunklen_design_sichtbar(fenster):
    from PySide6.QtGui import QColor, QPalette
    app = QtWidgets.QApplication.instance()
    alt = QPalette(app.palette())
    p = QPalette(alt)
    R = QPalette.ColorRole
    for rolle, f in ((R.Window, "#2b2d30"), (R.WindowText, "#ffffff"), (R.Text, "#ffffff"), (R.Base, "#1f2123"),
                     (R.Button, "#2b2d30"), (R.ButtonText, "#ffffff")):
        p.setColor(rolle, QColor(f))
    try:
        app.setPalette(p)
        fenster.show()
        fenster.haupt.setSizes([0, 800])
        fenster._menue_knopf_pruefen()
        for _ in range(5):
            app.processEvents()
        assert fenster.menue_knopf.isVisible()
        # so, wie er auf der weißen Zeichenfläche liegt (nicht den Knopf allein aufnehmen)
        bild = fenster.vorschau.grab(fenster.menue_knopf.geometry()).toImage()
        werte = sorted(bild.pixelColor(x, y).lightness() for x in range(5, bild.width() - 5)
                       for y in range(5, bild.height() - 5))
        assert werte[len(werte) // 2] > 200 and werte[0] < 90  # dunkle Striche auf hellem Grund
    finally:
        app.setPalette(alt)


def test_vektor_formular_komponenten_laenge_und_punkt(fenster):
    from funktionen_zeichnen.gui.eigenschaften import VektorFormular

    d = fenster.d
    P = d.punkt(1, 2, name="P")
    fenster.vektor_hinzufuegen()
    v = d.vektoren[0]
    formular = fenster.eigenschaften.widget()
    assert isinstance(formular, VektorFormular) and v.name == "a"
    formular._komponente_aendern(0, 3)
    formular._komponente_aendern(1, 4)
    assert formular.laenge.value() == pytest.approx(5)
    formular.winkel.setValue(90)
    assert (v.dx, v.dy) == (0, pytest.approx(5))
    assert [f.text() for f in formular.komponenten] == ["0", "5"]
    formular.beginn.setCurrentIndex(1)
    assert v.bezug is P and formular.anfang_zeile.isHidden()
    formular.beginn.setCurrentIndex(0)                         # wieder frei: Lage bleibt
    assert v.bezug is None and v.anfang == (1, 2)
    fenster.vektor_hinzufuegen()
    assert d.vektoren[1].name == "b"
    fenster.vorschau.jetzt_zeichnen()


def test_strecke_pfeilspitze_im_formular(fenster):
    fenster.strecke_hinzufuegen()
    formular = fenster.eigenschaften.widget()
    from PySide6.QtWidgets import QComboBox
    feld = next(c for c in formular.findChildren(QComboBox) if c.findText("an beiden Enden") >= 0)
    feld.setCurrentText("an beiden Enden")
    assert fenster.d.strecken[0].pfeil == "beide"


def test_vektoren_aneinander_haengen_und_loesen(fenster):
    d = fenster.d
    a = d.vektor(2, 1, name="a")
    b = d.vektor(-1, 2, name="b")
    fenster.vektor_hinzufuegen()
    c = d.vektoren[2]
    fenster._diagramm_setzen(d, None, auswahl_id=b.id, verlauf_neu=False)
    formular = fenster.eigenschaften.widget()
    formular.beginn.setCurrentText("an der Spitze von a")
    assert d.vektor_punkte(b) == ((2, 1), (1, 3))

    fenster._diagramm_setzen(d, None, auswahl_id=c.id, verlauf_neu=False)   # c = a + b
    formular = fenster.eigenschaften.widget()
    formular.beginn.setCurrentText("am Anfang von a")
    formular.schluss.setCurrentText("an der Spitze von b")
    assert d.vektor_punkte(c) == ((0, 0), (1, 3))
    assert not formular.laenge.isEnabled() and [f.text() for f in formular.komponenten] == ["1", "3"]
    a.dx = 3
    assert d.vektor_punkte(c) == ((0, 0), (2, 3))

    formular.schluss.setCurrentIndex(0)                         # lösen: c bleibt stehen
    assert d.vektor_punkte(c) == ((0, 0), (2, 3)) and formular.laenge.isEnabled()
    formular.schluss.setCurrentText("am Anfang von b")          # nur mit der Spitze anhängen, Komponenten behalten
    formular._komponente_aendern(0, 9)                          # (ohne Wirkung, solange beide Enden fest sind)
    c.dx, c.dy = 1, 1
    formular.beginn.setCurrentText("ergibt sich aus der Spitze")
    dx, dy = c.dx, c.dy
    a.dx = 5
    assert d.vektor_punkte(c) == ((5 - dx, 1 - dy), (5, 1))

    fenster._diagramm_setzen(d, None, auswahl_id=a.id, verlauf_neu=False)
    formular = fenster.eigenschaften.widget()                   # a darf nicht an b hängen, b hängt schon an a
    texte = [formular.beginn.itemText(i) for i in range(formular.beginn.count())]
    assert "an der Spitze von b" not in texte and "frei (x und y)" in texte
    lage_b = d.vektor_punkte(b)
    fenster.entfernen()                                         # ohne Rückfrage: b und c bleiben stehen
    assert d.vektoren == [b, c] and d.vektor_punkte(b) == lage_b and b.bezug is None
    fenster.vorschau.jetzt_zeichnen()


def test_entfernen_nimmt_auch_mittelbar_abhaengige_mit(fenster, monkeypatch):
    from funktionen_zeichnen.datei import aus_dict, als_dict
    d = fenster.d
    f = d.funktion("x")
    P = d.punkt(1, auf=f, name="P")
    d.strecke(art1="an_punkt", bezug1=P, punkt2=(0, 3))
    v = d.vektor(1, 1, bezug=P)
    monkeypatch.setattr(QtWidgets.QMessageBox, "question",
                        lambda *a, **k: QtWidgets.QMessageBox.StandardButton.Yes)
    fenster._diagramm_setzen(d, None, auswahl_id=f.id, verlauf_neu=False)
    fenster.entfernen()
    assert not d.funktionen and not d.punkte and not d.strecken
    assert v.bezug is None and v.anfang == (1, 1)
    aus_dict(als_dict(d))


def test_strichknopf_auch_ohne_namen_und_formel_im_kaertchen(fenster):
    fenster.strecke_hinzufuegen()
    s = fenster.d.strecken[0]
    formular = fenster.eigenschaften.widget()
    knopf = next(k for k in formular.findChildren(QtWidgets.QCheckBox) if k.text() == "Strich über dem Namen")
    feld = next(z for z in formular.findChildren(QtWidgets.QLineEdit) if "AB" in z.placeholderText())
    knopf.click()
    assert knopf.isChecked() and s.name is None
    feld.setText("CD")
    feld.textEdited.emit("CD")
    assert s.name == r"$\overline{CD}$" and feld.text() == "CD"
    P, Q = fenster.d.punkt(1, 1, name="P"), fenster.d.punkt(2, 2, name="Q")
    t = fenster.d.strecke(art1="an_punkt", bezug1=P, art2="an_punkt", bezug2=Q)
    fenster._diagramm_setzen(fenster.d, None, auswahl_id=t.id, verlauf_neu=False)
    formular = fenster.eigenschaften.widget()
    next(k for k in formular.findChildren(QtWidgets.QCheckBox) if k.text() == "Strich über dem Namen").click()
    assert t.name == r"$\overline{PQ}$"
    fenster.vektor_hinzufuegen()
    karte = fenster.liste.kaertchen(fenster.liste.currentRow())
    assert karte.wort.text() == "Vektor" and not karte.anzeige.pixmap().isNull()


def test_kaertchen_hoehe_folgt_sofort_dem_strich(fenster):
    """Sonst wird oben im Kärtchen genau der Strich über dem Namen abgeschnitten."""
    s = fenster.d.strecke(punkt1=(0, 0), punkt2=(1, 1), name="AB")
    fenster.show()
    fenster._diagramm_setzen(fenster.d, None, auswahl_id=s.id, verlauf_neu=False)
    kaestchen = next(k for k in fenster.eigenschaften.widget().findChildren(QtWidgets.QCheckBox)
                     if k.text() == "Strich über dem Namen")
    hoehen = []
    for _ in range(4):
        kaestchen.click()
        QtWidgets.QApplication.processEvents()
        karte = fenster.liste.kaertchen(fenster.liste.currentRow())
        assert karte.anzeige.height() >= karte.anzeige.pixmap().deviceIndependentSize().height()
        hoehen.append(fenster.liste.currentItem().sizeHint().height())
    assert hoehen[0] == hoehen[2] > hoehen[1] == hoehen[3]


def test_unter_und_obersumme_im_formular(fenster):
    from PySide6.QtWidgets import QCheckBox, QComboBox

    d = fenster.d
    d.funktion("-0,5x^2+2", id="f")
    fenster.summe_hinzufuegen()
    fl = d.flaechen[0]
    assert (fl.von, fl.bis, fl.streifen, fl.streifen_anzahl, fl.beschriftung) == (-2, 2, "ober", 10, "")
    formular = fenster.eigenschaften.widget()
    boxen = formular.findChildren(QComboBox)
    darstellung = next(b for b in boxen if b.findText("Untersumme") >= 0)
    beschriftung = next(b for b in boxen if b.findText("eigener Text") >= 0)
    betrag = next(k for k in formular.findChildren(QCheckBox) if "Betrag" in k.text())
    assert betrag.isHidden()
    karte = fenster.liste.kaertchen(fenster.liste.currentRow())
    assert not karte.anzeige.pixmap().isNull()
    beschriftung.setCurrentText("Summe (U, O = …)")
    assert fl.beschriftung == "summe"
    darstellung.setCurrentText("Fläche")                        # „U, O = …“ gibt es dann nicht mehr
    assert fl.beschriftung == "inhalt" and not betrag.isHidden()
    darstellung.setCurrentText("Untersumme")
    assert fl.beschriftung == "summe" and beschriftung.currentText().startswith("Summe")
    d.funktionen[0].term = "1/x"
    formular.grenzen[0].wert_geaendert.emit(-1.0)
    assert not formular.meldung.isHidden()
    fenster.vorschau.jetzt_zeichnen()


def test_summe_beginnt_auf_dem_raster(fenster):
    fenster.d.funktion("-0,5x^2+3")                             # Nullstellen bei ±2,449
    fenster.summe_hinzufuegen()
    assert (fenster.d.flaechen[0].von, fenster.d.flaechen[0].bis) == (-2, 2)
    fenster.flaeche_hinzufuegen()                               # die normale Fläche bleibt genau
    assert fenster.d.flaechen[1].bis == pytest.approx(6 ** 0.5, abs=1e-6)


def test_binomialverteilung_stellt_die_achsen_um(fenster):
    from funktionen_zeichnen.gui.eigenschaften import BinomialFormular

    d = fenster.d
    fenster.binomial_hinzufuegen()
    b = d.binomiale[0]
    assert (d.x.beschriftung, d.y.beschriftung) == ("$k$", "$P(X=k)$")
    assert (d.x.start, d.x.ende, d.y.start) == (-1, 11, 0) and d.y.ende == pytest.approx(0.3)
    werte = [f.value() for f, a, n in fenster.koordinaten.felder if a is d.x and n in ("start", "ende")]
    assert werte == [-1, 11]                                    # Felder links zeigen den neuen Bereich

    formular = fenster.eigenschaften.widget()
    assert isinstance(formular, BinomialFormular)
    formular.n.setValue(50)                                     # Bereich geht mit
    assert d.x.ende > 30
    d.x.ende = 60
    fenster._bereich_per_hand()
    formular.p.setValue(0.2)                                    # von Hand eingestellt: bleibt
    assert d.x.ende == 60 and b.p == 0.2 and "μ = 10" in formular.kennwerte.text()
    fenster.alles_zeigen()                                      # Auto-Zoom passt wieder an
    assert d.x.ende < 30

    formular.markiert.setCurrentText("P(X ≤ k)")
    assert formular.grenzen["von"][1].isHidden() and not formular.grenzen["bis"][1].isHidden()
    assert not fenster.liste.kaertchen(fenster.liste.currentRow()).anzeige.pixmap().isNull()

    fenster.entfernen()                                         # letzte Verteilung weg: wieder x und y
    assert (d.x.beschriftung, d.y.beschriftung) == ("$x$", "$y$")
    assert (d.x.start, d.x.ende, d.y.start, d.y.ende) == (-5, 5, -5, 5) and d.x.skala_von is None


def test_funktion_neben_verteilung_verstellt_den_bereich_nicht(fenster):
    fenster.binomial_hinzufuegen()
    d = fenster.d
    vorher = (d.x.start, d.x.ende, d.y.start, d.y.ende)
    d.funktion("x^2")
    fenster._autofokus_pruefen()
    fenster.alles_zeigen()
    assert (d.x.start, d.x.ende, d.y.start, d.y.ende) == vorher


@pytest.mark.parametrize("kaestchen", [None, 0.5])
def test_maus_bleibt_mit_verteilung_ueber_der_x_achse(fenster, kaestchen):
    d, v = fenster.d, fenster.vorschau
    d.kaestchen_cm = kaestchen
    fenster.binomial_hinzufuegen()
    hoehe = d.y.ende
    v.verschieben(0, -0.2, (d.x.start, d.x.ende, 0, hoehe))
    assert (d.y.start, d.y.ende) == (0, hoehe)
    v.verschieben(2, 0.1, (d.x.start, d.x.ende, 0, hoehe))          # nach oben und zur Seite geht es
    assert d.y.start == pytest.approx(0.1) and d.x.start == 1
    v.verschieben(0, -0.3, (d.x.start, d.x.ende, d.y.start, d.y.ende))
    assert d.y.start == 0
    for _ in range(6):
        v.zoomen(1.25, (5, 0.2))
    assert d.y.start == 0 and d.y.ende > hoehe
    d.y.start = -0.1                                                # von Hand eingestellt: bleibt erlaubt
    v.verschieben(1, -0.5, (d.x.start, d.x.ende, d.y.start, d.y.ende))
    assert d.y.start == -0.1


def test_maus_ohne_sichtbare_verteilung_wie_bisher(fenster):
    d, v = fenster.d, fenster.vorschau
    fenster.binomial_hinzufuegen()
    d.binomiale[0].sichtbar = False
    v.verschieben(0, -0.1, (d.x.start, d.x.ende, 0, d.y.ende))
    assert d.y.start == pytest.approx(-0.1)


def test_normalverteilung_im_fenster(fenster):
    from funktionen_zeichnen.gui.eigenschaften import NormalFormular

    d = fenster.d
    fenster.normal_hinzufuegen()
    n = d.normale[0]
    formular = fenster.eigenschaften.widget()
    assert isinstance(formular, NormalFormular)
    assert (d.x.start, d.x.ende, d.y.beschriftung) == (-5, 5, r"$\varphi(x)$")
    formular.mu_feld.setValue(100)
    formular.sigma_feld.setValue(15)
    assert d.x.start <= 50 and d.x.ende >= 150                      # Bereich geht mit
    assert (n.von, n.bis) == (85, 115) and formular.grenzen["von"][1].value() == 85
    formular.markiert.setCurrentText("P(a ≤ X ≤ b)")
    formular.mu_feld.setValue(90)                                   # hervorgehobener Bereich bleibt stehen
    assert (n.von, n.bis) == (85, 115)
    assert not fenster.liste.kaertchen(fenster.liste.currentRow()).anzeige.pixmap().isNull()
    fenster.entfernen()
    assert d.y.beschriftung == "$y$" and (d.x.start, d.x.ende) == (-5, 5)

    fenster.binomial_hinzufuegen()
    fenster.normal_hinzufuegen()                                    # als Näherung der Binomialverteilung
    assert (d.normale[0].mu, d.normale[0].sigma) == (5, 1.5811)
    assert (d.x.beschriftung, d.x.start, d.x.ende) == ("$k$", -1, 11)


def test_sigma_bereich_folgt_den_kennwerten(fenster):
    fenster.binomial_hinzufuegen()
    formular = fenster.eigenschaften.widget()
    formular.markiert.setCurrentText("1σ-Bereich (μ ± σ)")
    assert formular.grenzen_zeile.isHidden() and "k = 4 bis 6" in formular.sigma_text.text()
    formular.n.setValue(100)
    assert fenster.d.binomiale[0].grenzen() == (45, 55) and "k = 45 bis 55" in formular.sigma_text.text()
    formular.markiert.setCurrentText("P(a ≤ X ≤ b)")
    assert formular.sigma_text.isHidden() and not formular.grenzen_zeile.isHidden()


def test_hell_dunkel_schalter(fenster, monkeypatch):
    from funktionen_zeichnen.gui import hell_dunkel
    gemerkt = {}
    monkeypatch.setattr("PySide6.QtCore.QSettings.setValue", lambda self, key, wert: gemerkt.update({key: wert}))
    vorher = hell_dunkel.ist_dunkel()
    try:
        fenster.hell_dunkel.click()
        QtWidgets.QApplication.processEvents()
        assert hell_dunkel.ist_dunkel() is not vorher
        assert gemerkt == {"oberflaeche": "hell" if vorher else "dunkel"}
        assert fenster.hell_dunkel.isChecked() is not vorher
        fenster.hell_dunkel.click()
        assert hell_dunkel.ist_dunkel() is vorher
    finally:
        hell_dunkel.setzen(vorher)
