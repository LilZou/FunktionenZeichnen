"""Ebenen als verschiebbare Kärtchen (wie bei einer Anordnungsfrage in Moodle).

Jedes Kärtchen zeigt einen Griff zum Ziehen, die Farbe des Elements, ein Häkchen für die
Sichtbarkeit und den Inhalt – bei Funktionen die Gleichung als echte Formel. Ein Doppelklick auf eine
Funktion öffnet die Eingabe (wie in der Algebra-Ansicht von GeoGebra); beim Tippen erscheint darunter
gleich die Formel. Enter oder ein Klick daneben übernimmt, Esc bricht ab.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QPalette, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QToolButton,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from ..diagramm import Binomial, Flaeche, Funktion, Normal, Steigungsdreieck, Strecke, Vektor, _name_formel, _zahl_formel, vektor_formel, zahl_text
from .formel import formel_png, term_latex

KURZHILFE = "z. B.  0,5x^2  ;  sqrt(x)  ;  e^(-x)  ;  sin(x)"
TERM_HILFE = """<b>So lassen sich Terme eingeben</b>
<table cellspacing="0" cellpadding="3">
<tr><td>Potenz, Wurzel, Bruch</td><td><code>0,5x^2&nbsp; ; &nbsp;sqrt(x)&nbsp; ; &nbsp;1/(x-2)</code></td></tr>
<tr><td>Funktionen</td><td><code>2sin(x)&nbsp; ; &nbsp;e^(-x)&nbsp; ; &nbsp;ln(x)&nbsp; ; &nbsp;abs(x)</code></td></tr>
<tr><td>Logarithmus zur Basis 2</td><td><code>log(x; 2)</code></td></tr>
<tr><td>andere Funktionen nutzen</td><td><code>f(x-2)+1&nbsp; ; &nbsp;2f(x)&nbsp; ; &nbsp;f(x)+g(x)</code></td></tr>
<tr><td>Ableitungen</td><td><code>f'(x)&nbsp; ; &nbsp;f''(x)</code></td></tr>
<tr><td>Stammfunktion von f</td><td><code>F(x)</code></td></tr>
</table>
Dezimalkomma verwenden, mehrere Angaben mit Semikolon trennen."""

_SYMBOL = {"gitter": "#", "achsen": "┼", "zahlen": "123", "achsentitel": "xy"}


def element_farbe(e) -> str | None:
    if isinstance(e, str):
        return None
    if isinstance(e, Flaeche) and e.summe:
        return e.farbe_unter if e.summe == "unter" else e.farbe_ober
    farbe = getattr(e, "farbe", None)
    if farbe is None and isinstance(e, Flaeche) and e.oben is not None:
        farbe = e.oben.farbe
    if farbe is None and isinstance(e, Steigungsdreieck):
        farbe = e.funktion.farbe
    return farbe


def _name_latex(name: str) -> str:
    return name if len(name) == 1 else rf"\mathrm{{{name}}}"


def funktions_formel(f: Funktion) -> str | None:
    """f(x) = … als mathtext (mit $), None wenn der Term nicht darstellbar ist."""
    if not isinstance(f.term, str):
        return None
    name = _name_latex(f.id)
    if f.id[0].isupper() and f.term.replace(" ", "") == f"{f.id}(x)":  # Stammfunktion F von f
        klein = _name_latex(f.id[0].lower() + f.id[1:])
        return rf"${name}(x) = \int {klein}(x)\,dx$"
    latex = term_latex(f.term)
    return None if latex is None else f"${name}(x) = {latex}$"


def namens_formel(e) -> tuple[str, str] | None:
    """Vektor und Strecke: Wort davor und Name als Formel, z. B. ("Vektor", "$\\vec{a}$")."""
    if isinstance(e, Vektor) and e.name:
        return "Vektor", vektor_formel(e.name)
    if isinstance(e, Strecke) and e.name:
        return "Strecke", _name_formel(e.name)
    if isinstance(e, Binomial):
        name = rf"B_{{{e.n};\,{zahl_text(round(e.p, 4)).replace(',', '{,}')}}}"
        # mit hervorgehobenem Bereich wäre das Wort davor zu lang für die Zeile
        return ("", rf"${name}\quad {e.formel()}$") if e.markiert else ("Binomialverteilung", f"${name}$")
    if isinstance(e, Normal):
        # φ mit μ und σ: bei N(μ; …) steht je nach Schulbuch σ oder σ² an zweiter Stelle
        name = rf"\varphi_{{{_zahl_formel(e.mu)};\,{_zahl_formel(e.sigma)}}}"
        return ("", rf"${name}\quad {e.formel()}$") if e.markiert else ("Normalverteilung", f"${name}$")
    return None


class Kaertchen(QFrame):
    haken = Signal(bool)          # Sichtbarkeit umgeschaltet
    term_geaendert = Signal(str)  # beim Tippen in der Funktionseingabe
    fertig = Signal()             # Eingabe beendet

    def __init__(self, element, text: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.element = element
        self.formel_quelle = None  # Funktion → mathtext-Formel für die Anzeige (z. B. das Integral einer Fläche)
        self.setObjectName("kaertchen")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._ausgewaehlt = False
        self._fehler = False
        self._vorher = ""

        zeile = QHBoxLayout(self)
        zeile.setContentsMargins(4, 3, 8, 3)
        zeile.setSpacing(6)
        griff = QLabel("⋮⋮")
        griff.setObjectName("griff")
        griff.setToolTip("Ziehen zum Umsortieren (oben = vorne)")
        zeile.addWidget(griff)
        self.streifen = QFrame()
        self.streifen.setFixedWidth(5)
        zeile.addWidget(self.streifen)
        self.haekchen = QCheckBox()
        self.haekchen.setToolTip("Häkchen entfernen: wird nicht gezeichnet, bleibt aber erhalten")
        self.haekchen.toggled.connect(self.haken)
        zeile.addWidget(self.haekchen)

        inhalt = self.inhalt = QVBoxLayout()
        inhalt.setSpacing(2)
        self.anzeige = QLabel()
        self.anzeige.setTextFormat(Qt.TextFormat.PlainText)
        self.wort = QLabel()  # z. B. „Vektor“ vor dem Namen als Formel
        self.wort.hide()
        anzeige_zeile = self.anzeige_zeile = QHBoxLayout()
        anzeige_zeile.setSpacing(5)
        anzeige_zeile.addWidget(self.wort)
        anzeige_zeile.addWidget(self.anzeige, 1)
        inhalt.addLayout(anzeige_zeile)
        self.eingabe = QLineEdit()
        self.eingabe.setPlaceholderText("Term, z. B. 0,5x^2 - 2 oder sqrt(x)")
        self.eingabe.hide()
        self.eingabe.textEdited.connect(self._getippt)
        self.eingabe.returnPressed.connect(self.beenden)
        self.eingabe.installEventFilter(self)
        self.name = QLabel()  # „f(x) =“ vor dem Eingabefeld
        # eigenes Widget: ganz ausgeblendet beeinflusst es die Anordnung im Kärtchen nicht
        self.eingabe_zeile = QWidget()
        self.eingabe_zeile.hide()
        eingabe_zeile = QHBoxLayout(self.eingabe_zeile)
        eingabe_zeile.setContentsMargins(0, 0, 0, 0)
        eingabe_zeile.setSpacing(5)
        eingabe_zeile.addWidget(self.name)
        eingabe_zeile.addWidget(self.eingabe, 1)
        self.hilfe_knopf = QToolButton(text="?")
        self.hilfe_knopf.setAutoRaise(True)
        # Der Klick soll die Eingabe nicht beenden: Der Fokus geht an das Eingabefeld, das ihn schon hat.
        # (Mit NoFocus bekäme ihn die Liste dahinter, und das Eingabefeld würde ihn verlieren.)
        self.hilfe_knopf.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.hilfe_knopf.setFocusProxy(self.eingabe)
        self.hilfe_knopf.setToolTip(TERM_HILFE)
        self.hilfe_knopf.clicked.connect(lambda: QToolTip.showText(
            self.hilfe_knopf.mapToGlobal(self.hilfe_knopf.rect().bottomLeft()), TERM_HILFE, self.hilfe_knopf))
        eingabe_zeile.addWidget(self.hilfe_knopf)
        inhalt.addWidget(self.eingabe_zeile)
        self.vorschau = QLabel()
        self.vorschau.hide()
        inhalt.addWidget(self.vorschau)
        zeile.addLayout(inhalt, 1)
        if isinstance(element, Funktion):
            self.setToolTip("Doppelklick: Term bearbeiten")
        self.aktualisieren(text, True)

    # ------------------------------------------------------------------ Anzeige

    def _textfarbe(self, grau: bool = False) -> str:
        rolle = QPalette.ColorRole.PlaceholderText if grau else QPalette.ColorRole.Text
        return self.palette().color(rolle).name()

    def _bild(self, formel: str, groesse: float = 12) -> QPixmap | None:
        faktor = self.devicePixelRatioF() or 1.0
        try:
            daten = formel_png(formel, self._textfarbe(), 96 * faktor, groesse)
        except ValueError:  # mathtext kennt etwas nicht
            return None
        bild = QPixmap()
        bild.loadFromData(daten, "PNG")
        bild.setDevicePixelRatio(faktor)
        return bild

    def aktualisieren(self, text: str, sichtbar: bool) -> None:
        """Inhalt und Häkchen neu setzen (nicht während der Eingabe)."""
        self.haekchen.blockSignals(True)
        self.haekchen.setChecked(sichtbar)
        self.haekchen.blockSignals(False)
        farbe = element_farbe(self.element)
        self.streifen.setStyleSheet(f"background: {farbe}; border-radius: 2px;" if farbe
                                    else "background: transparent;")
        if self.bearbeitet():
            return
        bild = None
        formel = None
        wort = ""
        if isinstance(self.element, Funktion):
            formel = funktions_formel(self.element)
        elif self.formel_quelle is not None:
            try:
                formel = self.formel_quelle()
            except Exception:  # z. B. Funktion gerade ungültig: dann der Text
                formel = None
        elif (benannt := namens_formel(self.element)) is not None:
            wort, formel = benannt
        if formel:
            bild = self._bild(formel)
        self.wort.setText(wort)
        self.wort.setVisible(bool(wort) and bild is not None)
        if bild is not None:
            self.anzeige.setPixmap(bild)
        else:
            self.anzeige.setText(text)
        fest = isinstance(self.element, str)
        grau = fest or not sichtbar
        self.anzeige.setStyleSheet(f"color: {self._textfarbe(grau)};" + (" font-style: italic;" if fest else ""))
        self.anzeige.setEnabled(sichtbar or fest)
        self.wort.setStyleSheet(self.anzeige.styleSheet())
        self.wort.setEnabled(sichtbar or fest)
        self._neu_anordnen()

    def setze_ausgewaehlt(self, an: bool) -> None:
        self._ausgewaehlt = an
        self._stil()

    def _stil(self) -> None:
        pal = self.palette()
        hervor = pal.color(QPalette.ColorRole.Highlight).name()
        rahmen = "#e5534b" if self._fehler else (hervor if self._ausgewaehlt else
                                                  pal.color(QPalette.ColorRole.Mid).name())
        breite = 2 if (self._ausgewaehlt or self._fehler) else 1
        hintergrund = pal.color(QPalette.ColorRole.Base).name()
        self.setStyleSheet(
            f"#kaertchen {{ background: {hintergrund}; border: {breite}px solid {rahmen}; border-radius: 6px; }}"
            f"#griff {{ color: {pal.color(QPalette.ColorRole.PlaceholderText).name()}; }}")

    def showEvent(self, event):  # noqa: N802 – Palette steht erst jetzt sicher fest
        self._stil()
        super().showEvent(event)

    # ------------------------------------------------------------------ Bearbeiten

    def bearbeitet(self) -> bool:
        return not self.eingabe.isHidden()

    def bearbeiten(self) -> None:
        if not isinstance(self.element, Funktion) or not isinstance(self.element.term, str):
            return
        self._vorher = self.element.term
        self.eingabe.setText(self.element.term)
        self._name_zeigen()
        self.anzeige.hide()
        self.eingabe_zeile.show()
        self.eingabe.show()
        # bis zum ersten Tippen: kurze Hilfe, was man eingeben kann (die Formel stand ja eben noch da)
        self.vorschau.setText(KURZHILFE)
        self.vorschau.setStyleSheet(f"color: {self._textfarbe(True)}; font-size: 9pt;")
        self.vorschau.show()
        self.eingabe.setFocus()
        self.eingabe.selectAll()
        self._groesse_melden()

    def _name_zeigen(self) -> None:
        bild = self._bild(f"${_name_latex(self.element.id)}(x) =$")
        if bild is not None:
            self.name.setPixmap(bild)
        else:
            self.name.setText(f"{self.element.id}(x) =")

    def eingabe_auffrischen(self) -> None:
        """Hell/dunkel gewechselt, während der Term bearbeitet wird: Formeln in der neuen Textfarbe."""
        if not self.bearbeitet():
            return
        self._name_zeigen()
        if self.vorschau.text() == KURZHILFE:
            self.vorschau.setStyleSheet(f"color: {self._textfarbe(True)}; font-size: 9pt;")
        elif not self._fehler:
            self._vorschau_zeigen(self.eingabe.text())

    def _getippt(self, text: str) -> None:
        self._vorschau_zeigen(text)
        self.term_geaendert.emit(text)
        self._groesse_melden()  # Brüche sind höher als eine Textzeile

    def _vorschau_zeigen(self, text: str) -> None:
        latex = term_latex(text) if text.strip() else None
        bild = self._bild(f"${latex}$", 11) if latex else None
        # Umbruch (für Fehlermeldungen) abschalten, solange noch Text da ist: Nach clear() übernimmt Qt das
        # nicht mehr, berechnet die Höhe falsch und die Formel bliebe unsichtbar
        self.vorschau.setText(" ")
        self.vorschau.setWordWrap(False)
        self.vorschau.clear()
        if bild is not None:
            self.vorschau.setPixmap(bild)

    def fehler_zeigen(self, meldung: str | None) -> None:
        self._fehler = bool(meldung)
        self.eingabe.setToolTip(meldung or "")
        if meldung:  # statt der Formel: was nicht stimmt
            self.vorschau.clear()
            self.vorschau.setText(meldung)
            self.vorschau.setWordWrap(True)
            self.vorschau.setStyleSheet("color: #e5534b;")
            self._groesse_melden()
        else:
            self.vorschau.setStyleSheet("")
        self._stil()

    def beenden(self) -> None:
        if not self.bearbeitet():
            return
        self.eingabe.hide()
        self.eingabe_zeile.hide()
        self.vorschau.hide()
        self.anzeige.show()
        self._fehler = False
        self._stil()
        self.fertig.emit()
        self._groesse_melden()

    def abbrechen(self) -> None:
        if self.bearbeitet() and self.eingabe.text() != self._vorher:
            self.eingabe.setText(self._vorher)
            self.term_geaendert.emit(self._vorher)
        self.beenden()

    def eventFilter(self, objekt, event):  # noqa: N802
        if objekt is self.eingabe:
            if event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape:
                self.abbrechen()
                return True
            # Rechtsklick-Menü (Kopieren, Einfügen) nimmt den Fokus nur kurz – weiter bearbeiten
            if event.type() == QEvent.Type.FocusOut and event.reason() != Qt.FocusReason.PopupFocusReason:
                self.beenden()
        return super().eventFilter(objekt, event)

    def mouseDoubleClickEvent(self, event):  # noqa: N802
        if isinstance(self.element, Funktion):
            self.bearbeiten()
        else:
            super().mouseDoubleClickEvent(event)

    def _neu_anordnen(self) -> None:
        """Anordnung sofort neu berechnen – sonst nennt sizeHint() noch die alte Höhe und oben oder unten
        fehlt etwas (z. B. der Strich über AB oder die Vorschau)."""
        self.anzeige_zeile.invalidate()
        self.inhalt.invalidate()
        self.layout().invalidate()
        self.layout().activate()

    def _groesse_melden(self) -> None:
        """Die Liste muss die Zeilenhöhe anpassen (Eingabe + Vorschau sind höher)."""
        self._neu_anordnen()
        self.adjustSize()
        eltern = self.parent()
        while eltern is not None and not hasattr(eltern, "kaertchen_groesse"):
            eltern = eltern.parent()
        if eltern is not None:
            eltern.kaertchen_groesse(self)


class KaertchenListe(QListWidget):
    """QListWidget mit Kärtchen als Einträgen; Ziehen und Auswahl wie gewohnt."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setSpacing(2)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.farben_auffrischen()

    def farben_auffrischen(self) -> None:
        """Nach einem Wechsel zwischen hellem und dunklem Design (Qt behält sonst die alten Farben)."""
        # Auswahl und Häkchen der Einträge selbst nicht malen – das machen die Kärtchen
        self.setStyleSheet("")
        self.setStyleSheet("QListWidget { background: palette(window); }"
                           "QListWidget::item, QListWidget::item:selected, QListWidget::item:hover "
                           "{ background: transparent; border: none; color: transparent; }"
                           "QListWidget::indicator { width: 0px; height: 0px; }")
        for zeile in range(self.count()):
            karte = self.kaertchen(zeile)
            if karte is not None:
                karte.setStyleSheet("")
                karte._stil()
                karte.eingabe_auffrischen()

    def kaertchen(self, zeile: int) -> Kaertchen | None:
        item = self.item(zeile)
        widget = self.itemWidget(item) if item is not None else None
        return widget if isinstance(widget, Kaertchen) else None

    def kaertchen_setzen(self, item: QListWidgetItem, karte: Kaertchen) -> None:
        self.setItemWidget(item, karte)
        item.setSizeHint(karte.sizeHint())

    def kaertchen_groesse(self, karte: Kaertchen) -> None:
        for zeile in range(self.count()):
            if self.itemWidget(self.item(zeile)) is karte:
                self.item(zeile).setSizeHint(karte.sizeHint())
                self.doItemsLayout()
                return
