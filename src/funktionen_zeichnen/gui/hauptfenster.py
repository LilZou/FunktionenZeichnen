"""Hauptfenster: Koordinatensystem, Ebenenliste, Eigenschaften und Live-Vorschau."""

from __future__ import annotations

import math
import os
import re
import sys
from pathlib import Path

import tomllib

from PySide6.QtCore import (QByteArray, QEvent, QLibraryInfo, QLocale, QMimeData, QSettings, QSize, Qt,
                            QTimer, QTranslator)
from PySide6.QtGui import QAction, QGuiApplication, QIcon, QImage, QKeySequence, QPalette, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QAbstractItemView,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from .. import autofokus
from ..datei import DateiFehler, aus_dict, laden, speichern_toml, toml_text
from ..diagramm import (Achse, Bereich, Binomial, binomial_text, Diagramm, Flaeche, Text, bereich_text, Funktion, Kreis, Normal, Punkt, Steigungsdreieck, Strecke, Vektor, Verteilung, Winkel,
                        FARBEN, _gerade_m_b, _wert_formel, flaechen_text, normal_text, zahl_text)
from ..term import bezug_muster
from .eingaben import GriffSplitter
from .eigenschaften import FunktionFormular, KoordinatenFormular, formular_fuer
from .hell_dunkel import Schalter, anwenden, stile_auffrischen
from .info import InfoFenster
from .kaertchen import Kaertchen, KaertchenListe
from .symbole import symbol
from .vorschau import Vorschau, pruefe_groesse

PROGRAMM = "Funktionen zeichnen"

# auffälliger Knopf für den ersten Schritt („+ Funktion“)
_HAUPTKNOPF = """
QPushButton { background: #2f7dc4; color: white; font-weight: bold; border: 1px solid #2769a6; border-radius: 4px; }
QPushButton:hover { background: #3b8bd4; }
QPushButton:pressed { background: #2769a6; }
QPushButton:focus { border: 2px solid #174a78; }
"""

_GRIECHISCH = {"alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varphi": "φ",
               "phi": "φ", "psi": "ψ", "omega": "ω"}


def lesbar(text: str | None) -> str:
    """Formel-Beschriftung für die Liste vereinfachen: '$K_f$' → 'K_f', '$\\alpha$' → 'α'."""
    if not text:
        return ""
    # \overline{AB} → A̅B̅ (Strich über jedem Zeichen)
    text = re.sub(r"\\overline\{([^}]*)\}", lambda m: "".join(z + "\u0305" for z in m.group(1)), text)
    text = re.sub(r"\\vec(?![a-zA-Z])|\\overset\{\\(?:long)?rightarrow\}", "", text)
    text = re.sub(r"\\([a-zA-Z]+)", lambda m: _GRIECHISCH.get(m.group(1), m.group(1)), text)
    return text.replace("$", "").replace("{", "").replace("}", "")


def anzeige_name(e) -> str:
    feste = {"gitter": "Gitter", "achsen": "Achsen", "zahlen": "Zahlen an den Achsen",
             "achsentitel": "Achsenbeschriftung"}
    if isinstance(e, str):
        return feste[e]
    if isinstance(e, Funktion):
        if isinstance(e.term, str) and e.id and e.id[0].isupper() and e.term.replace(" ", "") == f"{e.id}(x)":
            return f"{e.id}(x) – Stammfunktion von {e.id[0].lower() + e.id[1:]}"
        return f"{e.id}(x) = {e.term}"
    if isinstance(e, Punkt):
        return f"Punkt {lesbar(e.name) or e.id}"
    if isinstance(e, Steigungsdreieck):
        return f"Steigungsdreieck an {e.funktion.id}"
    if isinstance(e, Winkel):
        return f"Winkel {lesbar(e.beschriftung) or e.id}"
    if isinstance(e, Kreis):
        return f"Kreis {lesbar(e.name) or e.id}"
    if isinstance(e, Strecke):
        return f"Strecke {lesbar(e.name) or e.id}"
    if isinstance(e, Vektor):
        return f"Vektor {lesbar(e.name) or e.id}"
    if isinstance(e, Flaeche):
        return flaechen_text(e)
    if isinstance(e, Binomial):
        return binomial_text(e)
    if isinstance(e, Normal):
        return normal_text(e)
    if isinstance(e, Text):
        return f"Text „{lesbar(e.text)}“"
    if isinstance(e, Bereich):
        return bereich_text(e)
    return str(e)


def neues_diagramm() -> Diagramm:
    return Diagramm(x=Achse(-5, 5, subschritt=0.5), y=Achse(-5, 5, subschritt=0.5))


class Hauptfenster(QMainWindow):
    def __init__(self):
        super().__init__()
        self.einstellungen = QSettings("funktionen-zeichnen", "funktionen-zeichnen")
        anwenden(self.einstellungen)
        self.d: Diagramm = self._neues_diagramm()
        self.pfad: Path | None = None
        self.geaendert = False
        self._koordinaten_offen = True
        self._verlauf: list[str] = []  # Zustände als TOML-Text für Rückgängig/Wiederholen
        self._verlauf_pos = -1
        self._gespeichert = ""
        self._verlauf_timer = QTimer(self, singleShot=True, interval=400)
        self._verlauf_timer.timeout.connect(self._verlauf_merken)
        # Autofokus erst nach einer Tipp-Pause prüfen, sonst springt das Bild bei jedem Zeichen
        self._autofokus_timer = QTimer(self, singleShot=True, interval=900)
        self._autofokus_timer.timeout.connect(self._autofokus_pruefen)

        self._werkzeugleiste()

        # linke Seite: Koordinatensystem, Ebenen, Eigenschaften
        self.koordinaten_platz = QVBoxLayout()
        self.liste = KaertchenListe()
        self.liste.currentRowChanged.connect(self._auswahl_geaendert)
        self.liste.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.liste.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.liste.model().rowsMoved.connect(lambda *_: QTimer.singleShot(0, self._nach_ziehen))
        self.liste.itemChanged.connect(self._haekchen_geaendert)
        entf = QShortcut(QKeySequence.StandardKey.Delete, self.liste)
        entf.setContext(Qt.ShortcutContext.WidgetShortcut)
        entf.activated.connect(self.entfernen)
        self.knopf_funktion = QPushButton("+  Funktion")
        self.knopf_funktion.setToolTip("Neue Funktion (Strg+F)")
        self.knopf_funktion.setStyleSheet(_HAUPTKNOPF)
        self.knopf_funktion.clicked.connect(self.funktion_hinzufuegen)
        self.knopf_element = QPushButton("+  Element")
        self.knopf_element.setToolTip("Punkt, Strecke, Vektor, Winkel, Fläche, Text …")
        self.knopf_element.setMenu(self._element_menue())
        hinzufuegen = QHBoxLayout()
        for k in (self.knopf_funktion, self.knopf_element):
            k.setMinimumHeight(34)
            k.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            hinzufuegen.addWidget(k, 1)
        knoepfe = QHBoxLayout()
        self.knopf_entfernen = QPushButton("Entfernen")
        self.knopf_entfernen.clicked.connect(self.entfernen)
        self.knopf_hoch = QPushButton("▲")
        self.knopf_hoch.setToolTip("Ebene weiter nach vorne (wird über den anderen gezeichnet)")
        self.knopf_hoch.clicked.connect(lambda: self._verschieben(+1))
        self.knopf_runter = QPushButton("▼")
        self.knopf_runter.setToolTip("Ebene weiter nach hinten")
        self.knopf_runter.clicked.connect(lambda: self._verschieben(-1))
        knoepfe.addWidget(self.knopf_entfernen)
        knoepfe.addStretch()
        for k in (self.knopf_hoch, self.knopf_runter):
            k.setFixedWidth(36)
            knoepfe.addWidget(k)

        ebenen = QWidget()
        ebenen_layout = QVBoxLayout(ebenen)
        ebenen_layout.setContentsMargins(0, 0, 0, 0)
        titel = QLabel("<b>Ebenen</b> (oben = vorne)")
        # kurz und ohne Einfluss auf die Mindestbreite der linken Seite (unter Windows brach der lange
        # Text nicht um)
        titel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        titel.setToolTip("Kärtchen am Griff ⋮⋮ ziehen, um die Reihenfolge zu ändern.\n"
                         "Doppelklick auf eine Funktion: Term bearbeiten.")
        ebenen_layout.addLayout(hinzufuegen)
        ebenen_layout.addSpacing(4)
        ebenen_layout.addWidget(titel)
        ebenen_layout.addWidget(self.liste)
        ebenen_layout.addLayout(knoepfe)
        ebenen_layout.addSpacing(4)  # etwas Luft zwischen den Knöpfen und dem Griff darunter

        self.eigenschaften = QScrollArea()
        self.eigenschaften.setWidgetResizable(True)

        unten = GriffSplitter(Qt.Orientation.Vertical)
        unten.addWidget(ebenen)
        unten.addWidget(self.eigenschaften)
        unten.setSizes([300, 330])

        links = QWidget()
        links_layout = QVBoxLayout(links)
        links_layout.addLayout(self.koordinaten_platz)
        links_layout.addWidget(unten, 1)

        self.vorschau = Vorschau()
        self.vorschau.bereich_geaendert.connect(self._bereich_per_maus)
        self.vorschau.hinweis_knopf.connect(self.alles_zeigen)
        self.vorschau.hinweis_weg.connect(self._hinweis_verwerfen)
        haupt = GriffSplitter()
        haupt.addWidget(links)
        haupt.addWidget(self.vorschau)
        haupt.setStretchFactor(1, 1)
        haupt.setSizes([430, 700])
        # die linke Seite darf ganz weggeschoben werden – dann holt ☰ oben links sie zurück
        haupt.setCollapsible(0, True)
        haupt.griff_doppelklick.connect(self._ideale_breite)
        haupt.handle(1).setToolTip("Ziehen: Breite ändern · Doppelklick: passende Breite")
        self.haupt = haupt
        self.menue_knopf = QToolButton(self.vorschau)
        self.menue_knopf.setText("☰")
        self.menue_knopf.setToolTip("Einstellungen wieder einblenden")
        self.menue_knopf.setFixedSize(34, 30)
        # feste Farben: Die Zeichenfläche ist immer weiß, im dunklen Design wäre die Schrift dort unsichtbar
        self.menue_knopf.setStyleSheet(
            "QToolButton { font-size: 18px; color: #1a1a1a; background: #f0f0f0;"
            " border: 1px solid #b0b0b0; border-radius: 4px; }"
            "QToolButton:hover { background: #dcebfa; border-color: #1f66a8; }")
        self.menue_knopf.move(6, 6)
        self.menue_knopf.clicked.connect(self._links_einblenden)
        self.menue_knopf.hide()
        haupt.splitterMoved.connect(lambda *_: self._menue_knopf_pruefen())
        self.setCentralWidget(haupt)
        # bei stark vergrößerter Anzeige ist rechnerisch weniger Platz: nie größer als der Bildschirm
        platz = self.screen().availableGeometry().size()
        self.resize(min(1250, platz.width() - 20), min(800, platz.height() - 50))

        self._diagramm_setzen(self.d, None)
        self._farben_auffrischen()

    def _menue_knopf_pruefen(self) -> None:
        zu = self.haupt.sizes()[0] == 0
        self.menue_knopf.setVisible(zu)
        if zu:
            self.menue_knopf.raise_()

    def _neues_diagramm(self) -> Diagramm:
        """Neues Diagramm mit der zuletzt gewählten festen Kästchengröße (falls gewählt)."""
        d = neues_diagramm()
        try:
            cm = float(self.einstellungen.value("kaestchen_cm", 0) or 0)
        except (TypeError, ValueError):
            cm = 0
        if 0.1 <= cm <= 5:
            d.kaestchen_cm = cm
            d.kaestchen_anwenden()
        return d

    def _groesse_geaendert(self) -> None:
        self.einstellungen.setValue("kaestchen_cm", self.d.kaestchen_cm or 0)
        self.vorschau.massstab_vergessen()
        self._etwas_geaendert()

    def _ideale_breite(self) -> None:
        """Doppelklick auf den Griff: linke Seite gerade so breit, dass nichts waagrecht scrollt."""
        links, formular = self.haupt.widget(0), self.eigenschaften.widget()
        breite = links.minimumSizeHint().width()
        if formular is not None:
            raender = links.layout().contentsMargins()
            breite = max(breite, formular.minimumSizeHint().width() + 2 * self.eigenschaften.frameWidth()
                         + self.eigenschaften.verticalScrollBar().sizeHint().width()
                         + raender.left() + raender.right() + 4)
        gesamt = self.haupt.width() - self.haupt.handleWidth()
        self.haupt.setSizes([breite, max(gesamt - breite, 100)])
        self._menue_knopf_pruefen()

    def _links_einblenden(self) -> None:
        links = self.haupt.widget(0)
        breite = max(links.minimumSizeHint().width(), 340)
        self.haupt.setSizes([breite, max(self.haupt.width() - breite - self.haupt.handleWidth(), 100)])
        self._menue_knopf_pruefen()

    # ------------------------------------------------------------------ Aufbau

    def _element_menue(self) -> QMenu:
        menue = QMenu(self)
        menue.setToolTipsVisible(True)
        self._menue_ueberschriften: list[QLabel] = []
        gruppen = (
            ("Punkte und Formen", (
                ("Punkt (frei oder auf einer Funktion)", self.punkt_hinzufuegen),
                ("Strecke (auch mit Pfeilspitze)", self.strecke_hinzufuegen),
                ("Vektor", self.vektor_hinzufuegen),
                ("Kreis", self.kreis_hinzufuegen),
                ("Einheitskreis links der y-Achse", self.einheitskreis_hinzufuegen))),
            ("An einer Funktion", (
                ("Steigungsdreieck", self.dreieck_hinzufuegen),
                ("Fläche (Integral)", self.flaeche_hinzufuegen),
                ("Unter- und Obersumme", self.summe_hinzufuegen))),
            ("Winkel", (
                ("Schnittwinkel mit der x-Achse", self.steigungswinkel_hinzufuegen),
                ("Schnittwinkel zweier Geraden", self.schnittwinkel_hinzufuegen),
                ("Winkel am Kreis", self.kreiswinkel_hinzufuegen),
                ("Freier Winkel", self.freier_winkel_hinzufuegen))),
            ("Stochastik", (
                ("Binomialverteilung", self.binomial_hinzufuegen),
                ("Normalverteilung", self.normal_hinzufuegen))),
            ("Beschriften und markieren", (
                ("Text", self.text_hinzufuegen),
                ("Hilfslinien / Bereich markieren", self.bereich_hinzufuegen))),
        )
        for titel, eintraege in gruppen:
            # eigene Überschrift statt addSection(): die zeigt unter Windows nur einen Strich
            ueberschrift = QLabel(titel)
            ueberschrift.setContentsMargins(8, 6, 8, 2)
            self._menue_ueberschriften.append(ueberschrift)
            kopf = QWidgetAction(menue)
            kopf.setDefaultWidget(ueberschrift)
            kopf.setEnabled(False)  # mit den Pfeiltasten überspringen
            menue.addAction(kopf)
            for text, funktion in eintraege:
                menue.addAction("   " + text, funktion)
        return menue

    def _werkzeugleiste(self) -> None:
        leiste = QToolBar("Datei")
        leiste.setMovable(False)
        leiste.setIconSize(QSize(24, 24))
        self.addToolBar(leiste)
        # (Text, Tastenkürzel, Funktion, Symbol) – ohne Symbol steht der Text auf dem Knopf
        aktionen = [
            ("Neu", QKeySequence.StandardKey.New, self.neu, "neu"),
            ("Öffnen …", QKeySequence.StandardKey.Open, self.oeffnen, "oeffnen"),
            ("Speichern", QKeySequence.StandardKey.Save, self.speichern, "speichern"),
            # nicht StandardKey.SaveAs: dafür gibt es unter Windows kein Kürzel
            ("Speichern unter …", QKeySequence("Ctrl+Shift+S"), self.speichern_unter, "speichern_unter"),
            None,
            ("Rückgängig", QKeySequence.StandardKey.Undo, self.rueckgaengig, "rueckgaengig"),
            ("Wiederholen", QKeySequence.StandardKey.Redo, self.wiederholen, "wiederholen"),
            None,
            ("Exportieren …", QKeySequence("Ctrl+E"), self.exportieren, None),
            ("Kopieren", QKeySequence("Ctrl+Shift+C"), self.kopieren, None),
            ("Auto-Zoom", QKeySequence("Ctrl+Shift+A"), self.alles_zeigen, None),
        ]
        self._symbol_aktionen: dict[str, QAction] = {}
        for eintrag in aktionen:
            if eintrag is None:
                leiste.addSeparator()
                continue
            text, taste, funktion, symbol_name = eintrag
            aktion = QAction(text, self)
            aktion.setShortcut(taste)
            aktion.setToolTip(f"{text.rstrip(' …')} ({QKeySequence(taste).toString(QKeySequence.SequenceFormat.NativeText)})")
            aktion.triggered.connect(funktion)
            leiste.addAction(aktion)
            if symbol_name:
                self._symbol_aktionen[symbol_name] = aktion
            leiste.widgetForAction(aktion).setToolButtonStyle(
                Qt.ToolButtonStyle.ToolButtonIconOnly if symbol_name else Qt.ToolButtonStyle.ToolButtonTextOnly)
        abstand = QWidget()  # schiebt Hell/Dunkel-Schalter und Info-Knopf ganz nach rechts
        abstand.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        leiste.addWidget(abstand)
        self.hell_dunkel = Schalter(self.einstellungen)
        leiste.addWidget(self.hell_dunkel)
        info = QAction("Info", self)
        info.setToolTip("Über dieses Programm")
        info.triggered.connect(self.info_zeigen)
        leiste.addAction(info)
        leiste.widgetForAction(info).setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self._symbol_aktionen["info"] = info
        self._symbole_setzen()
        # Kürzel ohne eigenen Knopf
        for taste, funktion in (("Ctrl+F", self.funktion_hinzufuegen), ("Ctrl+P", self.punkt_hinzufuegen),
                                ("Ctrl+0", self.vorschau_zuruecksetzen)):
            aktion = QAction(self, shortcut=QKeySequence(taste))
            aktion.triggered.connect(funktion)
            self.addAction(aktion)

    def info_zeigen(self) -> None:
        InfoFenster(PROGRAMM, self).exec()

    def _symbole_setzen(self) -> None:
        for name, aktion in self._symbol_aktionen.items():
            aktion.setIcon(symbol(name, self.palette().color(QPalette.ColorRole.WindowText)))

    def changeEvent(self, event) -> None:  # noqa: N802 – z. B. Wechsel zwischen hellem und dunklem Design
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange and hasattr(self, "_symbol_aktionen"):
            self._symbole_setzen()
            QTimer.singleShot(0, self._farben_auffrischen)  # erst wenn alle Teile die neuen Farben haben

    def _farben_auffrischen(self) -> None:
        stile_auffrischen(self)
        dunkel = self.palette().color(QPalette.ColorRole.Window).lightness() < 128
        for ueberschrift in self._menue_ueberschriften:
            ueberschrift.setStyleSheet(f"color: {'#6cb2f0' if dunkel else '#1f66a8'}; font-weight: bold;")
        self.liste.farben_auffrischen()
        for zeile in range(self.liste.count()):  # Formeln sind Bilder in der Textfarbe
            karte = self.liste.kaertchen(zeile)
            if karte is not None:
                karte.aktualisieren(anzeige_name(karte.element), self.d.ist_sichtbar(karte.element))
        karte = self.liste.kaertchen(self.liste.currentRow())
        if karte is not None and not karte.bearbeitet():
            self._auswahl_geaendert(self.liste.currentRow())
        elif isinstance(formular := self.eigenschaften.widget(), FunktionFormular):
            formular._kf_bild(formular.f.id)  # Formular nicht neu bauen, solange getippt wird

    def koordinaten_neu(self) -> None:
        """Abschnitt „Koordinatensystem“ neu aufbauen (neues Diagramm, Achsen umgestellt)."""
        while self.koordinaten_platz.count():
            alt = self.koordinaten_platz.takeAt(0).widget()
            if alt:
                alt.deleteLater()
        self.koordinaten = KoordinatenFormular(self.d, offen=self._koordinaten_offen)
        self.koordinaten.groesse_geaendert.connect(self._groesse_geaendert)
        self.koordinaten.umgeklappt.connect(self._koordinaten_umgeklappt)
        self.koordinaten.geaendert.connect(self._bereich_per_hand)
        self.koordinaten_platz.addWidget(self.koordinaten)

    def _diagramm_setzen(self, d: Diagramm, pfad: Path | None, auswahl_id: str | None = None,
                         verlauf_neu: bool = True) -> None:
        self.d, self.pfad = d, pfad
        if verlauf_neu:  # neues Diagramm: Autofokus darf; geöffnete Datei: Bereich ist gewollt
            self._bereich_von_hand = pfad is not None
            self._verworfen: set = set()
            self.vorschau.massstab_vergessen()
        self.koordinaten_neu()
        funktionen = d.funktionen
        auswahl = funktionen[-1] if funktionen else "gitter"
        if auswahl_id is not None:
            auswahl = next((e for e in d.ebenen if (e if isinstance(e, str) else e.id) == auswahl_id), auswahl)
        self._liste_fuellen(auswahl=auswahl)
        if verlauf_neu:
            self._verlauf = [toml_text(d)]
            self._verlauf_pos = 0
            self._gespeichert = self._verlauf[0]
            self._markieren(False)
        self.vorschau.zeichnen(d)

    def _koordinaten_umgeklappt(self, offen: bool) -> None:
        self._koordinaten_offen = offen  # bleibt so, auch wenn das Formular neu gebaut wird (Strg+Z)

    def _liste_fuellen(self, auswahl=None) -> None:
        self.liste.blockSignals(True)
        self.liste.clear()
        zeile_auswahl = 0
        for zeile, e in enumerate(reversed(self.d.ebenen)):
            item = QListWidgetItem(anzeige_name(e))
            item.setData(Qt.ItemDataRole.UserRole, e)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            sichtbar = self.d.ist_sichtbar(e)
            item.setCheckState(Qt.CheckState.Checked if sichtbar else Qt.CheckState.Unchecked)
            item.setToolTip("Häkchen entfernen: wird nicht gezeichnet, bleibt aber erhalten")
            self.liste.addItem(item)
            self._kaertchen_anlegen(item, e)
            if e is auswahl or (isinstance(auswahl, str) and e == auswahl):
                zeile_auswahl = zeile
        self.liste.blockSignals(False)
        self.liste.setCurrentRow(zeile_auswahl)
        self._auswahl_geaendert(zeile_auswahl)

    def _kaertchen_anlegen(self, item: QListWidgetItem, e) -> None:
        karte = Kaertchen(e, anzeige_name(e))
        if isinstance(e, Flaeche):
            karte.formel_quelle = lambda fl=e: self._flaechen_formel(fl)
            karte.setToolTip("Fläche mit Integral und Wert")
        elif isinstance(e, Text):  # Text mit Formel ($…$) auch im Kärtchen als Formel
            karte.formel_quelle = lambda t=e: t.text if "$" in t.text else None
        karte.aktualisieren(anzeige_name(e), self.d.ist_sichtbar(e))
        karte.haken.connect(lambda an, it=item: it.setCheckState(
            Qt.CheckState.Checked if an else Qt.CheckState.Unchecked))
        if isinstance(e, Funktion):
            karte.term_geaendert.connect(lambda text, k=karte: self._term_im_kaertchen(k, text))
            karte.fertig.connect(lambda k=karte: self._term_fertig(k))
        self.liste.kaertchen_setzen(item, karte)

    def _flaechen_formel(self, fl) -> str:
        """Integral der Fläche mit Flächeninhalt (bzw. Unter- und Obersumme) – für das Kärtchen."""
        if fl.summe:
            formeln = self.d.summen_formeln(fl)
            return "$" + r"\quad ".join(formeln) + "$" if formeln else ""
        if fl.betrag:
            return self.d.integral_text(fl)[:-1] + rf"\quad A {_wert_formel(self.d.flaecheninhalt(fl))}$"
        return self.d.integral_mit_wert(fl)

    def _formular_fuer_funktion(self, f):
        """Das Eigenschaften-Formular dieser Funktion (vorher auswählen, falls nötig)."""
        formular = self.eigenschaften.widget()
        if not (isinstance(formular, FunktionFormular) and formular.f is f):
            zeile = next(i for i in range(self.liste.count())
                         if self.liste.item(i).data(Qt.ItemDataRole.UserRole) is f)
            self.liste.setCurrentRow(zeile)
            formular = self.eigenschaften.widget()
        return formular

    def _term_im_kaertchen(self, karte: Kaertchen, text: str) -> None:
        formular = self._formular_fuer_funktion(karte.element)
        formular.term.setText(text)
        formular._term_aendern(text)  # prüft wie bisher und meldet Fehler im Formular
        karte.fehler_zeigen(formular.term_fehler.text() if formular.term_fehler.isVisibleTo(formular) else None)

    def _term_fertig(self, karte: Kaertchen) -> None:
        karte.aktualisieren(anzeige_name(karte.element), self.d.ist_sichtbar(karte.element))
        formular = self.eigenschaften.widget()
        if isinstance(formular, FunktionFormular) and formular.f is karte.element:
            formular.term.setText(karte.element.term if isinstance(karte.element.term, str) else "")
            formular._term_aendern(formular.term.text())  # Fehleranzeige zurücksetzen

    def _haekchen_geaendert(self, item: QListWidgetItem) -> None:
        e = item.data(Qt.ItemDataRole.UserRole)
        an = item.checkState() == Qt.CheckState.Checked
        if e is None or self.d.ist_sichtbar(e) == an:
            return  # z. B. beim Ziehen: nichts geändert
        self.d.sichtbar_setzen(e, an)
        if e == "gitter":  # Formular zeigt den Schalter „Gitter anzeigen“ – neu aufbauen
            self._auswahl_geaendert(self.liste.currentRow())
        self._etwas_geaendert()

    def _element(self, zeile: int):
        if zeile < 0:
            return None
        return self.d.ebenen[len(self.d.ebenen) - 1 - zeile]

    def _auswahl_geaendert(self, zeile: int) -> None:
        e = self._element(zeile)
        if e is None:
            return
        formular = formular_fuer(self.d, e)
        formular.geaendert.connect(self._etwas_geaendert)
        if hasattr(formular, "neue_funktion"):
            formular.neue_funktion.connect(self._funktion_aus_term)
        if hasattr(formular, "verteilung_geaendert"):
            formular.verteilung_geaendert.connect(self._verteilung_geaendert)
        for feld in formular.findChildren(QComboBox):  # lange Einträge sollen die Seite nicht breit machen
            feld.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            feld.setMinimumContentsLength(8)
        self.eigenschaften.setWidget(formular)
        for i in range(self.liste.count()):
            karte = self.liste.kaertchen(i)
            if karte is not None:
                karte.setze_ausgewaehlt(i == zeile)
        self.knopf_entfernen.setEnabled(not isinstance(e, str))
        self.knopf_hoch.setEnabled(zeile > 0)
        self.knopf_runter.setEnabled(zeile < self.liste.count() - 1)

    # ------------------------------------------------------------------ Bearbeiten

    def _etwas_geaendert(self) -> None:
        if self.d.kaestchen_cm:  # Schritt oder Unterteilung geändert: Kästchen bleiben gleich groß
            self.d.kaestchen_anwenden()
            self.koordinaten.cm_aktualisieren()
        # alle Einträge auffrischen: Umbenennen von f ändert z. B. auch den Text von g(x) = f(x-2)
        self.liste.blockSignals(True)
        for zeile in range(self.liste.count()):
            item = self.liste.item(zeile)
            e = item.data(Qt.ItemDataRole.UserRole)
            item.setText(anzeige_name(e))
            sichtbar = self.d.ist_sichtbar(e)
            item.setCheckState(Qt.CheckState.Checked if sichtbar else Qt.CheckState.Unchecked)
            karte = self.liste.kaertchen(zeile)
            if karte is not None:
                karte.aktualisieren(anzeige_name(e), sichtbar)
                item.setSizeHint(karte.sizeHint())
        self.liste.blockSignals(False)
        self._markieren(True)
        self.vorschau.zeichnen(self.d)
        self._verlauf_timer.start()
        self._autofokus_timer.start()

    def _bereich_per_hand(self) -> None:
        self._bereich_von_hand = True
        self._etwas_geaendert()

    # ------------------------------------------------------------------ Autofokus

    def _sichtbare_funktionen(self) -> list[Funktion]:
        ergebnis = []
        for f in self.d.funktionen:
            if not f.sichtbar:
                continue
            try:
                self.d.werte(f)
            except (ValueError, TypeError):
                continue
            ergebnis.append(f)
        return ergebnis

    def _sichtbare_verteilungen(self) -> list[Verteilung]:
        return [v for v in self.d.verteilungen if v.sichtbar]

    def _autofokus_pruefen(self) -> None:
        """Nach einer Tipp-Pause: Liegen Funktionen außerhalb? Bei der ersten Funktion gleich anpassen."""
        if self._sichtbare_verteilungen():  # der Bereich richtet sich nach der Verteilung
            self.vorschau.hinweis(None)
            return
        funktionen = self._sichtbare_funktionen()
        schlecht = [f for f in funktionen if not autofokus.gut_sichtbar(self.d, f)]
        if not schlecht:
            self.vorschau.hinweis(None)
            return
        if len(funktionen) == 1 and not self._bereich_von_hand:
            if self._bereich_anpassen(funktionen):
                self.vorschau.hinweis(f"Bereich an {funktionen[0].id} angepasst – Strg+Z macht das rückgängig.")
                return
        offen = [f for f in schlecht if (f.id, f.term) not in self._verworfen]
        if not offen:
            self.vorschau.hinweis(None)
            return
        v = autofokus.vorschlag(self.d, offen)
        if v is not None and (v.x_start, v.x_ende, v.x_schritt, v.y_start, v.y_ende, v.y_schritt) == (
                self.d.x.start, self.d.x.ende, self.d.x.schritt, self.d.y.start, self.d.y.ende, self.d.y.schritt):
            self.vorschau.hinweis(None)  # besser geht es nicht: nicht zu etwas raten, das nichts ändert
            return
        namen = ", ".join(f.id for f in offen)
        text = (f"{namen} liegt außerhalb des Bereichs oder ist kaum zu sehen."
                if len(offen) == 1 else f"{namen} liegen außerhalb des Bereichs oder sind kaum zu sehen.")
        self.vorschau.hinweis(text, "Bereich anpassen")

    def _hinweis_verwerfen(self) -> None:
        """× gedrückt: für diese Terme nicht mehr nachfragen."""
        for f in self._sichtbare_funktionen():
            if not autofokus.gut_sichtbar(self.d, f):
                self._verworfen.add((f.id, f.term))

    def _bereich_anpassen(self, funktionen) -> bool:
        cm_vorher = (self.d.x.cm_pro_schritt, self.d.y.cm_pro_schritt)
        self.vorschau.massstab_zuruecksetzen(self.d)
        cm_neu = (self.d.x.cm_pro_schritt, self.d.y.cm_pro_schritt)
        v = autofokus.vorschlag(self.d, funktionen)
        if v is None:
            self.d.x.cm_pro_schritt, self.d.y.cm_pro_schritt = cm_vorher
            return False
        vorher = (self.d.x.start, self.d.x.ende, self.d.x.schritt, self.d.y.start, self.d.y.ende, self.d.y.schritt)
        if cm_neu == cm_vorher and vorher == (v.x_start, v.x_ende, v.x_schritt, v.y_start, v.y_ende, v.y_schritt):
            return False
        teile = [a.schritt / a.subschritt if a.subschritt else None for a in (self.d.x, self.d.y)]
        autofokus.anwenden(self.d, v)
        if self.d.kaestchen_cm:  # gleich viele Kästchen pro Schritt wie bisher, sonst würde das Bild riesig
            for achse, n in zip((self.d.x, self.d.y), teile):
                achse.subschritt = achse.schritt / n if n else None
            self.d.kaestchen_anwenden()
        try:
            pruefe_groesse(self.d)
        except ValueError:  # z. B. extrem schmale Schritte – lieber nichts ändern
            (self.d.x.start, self.d.x.ende, self.d.x.schritt,
             self.d.y.start, self.d.y.ende, self.d.y.schritt) = vorher
            self.d.x.cm_pro_schritt, self.d.y.cm_pro_schritt = cm_vorher
            return False
        self.koordinaten.aktualisieren()
        self._etwas_geaendert()
        return True

    def alles_zeigen(self) -> None:
        """Strg+Umschalt+A: Bereich so wählen, dass alle sichtbaren Funktionen gut zu sehen sind."""
        funktionen = self._sichtbare_funktionen()
        if not funktionen and not self._sichtbare_verteilungen():
            self._hinweis("Es gibt noch keine (sichtbare) Funktion.")
            return
        self._bereich_anpassen(funktionen)
        self.vorschau.hinweis(None)

    def _bereich_per_maus(self) -> None:
        self._bereich_von_hand = True
        self.koordinaten.aktualisieren()
        self._etwas_geaendert()

    def vorschau_zuruecksetzen(self) -> None:
        """Strg+0: Standardbereich −5 … 5 mit Schritt 1."""
        self.vorschau.massstab_zuruecksetzen(self.d)
        for achse in (self.d.x, self.d.y):
            achse.start, achse.ende, achse.schritt = -5, 5, 1
            achse.subschritt, achse.beschriftung_schritt = 0.5, None
        self._bereich_per_maus()

    # ------------------------------------------------------------------ Rückgängig

    def _verlauf_merken(self) -> None:
        try:
            text = toml_text(self.d)
        except Exception:
            return
        if self._verlauf and text == self._verlauf[self._verlauf_pos]:
            return
        del self._verlauf[self._verlauf_pos + 1:]
        self._verlauf.append(text)
        del self._verlauf[:-200]  # höchstens 200 Schritte
        self._verlauf_pos = len(self._verlauf) - 1

    def _verlauf_springen(self, richtung: int) -> None:
        if self._verlauf_timer.isActive():  # letzte Änderung zuerst festhalten
            self._verlauf_timer.stop()
            self._verlauf_merken()
        neu = self._verlauf_pos + richtung
        if not 0 <= neu < len(self._verlauf):
            self.statusBar().showMessage("Nichts mehr rückgängig zu machen" if richtung < 0
                                         else "Nichts zu wiederholen", 2000)
            return
        self._verlauf_pos = neu
        e = self._element(self.liste.currentRow())
        auswahl_id = e if isinstance(e, str) else getattr(e, "id", None)
        d = aus_dict(tomllib.loads(self._verlauf[neu]))
        self._diagramm_setzen(d, self.pfad, auswahl_id=auswahl_id, verlauf_neu=False)
        self._markieren(self._verlauf[neu] != self._gespeichert)
        # wer rückgängig macht, will den Bereich so – nicht gleich wieder automatisch anpassen
        self._autofokus_timer.stop()
        self._bereich_von_hand = True
        self.vorschau.hinweis(None)

    def rueckgaengig(self) -> None:
        self._verlauf_springen(-1)

    def wiederholen(self) -> None:
        self._verlauf_springen(+1)

    def funktion_hinzufuegen(self) -> None:
        f = self.d.funktion("x")
        self._liste_fuellen(auswahl=f)
        self._etwas_geaendert()
        karte = self.liste.kaertchen(self.liste.currentRow())
        if karte is not None:  # gleich lostippen können, wie in GeoGebra
            karte.bearbeiten()

    def _funktion_aus_term(self, name: str, term: str) -> None:
        """Neue Funktion aus „Ableitung / Stammfunktion zeichnen“."""
        belegt = {e.id for e in self.d.ebenen if not isinstance(e, str)}
        f = self.d.funktion(term, id=name if name and name not in belegt else None)
        self._neues_element(f)

    def _neues_element(self, element) -> None:
        self._liste_fuellen(auswahl=element)
        self._etwas_geaendert()

    def _hinweis(self, text: str) -> None:
        QMessageBox.information(self, PROGRAMM, text)

    def _geraden(self) -> list[Funktion]:
        ergebnis = []
        for f in self.d.funktionen:
            try:
                _gerade_m_b(f, self.d.termkontext())
            except (ValueError, TypeError):
                continue
            ergebnis.append(f)
        return ergebnis

    def _runde_stelle(self, anteil: float) -> float:
        """Eine Stelle auf dem x-Raster bei `anteil` des sichtbaren Bereichs."""
        x = self.d.x
        return round((x.start + anteil * (x.ende - x.start)) / x.schritt) * x.schritt

    def punkt_hinzufuegen(self) -> None:
        funktionen = self.d.funktionen
        x = self._runde_stelle(0.6)
        if funktionen:
            p = self.d.punkt(x, auf=funktionen[-1], name=self._freier_punktname())
        else:
            p = self.d.punkt(x, self.d.y.schritt, name=self._freier_punktname())
        self._neues_element(p)

    def _freier_punktname(self) -> str | None:
        vergeben = {e.name for e in self.d.punkte} | {e.id for e in self.d.ebenen if not isinstance(e, str)}
        return next((n for n in "PQRSTUVABCDE" if n not in vergeben), None)

    def dreieck_hinzufuegen(self) -> None:
        funktionen = self.d.funktionen
        if not funktionen:
            self._hinweis("Bitte zuerst eine Funktion anlegen – das Steigungsdreieck sitzt an ihrem Graphen.")
            return
        x1 = self._runde_stelle(0.6)
        self._neues_element(self.d.steigungsdreieck(funktionen[-1], x1, x1 + self.d.x.schritt))

    def steigungswinkel_hinzufuegen(self) -> None:
        for g in reversed(self._geraden()):
            try:
                self._neues_element(self.d.steigungswinkel(g))
                return
            except ValueError:
                continue
        self._hinweis("Dafür wird eine Gerade gebraucht, die nicht waagrecht ist (z. B. 0,5x + 1).")

    def schnittwinkel_hinzufuegen(self) -> None:
        geraden = self._geraden()
        for i, g in enumerate(geraden):
            for h in geraden[i + 1:]:
                try:
                    self._neues_element(self.d.schnittwinkel(g, h, beschriftung="$\\gamma$"))
                    return
                except ValueError:
                    continue
        self._hinweis("Dafür werden zwei Geraden gebraucht, die sich schneiden.")

    def freier_winkel_hinzufuegen(self) -> None:
        s = (self._runde_stelle(0.5), 0.0)
        schritt = self.d.x.schritt
        self._neues_element(self.d.winkel(s, (s[0] + schritt, 0.0), (s[0] + schritt, self.d.y.schritt)))

    def einheitskreis_hinzufuegen(self) -> None:
        """Einheitskreis links der y-Achse; die x-Achse wird nach links verlängert (dort ohne Skala)."""
        from .eigenschaften import platz_fuer_kreis
        k = self.d.kreis(radius=1, links_an_y_achse=True)
        platz_fuer_kreis(self.d, k)
        self._neues_element(k)

    def kreis_hinzufuegen(self) -> None:
        mitte = (self._runde_stelle(0.5), round((self.d.y.start + self.d.y.ende) / 2 / self.d.y.schritt)
                 * self.d.y.schritt)
        self._neues_element(self.d.kreis(mitte, radius=self.d.y.schritt))

    def kreiswinkel_hinzufuegen(self) -> None:
        if not self.d.kreise:
            self._hinweis("Bitte zuerst einen Kreis anlegen.")
            return
        self._neues_element(self.d.kreiswinkel(self.d.kreise[-1], 60, beschriftung="$\\alpha$"))

    def strecke_hinzufuegen(self) -> None:
        punkte = self.d.punkte
        if len(punkte) >= 2:  # Verbindungsstrecke der beiden zuletzt gesetzten Punkte
            p, q = punkte[-2], punkte[-1]
            name = f"{p.name}{q.name}" if p.name and q.name else None
            self._neues_element(self.d.strecke(art1="an_punkt", bezug1=p, art2="an_punkt", bezug2=q, name=name))
            return
        if self.d.kreise:  # am Kreis: Radius zum Punkt bei 60°
            k = self.d.kreise[-1]
            s = self.d.strecke(art1="mitte", kreis1=k, art2="kreis", kreis2=k, winkel2=60)
        else:
            x1, x2 = self._runde_stelle(0.3), self._runde_stelle(0.7)
            s = self.d.strecke(punkt1=(x1, 0.0), punkt2=(x2, self.d.y.schritt))
        self._neues_element(s)

    def vektor_hinzufuegen(self) -> None:
        d = self.d
        vergeben = {v.name for v in d.vektoren}
        name = next((n for n in "abcdeuvw" if n not in vergeben), None)
        nummer = len(d.vektoren)
        dx, dy = ((2, 1), (-1, 2), (-2, -1), (1, -2))[nummer % 4]  # neue Vektoren nicht genau übereinander
        mitte = (self._runde_stelle(0.5), round((d.y.start + d.y.ende) / 2 / d.y.schritt) * d.y.schritt)
        self._neues_element(d.vektor(dx * d.x.schritt, dy * d.y.schritt, mitte, name=name,
                                     farbe=FARBEN[(len(d.funktionen) + nummer) % len(FARBEN)]))

    def bereich_hinzufuegen(self) -> None:
        """Zwei senkrechte Hilfslinien mit leicht eingefärbtem Bereich dazwischen."""
        self._neues_element(self.d.bereich(self._runde_stelle(0.3), self._runde_stelle(0.6)))

    def text_hinzufuegen(self) -> None:
        x, y = self.d.x, self.d.y
        t = self.d.text("Text", round((x.start + x.ende) / 2, 6), round(y.start + 0.8 * (y.ende - y.start), 6))
        self._neues_element(t)
        formular = self.eigenschaften.widget()
        if hasattr(formular, "text_feld"):  # gleich lostippen können
            formular.text_feld.setFocus()
            formular.text_feld.selectAll()

    def binomial_hinzufuegen(self) -> None:
        """Verteilung mit passenden Achsen: k und P(X = k), Bereich so, dass alle Balken zu sehen sind."""
        nummer = len(self.d.binomiale)
        b = self.d.binomial(10, 0.5, achsen=False, von=3, bis=7, farbe=FARBEN[(0, 2, 4)[nummer % 3]])
        self._verteilung_eingefuegt(b)

    def normal_hinzufuegen(self) -> None:
        """Glockenkurve; gibt es schon eine Binomialverteilung, dann als Näherung mit deren μ und σ."""
        nummer = len(self.d.normale)
        balken = [b for b in self._sichtbare_verteilungen() if isinstance(b, Binomial) and b.sigma > 0]
        mu, sigma = (round(balken[-1].mu, 4), max(round(balken[-1].sigma, 4), 0.01)) if balken else (0.0, 1.0)
        farbe = FARBEN[(1, 2, 4)[nummer % 3] if balken else (0, 1, 2)[nummer % 3]]
        self._verteilung_eingefuegt(self.d.normalverteilung(
            mu, sigma, achsen=False, von=round(mu - sigma, 2), bis=round(mu + sigma, 2), farbe=farbe))

    def _verteilung_eingefuegt(self, v: Verteilung) -> None:
        autofokus.achsen_fuer_verteilung(self.d)
        self._liste_fuellen(auswahl=v)
        self._verteilung_geaendert(True)
        self.koordinaten_neu()

    def _verteilung_geaendert(self, anpassen: bool) -> None:
        """Kennwerte geändert: Bereich mitführen, solange ihn niemand von Hand verstellt hat."""
        if not (anpassen and self._bereich_anpassen(self._sichtbare_funktionen())):
            self._etwas_geaendert()

    def summe_hinzufuegen(self) -> None:
        """Wie eine Fläche, aber mit Grenzen auf dem x-Raster, damit die Streifen gut abzulesen sind.
        Zunächst nur die Obersumme ohne Beschriftung, damit das Bild ruhig bleibt."""
        self.flaeche_hinzufuegen(auf_raster=True, streifen="ober", beschriftung_hintergrund=True)

    def flaeche_hinzufuegen(self, auf_raster: bool = False, **einstellungen) -> None:
        """Fläche unter der zuletzt angelegten Funktion – zwischen zwei Nullstellen, falls es sie gibt."""
        funktionen = [f for f in self.d.funktionen if f.sichtbar]
        if not funktionen:
            self._hinweis("Bitte zuerst eine Funktion anlegen.")
            return
        f = funktionen[-1]
        x = self.d.x
        try:
            stellen = self.d.schnittstellen(f, None, x.start, x.ende)
        except (ValueError, TypeError):
            stellen = []
        if len(stellen) >= 2:
            mitte = (x.start + x.ende) / 2
            paare = list(zip(stellen[:-1], stellen[1:]))
            von, bis = min(paare, key=lambda p: abs((p[0] + p[1]) / 2 - mitte))
        else:
            von, bis = self._runde_stelle(0.5 if auf_raster else 0.3), self._runde_stelle(0.9 if auf_raster else 0.6)
        if auf_raster:
            innen_von = math.ceil(von / x.schritt - 1e-6) * x.schritt
            innen_bis = math.floor(bis / x.schritt + 1e-6) * x.schritt
            if innen_bis > innen_von:
                von, bis = innen_von, innen_bis
        self._neues_element(self.d.flaeche(f, round(von, 6), round(bis, 6), **einstellungen))

    def _nach_ziehen(self) -> None:
        """Nach Drag & Drop: Reihenfolge der Liste ins Diagramm übernehmen."""
        neu = [self.liste.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.liste.count())]
        neu.reverse()
        if len(neu) != len(self.d.ebenen):
            return
        self.d.ebenen = neu
        auswahl = self._element(self.liste.currentRow())
        self._liste_fuellen(auswahl=auswahl)
        self._etwas_geaendert()

    def entfernen(self) -> None:
        e = self._element(self.liste.currentRow())
        if e is None or isinstance(e, str):
            return
        weg = [e]  # auch mittelbar Abhängige, z. B. Funktion → Punkt darauf → Strecke an diesem Punkt
        for w in weg:
            weg += [a for a in self.d.ebenen if _haengt_ab(a, w) and not any(a is x for x in weg)]
        abhaengige = weg[1:]
        if abhaengige:
            namen = "\n".join("• " + anzeige_name(a) for a in abhaengige)
            antwort = QMessageBox.question(
                self, PROGRAMM, f"{anzeige_name(e)} wird noch verwendet von:\n{namen}\n\n"
                                "Diese Elemente ebenfalls entfernen?")
            if antwort != QMessageBox.StandardButton.Yes:
                return
        for v in self.d.vektoren:  # Vektoren bleiben stehen, nur die Verbindung wird gelöst
            self.d.vektor_loesen(v, weg)
        self.d.ebenen = [a for a in self.d.ebenen if not any(a is w for w in weg)]
        if isinstance(e, Verteilung):
            autofokus.achsen_ohne_verteilung(self.d, balken=isinstance(e, Binomial))
            if all(isinstance(a, str) for a in self.d.ebenen):  # leeres Blatt: Standardbereich
                self.vorschau_zuruecksetzen()
                self._bereich_von_hand = False
            self.koordinaten_neu()
        zeile = min(self.liste.currentRow(), len(self.d.ebenen) - 1)
        self._liste_fuellen(auswahl=self._element(zeile))
        self._etwas_geaendert()

    def _verschieben(self, richtung: int) -> None:
        """+1: nach vorne (in der Liste nach oben), -1: nach hinten."""
        e = self._element(self.liste.currentRow())
        i = self.d._index(e)
        neu = i + richtung
        if not 0 <= neu < len(self.d.ebenen):
            return
        self.d.ebenen.insert(neu, self.d.ebenen.pop(i))
        self._liste_fuellen(auswahl=e)
        self._etwas_geaendert()

    # ------------------------------------------------------------------ Dateien

    def _markieren(self, geaendert: bool) -> None:
        self.geaendert = geaendert
        name = self.pfad.name if self.pfad else "Unbenannt"
        self.setWindowTitle(f"{name}{' *' if geaendert else ''} – {PROGRAMM}")

    def _ordner(self) -> str:
        if self.pfad:
            return str(self.pfad.parent)
        return self.einstellungen.value("ordner", str(Path.home()))

    def _darf_verwerfen(self) -> bool:
        if not self.geaendert:
            return True
        antwort = QMessageBox.question(
            self, PROGRAMM, "Das Diagramm wurde geändert. Änderungen speichern?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel)
        if antwort == QMessageBox.StandardButton.Save:
            return self.speichern()
        return antwort == QMessageBox.StandardButton.Discard

    def neu(self) -> None:
        if self._darf_verwerfen():
            self._diagramm_setzen(self._neues_diagramm(), None)

    def oeffnen(self, pfad: str | Path | None = None) -> None:
        if not pfad:
            if not self._darf_verwerfen():
                return
            pfad, _ = QFileDialog.getOpenFileName(self, "Diagramm öffnen", self._ordner(),
                                                  "Diagramme (*.toml)")
            if not pfad:
                return
        pfad = Path(pfad)
        try:
            d = laden(pfad)
        except (DateiFehler, OSError) as fehler:
            QMessageBox.warning(self, PROGRAMM, f"Die Datei konnte nicht geöffnet werden:\n\n{fehler}")
            return
        self.einstellungen.setValue("ordner", str(pfad.parent))
        self._diagramm_setzen(d, pfad)

    def speichern(self) -> bool:
        if self.pfad is None:
            return self.speichern_unter()
        try:
            speichern_toml(self.d, self.pfad)
        except (DateiFehler, OSError) as fehler:
            QMessageBox.warning(self, PROGRAMM, f"Speichern fehlgeschlagen:\n\n{fehler}")
            return False
        self._gespeichert = toml_text(self.d)
        self._markieren(False)
        return True

    def speichern_unter(self) -> bool:
        vorschlag = str(Path(self._ordner()) / (self.pfad.name if self.pfad else "diagramm.toml"))
        pfad, _ = QFileDialog.getSaveFileName(self, "Diagramm speichern", vorschlag, "Diagramme (*.toml)")
        if not pfad:
            return False
        self.pfad = Path(pfad).with_suffix(".toml")
        self.einstellungen.setValue("ordner", str(self.pfad.parent))
        return self.speichern()

    def exportieren(self) -> None:
        try:
            pruefe_groesse(self.d)
        except ValueError as fehler:
            QMessageBox.warning(self, PROGRAMM, str(fehler))
            return
        name = self.pfad.stem if self.pfad else "diagramm"
        ordner = self.einstellungen.value("export_ordner", self._ordner())
        pfad, filter_ = QFileDialog.getSaveFileName(
            self, "Bild exportieren", str(Path(ordner) / f"{name}.svg"),
            "SVG-Grafik (*.svg);;PDF-Dokument (*.pdf);;PNG-Bild, 300 dpi (*.png)")
        if not pfad:
            return
        pfad = Path(pfad)
        if pfad.suffix.lower() not in (".svg", ".pdf", ".png"):
            pfad = pfad.with_suffix("." + filter_.split("*.")[1].rstrip(")"))
        try:
            self.d.speichern(pfad)
        except Exception as fehler:
            QMessageBox.warning(self, PROGRAMM, f"Export fehlgeschlagen:\n\n{fehler}")
            return
        self.einstellungen.setValue("export_ordner", str(pfad.parent))
        self.statusBar().showMessage(f"Exportiert: {pfad}", 5000)

    def kopieren(self) -> None:
        """Bild in die Zwischenablage – als PNG (300 dpi, maßstabsgetreu) und zusätzlich als SVG."""
        try:
            pruefe_groesse(self.d)
            png = self.d.bild_bytes("png", 300)
            svg = self.d.bild_bytes("svg")
        except Exception as fehler:
            QMessageBox.warning(self, PROGRAMM, f"Kopieren nicht möglich:\n\n{fehler}")
            return
        bild = QImage.fromData(png, "PNG")
        punkte_pro_meter = round(300 / 0.0254)
        bild.setDotsPerMeterX(punkte_pro_meter)
        bild.setDotsPerMeterY(punkte_pro_meter)
        daten = QMimeData()
        daten.setImageData(bild)
        daten.setData("image/png", QByteArray(png))
        daten.setData("image/svg+xml", QByteArray(svg))
        QGuiApplication.clipboard().setMimeData(daten)
        self.statusBar().showMessage("Bild in die Zwischenablage kopiert – z. B. in Word mit Strg+V einfügen",
                                     5000)

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._darf_verwerfen():
            event.accept()
        else:
            event.ignore()


def _haengt_ab(a, e) -> bool:
    if isinstance(a, Punkt):
        return a.auf is e or a.kreis is e
    if isinstance(a, Steigungsdreieck):
        return a.funktion is e
    if isinstance(a, Winkel):
        return any(g is e for g in a.geraden) or a.kreis is e
    if isinstance(a, Flaeche):
        return a.oben is e or a.unten is e
    if isinstance(a, Text):
        return a.funktion is e
    if isinstance(a, Strecke):
        return any(getattr(a, n) is e for n in ("kreis1", "kreis2", "funktion1", "funktion2", "bezug1", "bezug2"))
    if isinstance(a, Funktion) and isinstance(e, Funktion) and a is not e and isinstance(a.term, str) and e.id:
        return re.search(bezug_muster(e.id), a.term) is not None
    return False


def desktop_eintrag_anlegen(basis: Path | None = None) -> Path:
    """Linux: Startmenü-Eintrag (.desktop-Datei) und Symbol für den aktuellen Benutzer anlegen.

    Ohne diese Datei meldet Qt unter KDE/GNOME beim Start „Could not register app ID … App info not
    found for 'funktionen-zeichnen'“ (harmlos). Mit ihr erscheint das Programm außerdem im Startmenü.
    """
    import shutil
    basis = basis or Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    if getattr(sys, "frozen", False):  # mit PyInstaller gebaut: die Programmdatei selbst
        befehl = f'"{sys.executable}"'
    else:
        befehl = f'"{sys.executable}" -m funktionen_zeichnen.gui.hauptfenster'
    symbol_ziel = basis / "icons" / "hicolor" / "256x256" / "apps" / "funktionen-zeichnen.png"
    symbol_ziel.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(__file__).with_name("symbol.png"), symbol_ziel)
    datei = basis / "applications" / "funktionen-zeichnen.desktop"
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={PROGRAMM}\n"
        "Comment=Funktionsgraphen für Arbeitsblätter zeichnen\n"
        f"Exec={befehl} %f\n"
        "Icon=funktionen-zeichnen\n"
        "Terminal=false\n"
        "Categories=Education;Math;Science;\n"
        "StartupWMClass=funktionen-zeichnen\n",
        encoding="utf-8")
    return datei


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv if argv is None else argv
    if "--desktop-eintrag" in argv[1:]:
        print(f"Angelegt: {desktop_eintrag_anlegen()}")
        return 0
    QLocale.setDefault(QLocale(QLocale.Language.German, QLocale.Country.Germany))
    if sys.platform == "win32":  # eigene Gruppe in der Taskleiste, damit Windows unser Symbol zeigt
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("FunktionenZeichnen")
        except (AttributeError, OSError):
            pass
    app = QApplication.instance() or QApplication(argv)
    app.setApplicationName(PROGRAMM)
    app.setDesktopFileName("funktionen-zeichnen")
    symbol = Path(__file__).with_name("symbol.png")
    if symbol.exists():
        app.setWindowIcon(QIcon(str(symbol)))
    uebersetzung = QTranslator(app)  # deutsche Texte in Qt-Dialogen (Farbwahl, Dateiauswahl …)
    if uebersetzung.load("qtbase_de", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(uebersetzung)
    fenster = Hauptfenster()
    if len(argv) > 1 and Path(argv[1]).suffix == ".toml":
        fenster.oeffnen(argv[1])
    fenster.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
