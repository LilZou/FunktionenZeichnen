# Funktionen zeichnen

Ein Programm, mit dem sich Funktionsgraphen für den Mathe- und Physikunterricht
(Baden-Württemberg) sauber und einfach zeichnen lassen – als Ersatz für MuPAD.

## Herunterladen

Fertige Programme gibt es unter [Releases](https://github.com/LilZou/FunktionenZeichnen/releases/latest),
für Windows genügt `FunktionenZeichnen.exe` (keine Installation nötig). Den Einstieg erklärt die
[Kurzanleitung](anleitung/Kurzanleitung.pdf).

Ausführliche Anforderungen: siehe [ProjektInfo.txt](ProjektInfo.txt).

## Kernanforderungen

- Achsen durch den Ursprung, Pfeilspitzen nur in positive Richtung (konfigurierbar), Achsendicke einstellbar
- Achsenbeschriftung mit LaTeX (Formeln **und** normaler Text gemischt, z. B. „$t$ in s“)
- Grid und Subgrid mit einstellbarer Stärke und Graustufe
- Quadratisches Grid auch bei unterschiedlicher Skalierung der Achsen (z. B. x in 1er-, y in 10er-Schritten)
- Achsenbereich per Start, Ende, Schrittweite; später ggf. interaktiv zoomen/verschieben
- Mehrere Funktionen mit eigener Farbe und Liniendicke
- Abschnittsweise definierte Funktionen bzw. eigener Zeichenbereich je Funktion
- Läuft unter Windows, Linux und macOS

## Technik

Python mit matplotlib (läuft unter Windows, Linux und macOS). Formeln in Beschriftungen
werden mit der eingebauten Formeldarstellung von matplotlib gesetzt – eine LaTeX-Installation ist nicht nötig.

## Stand

Zeichen-Kern fertig (Version 0.1): Diagramme werden in einer TOML-Datei oder per Python-Skript
definiert und maßstabsgetreu gespeichert (1 Kästchen = `cm_pro_schritt` cm).
Standardformat ist **SVG** (lässt sich z. B. direkt in Word einfügen), außerdem PDF und PNG.

## Programm starten (Oberfläche)

```bash
.venv/bin/funktionen-zeichnen                      # oder: .venv/bin/python -m funktionen_zeichnen
.venv/bin/funktionen-zeichnen beispiele/geraden.toml
```

Links: Koordinatensystem, Ebenenliste als Kärtchen (oben = vorne; am Griff ⋮⋮ ziehen oder ▲ ▼) und die
Eigenschaften der gewählten Ebene; rechts die Live-Vorschau. Das Koordinatensystem lässt sich
einklappen. Über den Ebenen stehen „+ Funktion“ und „+ Element“ (Punkte und Formen, Steigungsdreieck
und Fläche an einer Funktion, Winkel, Text und Hilfslinien). Funktionen stehen im Kärtchen als echte
Formel (x², Brüche, Wurzeln); ein Doppelklick öffnet die Eingabe des Terms, darunter erscheint beim
Tippen gleich die Formel (Enter übernimmt, Esc bricht ab). **Exportieren** speichert SVG (Standard), PDF oder PNG,
**Kopieren** (Strg+Umschalt+C) legt das Bild maßstabsgetreu in die Zwischenablage, z. B. für Word.

In der Vorschau: **Mausrad** zoomt um die Mausposition (Schrittweiten passen sich an),
das Bild bleibt dabei gleich groß, stattdessen ändert sich „cm pro Schritt“ (Strg+0 und Auto-Zoom
stellen die vorherige Kästchengröße wieder her),
**Ziehen** verschiebt den Ausschnitt (rastet am Gitter ein).

**Autofokus:** Bei der ersten Funktion eines neuen Diagramms passt sich der Bereich nach einer
kurzen Tipp-Pause automatisch an, falls sie sonst kaum zu sehen wäre (z. B. `0,001x^4 - 10`).
Liegt eine weitere Funktion außerhalb, erscheint unter der Vorschau ein Hinweis mit
„Bereich anpassen“. **Auto-Zoom** (Strg+Umschalt+A) passt den Bereich an alle sichtbaren
Funktionen an. Das Untergitter bleibt dabei quadratisch (gleich viele Unterteilungen auf beiden
Achsen). Gesucht werden Nullstellen, Extrem- und Wendestellen, Polstellen und Ränder der
Definitionsmenge (`src/funktionen_zeichnen/autofokus.py`). Strg+Z nimmt jede Anpassung zurück.

Zahlenfelder verstehen auch `pi/2`, `3π/2` oder `sqrt(2)`. Das Häkchen **in π** rechts neben x bzw. y teilt
die Achse in Vielfachen von π ein. Unter **Erweitert** beim Koordinatensystem: **Bild höchstens
… × … cm → einpassen** wählt den Maßstab so, dass das Bild in den Platz auf dem Arbeitsblatt passt
(Gitter bleibt quadratisch, bei zu kleinen Kästchen werden die Schritte größer; die aktuelle Bildgröße
steht darunter), Skala nur in einem Teilbereich
(z. B. „Skala erst ab 0“), Gitter nur dort, weitere Zahlen wie `pi/4`. **Rand des Gitters**: geschlossene
Linie rundherum oder Linien, die ein halbes Kästchen der Unterteilung hinausragen
(TOML: `rand = "ueberstehend"` unter `[gitter]`).

**Fest: Bildgröße / Kästchengröße** (beim Koordinatensystem): Mit fester Bildgröße lässt sich stufenlos
zoomen. Mit fester Kästchengröße (z. B. 0,5 cm wie im Heft) springt der Zoom zu runden Schritten
(1 · 2 · 5 · 10 …); Größe und Anzahl der Kästchen bleiben gleich (TOML: `kaestchen_cm = 0.5`).
Die Wahl gilt auch für neue Diagramme.

Doppelklick auf den Griff zwischen linker Seite und Vorschau: passende Breite.

**Einheitskreis neben dem Sinusgraphen:** „+ Element → Einheitskreis links der y-Achse“. Der Kreis
bleibt auf dem Papier rund, auch wenn x und y verschieden eingeteilt sind (Radius = 1 Einheit der
y-Achse). Die x-Achse wird nach links verlängert, links vom Ursprung ohne Skala und Gitter.
Strecken verbinden Punkte auf dem Kreis, den Mittelpunkt, Punkte auf Funktionen oder das Lot auf
die x-Achse (siehe `beispiele/einheitskreis.py`).

| Tasten | Wirkung |
|---|---|
| Strg+Z / Strg+Y | Rückgängig / Wiederholen (auch Zoomen und Verschieben) |
| Strg+F / Strg+P | neue Funktion / neuer Punkt |
| Entf | gewählte Ebene entfernen (in der Ebenenliste) |
| Strg+0 | Bereich auf −5 … 5 zurücksetzen |
| Strg+Umschalt+A | Auto-Zoom (Autofokus) |
| Strg+N / Strg+O / Strg+S / Strg+Umschalt+S | Neu / Öffnen / Speichern / Speichern unter |
| Strg+E / Strg+Umschalt+C | Exportieren / Kopieren |

## Diagramm-Dateien (TOML)

Ein Diagramm wird in einer Textdatei mit festem Aufbau definiert, z. B. `beispiele/geraden.toml`.
Jede Funktion steht in einem eigenen `[[funktion]]`-Block; über ihre `id` beziehen sich Punkte,
Steigungsdreiecke und Winkel auf sie. `ebenen` legt die Zeichenreihenfolge fest (von unten nach oben).
Gespeichert werden nur Werte, die von der Voreinstellung abweichen. Vielfache von π stehen
lesbar als Text in der Datei, z. B. `schritt = "pi/2"`.

```bash
.venv/bin/python -m funktionen_zeichnen beispiele/geraden.toml --export     # ohne Fenster → geraden.svg
.venv/bin/python -m funktionen_zeichnen beispiele/geraden.toml -o bild.pdf
```

In Python: `d.als_toml("diagramm.toml")` speichert, `Diagramm.laden("diagramm.toml")` lädt.

## Starten (Entwicklung)

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"        # Windows: .venv\Scripts\pip install -e ".[dev]"
.venv/bin/python beispiele/mathe.py      # Ergebnis landet in ausgabe/
.venv/bin/python -m pytest               # automatische Tests
```

## Fertige Programme (Windows, macOS, Linux)

Werden von GitHub Actions gebaut (`.github/workflows/programme-bauen.yml`, Startpunkt `packaging/start.py`):

- per Hand: Reiter **Actions** → „Programme bauen“ → **Run workflow**; danach im Lauf unter „Artifacts“ herunterladen
  (oder im Terminal: `gh workflow run programme-bauen.yml`)
- bei einem Versions-Tag (`git tag v0.2.0 && git push --tags`): zusätzlich als **Release**

Nicht bei jedem Push, weil macOS- und Windows-Minuten bei privaten Repositories mehrfach zählen.
Die macOS-App ist nicht signiert: beim ersten Start Rechtsklick → „Öffnen“. Sie ist für Apple-Silicon-Macs (M1 und neuer).

## Kurzbeispiel

```python
from funktionen_zeichnen import Achse, Diagramm

d = Diagramm(
    x=Achse(0, 10, schritt=1, subschritt=0.5, beschriftung="$t$ in s"),
    y=Achse(0, 40, schritt=10, subschritt=5, beschriftung=r"$v$ in $\frac{\mathrm{m}}{\mathrm{s}}$"),
)
d.funktion("10x", von=0, bis=3, farbe="red")
d.funktion("30", von=3, bis=7, farbe="red")
d.speichern("ausgabe/vt-diagramm")   # ohne Endung: SVG
```

Weitere Elemente (siehe `beispiele/geraden.py` und `beispiele/polstellen.py`):

```python
g = d.funktion("0.5x + 1", beschriftung="$g$")
d.punkt(2, auf=g, name="S", koordinaten=True)      # Punkt S(2|2) auf g
d.punkt(0, 1, name="P", stil="offen")              # freier Punkt
d.steigungsdreieck(g, 4, 6)                        # gestrichelt, mit rechtem Winkel (Punkt)
d.steigungswinkel(g, beschriftung=r"$\alpha$")     # Schnittwinkel mit der x-Achse
d.schnittwinkel(g, h, beschriftung=r"$\gamma$")    # spitzer Winkel zwischen zwei Geraden
d.winkel(scheitel, punkt1, punkt2)                 # beliebiger Winkel
d.funktion("2x/(x^2-4)", polstellen_linie=True)    # senkrechte Asymptoten gestrichelt
```

Einheitskreis mit π-Achse:
```python
x = Achse(-5*pi/2, 3*pi, schritt=pi/2, pi_einheit=True, skala_von=0,
          zusatzwerte=(pi/4,), gitter_nur_in_skala=True)
k = d.kreis(radius=1, links_an_y_achse=True)                   # rund, links neben der y-Achse
d.kreiswinkel(k, 60, beschriftung=r"$\alpha$")
d.strecke(art1="kreis", kreis1=k, winkel1=60, art2="lot")       # sin α als Strecke
d.strecke(art1="kreis", kreis1=k, winkel1=60, art2="funktion", funktion2=f, x2=pi/3, linienstil="--")
d.punkt(0, kreis=k, winkel=60, name="P")
```

### Ebenen (was liegt oben?)

Jedes Element ist eine eigene Ebene, dazu kommen die festen Ebenen `"gitter"`, `"achsen"`,
`"zahlen"` und `"achsentitel"`. Standard (von unten nach oben): Gitter, Winkel, Achsen, Zahlen,
Achsenbeschriftung, Funktionen (spätere über früheren), Steigungsdreiecke, Punkte.

```python
d.nach_vorne("zahlen")      # Zahlen vor die Graphen
d.ueber(f, g)               # am Schnittpunkt soll f sichtbar sein
d.unter(f, g)
d.nach_hinten(f)
d.ebenen_uebersicht()       # Liste von oben nach unten (Grundlage für Drag & Drop in der GUI)
```

Schriftart: `Diagramm(..., schrift="serif")` (Standard) oder `schrift="sans"` (ohne Serifen).

Terme in Schulschreibweise: `0,5x^2 - 3`, `2sin(x)`, `e^(-x)`, `ln(x)`, `sqrt(x)`, `log(x; 2)`.
Andere Funktionen des Diagramms lassen sich im Term verwenden: `f(x-2) + 1`, `2f(x)`, `f(x) + g(x)`.
Ändert man f, ändert sich g mit; beim Umbenennen von f werden die Bezüge angepasst.
Ableitungen: `f'(x)`, `f''(x)`, `f'''(x)` (exakt mit sympy). Stammfunktion: `F(x)` ist die
Stammfunktion von f mit C = 0 – aber nur, wenn es eine Funktion f gibt; sonst ist F ein normaler
Name (z. B. eine Gewinnfunktion G ohne g). Wo es keine geschlossene Stammfunktion gibt
(z. B. e^(x²)), wird numerisch mit F(0) = 0 integriert. Im Funktionsformular erzeugt
„Ableitung / Stammfunktion zeichnen“ die passende neue Funktion mit einem Klick.

**Flächen (Integrale):** „+ Element → Fläche (Integral)“ färbt die Fläche zwischen einer Funktion
und der x-Achse oder zwischen zwei Funktionen. „Grenzen an die Schnittstellen setzen“ sucht die
Schnittpunkte im Bild. Beschriftung wahlweise mit dem Flächeninhalt (A ≈ …), dem Integral mit
Grenzen oder eigenem Text; Schraffur für den Schwarz-Weiß-Druck (unter „Erweitert“ auch andersherum, falls sie parallel zur Kurve läuft).
In Python: `d.flaeche(f, -2, 2)`, `d.flaeche(f, -2, 1, unten=g, beschriftung="integral")`.
Im Integral steht die zuerst gewählte Funktion vorne. „Flächeninhalt berechnen (Betrag)“ (Standard)
schreibt bei Bedarf |f(x) − g(x)|; ausgeschaltet wird der Wert des Integrals berechnet, der auch negativ
oder 0 sein kann (Beschriftung „Integral mit Wert“, ohne „A =“).

**Unter- und Obersumme:** Bei einer Fläche zwischen Funktion und x-Achse lassen sich unter „Darstellung“
statt der Fläche die Rechtecke der Untersumme, der Obersumme oder beide zeichnen, dazu die Anzahl der
Streifen. Die Höhen sind der kleinste bzw. größte Funktionswert im Streifen (auch wenn er nicht am Rand
liegt), Teile unter der x-Achse zählen negativ – dort ragen deshalb die Rechtecke der Untersumme über die
Kurve hinaus. Beide Summen haben eine eigene Farbe. Das Kärtchen und auf Wunsch die Beschriftung zeigen die
Werte U_n und O_n. In Python: `d.flaeche(f, 0, 2, streifen="beide", streifen_anzahl=4, beschriftung="summe")`.

**Binomialverteilung:** „+ Element → Binomialverteilung“ zeichnet P(X = k) als Balken über k (Breite 1, einstellbar).
Die Achsen heißen dann k und P(X = k), und der Bereich passt sich an n und p an, solange er nicht von Hand
verstellt wird (Auto-Zoom stellt ihn wieder her; eigene Achsenbeschriftungen bleiben). Hervorheben lassen sich
P(X = k), P(X ≤ k), P(X ≥ k) und P(a ≤ X ≤ b); ins Bild schreiben lassen sich
der Wert, μ und σ. Dazu gibt es auf Wunsch die Glockenkurve der Normalverteilung mit gleichem μ und σ. In Python:
`d.binomial(10, 0.5, markiert="zwischen", von=3, bis=7, wert_anzeigen=True, normalkurve=True)`.

**σ-Bereiche:** Bei beiden Verteilungen lassen sich μ ± σ, μ ± 2σ und μ ± 3σ direkt hervorheben; sie folgen den
Kennwerten (Python: `markiert="sigma1"` bis `"sigma3"`). Bei Balken zählen die ganzen k in diesem Bereich.

**Normalverteilung:** „+ Element → Normalverteilung“ zeichnet die Glockenkurve zu μ und σ; die y-Achse heißt dann
φ(x). P(X ≤ b), P(X ≥ a) und P(a ≤ X ≤ b) lassen sich als Fläche hervorheben, Beschriftung wie bei der
Binomialverteilung. Gibt es schon Balken, startet sie als Näherung mit deren μ und σ, und die Achsen bleiben bei
k und P(X = k). Mit einer Verteilung im Bild lässt sich der Bereich per Maus nicht unter die x-Achse schieben (über
„von/bis“ schon). In Python: `d.normalverteilung(100, 15, markiert="hoechstens", bis=115, wert_anzeigen=True)`.

**Hilfslinien / Bereich markieren:** senkrechte (x = …) oder waagrechte (y = …) gestrichelte Linien bis
zum Bildrand, der Bereich dazwischen auf Wunsch eingefärbt (Deckkraft 0 %: nur Linien) – z. B. für
Bewegungsabschnitte im s-t-Diagramm. **Text:** freier Text an Koordinaten, fest im Bild (mm von links
oben) oder über einer Funktion (auf Wunsch entlang der Kurve gedreht); Drehung, Farbe, Größe, Schrift
mit/ohne Serifen, Formeln mit `$…$`. In Python: `d.bereich(2, 5)`, `d.text("Ruhe", 3.5, 6)`,
`d.text("beschleunigt", lage="funktion", funktion=s, x=1, entlang=True)`.

Die linke Seite lässt sich ganz wegschieben; das Symbol ☰ oben links in der Vorschau holt sie zurück.

Strecken und Kreise können einen **Namen** bekommen (z. B. `s_1`, `AB`, `k`), der in der Ebenenliste
steht und auf Wunsch auch im Bild. Bei einer x-Achse in Vielfachen von π beschriftet das
Steigungsdreieck Δx ebenfalls mit π (z. B. π/2).
Gibt es mindestens zwei Punkte, verbindet „+ Element → Strecke“ die beiden zuletzt gesetzten
(Endpunkt-Art „an einem Punkt“); die Strecke folgt den Punkten. Das Kästchen „Strich über dem
Namen“ schreibt ihn als A̅B̅ (gespeichert als `$\overline{AB}$`).

**Pfeile und Vektoren:** Eine Strecke kann an einem oder beiden Enden eine Pfeilspitze bekommen
(`d.strecke(..., pfeil="ende")`, auch `"anfang"` und `"beide"`). „+ Element → Vektor“ zeichnet einen Pfeil
aus Anfang und Komponenten; Länge und Winkel lassen sich ebenfalls eingeben. Anfang und Spitze können
auch an einem Punkt oder am Anfang bzw. an der Spitze eines anderen Vektors sitzen und gehen dann mit
(z. B. Summenvektor: Anfang am Anfang von a, Spitze an der Spitze von b). Pfeilspitzen gefüllt oder offen.
Beim Namen kommt der Pfeil von selbst dazu (`a`, `F_G`, `AB`). In Python: `d.vektor(3, 2, (1, 1), name="a")`,
`d.vektor(1, 2, bezug=a, name="b")`.

Jede Beschriftung lässt sich unter **Erweitert** nachjustieren: verschieben (mm nach rechts/oben),
Schriftgröße und ein optionaler weißer Hintergrund.
Im Formular einer Fläche steht das zugehörige Integral als Formel (mit Flächeninhalt). Ein
Steigungsdreieck, das über den Bildrand hinausragt, wird abgeschnitten gezeichnet; sein rechter
Winkel wird bei flachen Dreiecken kleiner, damit er im Dreieck bleibt.
Mit dem **Häkchen** in der Ebenenliste lässt sich jede Ebene ausblenden: Sie wird nicht gezeichnet
(auch nicht beim Exportieren/Kopieren), bleibt aber erhalten – praktisch, um nur die verschobene
Funktion g(x) = f(x-2) zu zeigen. In Python: `d.funktion("x^2", sichtbar=False)`.
Dezimalkomma (Punkt geht auch), mehrere Argumente mit Semikolon. Aus Sicherheitsgründen sind nur
bekannte Funktionsnamen erlaubt – so kann eine weitergegebene Diagramm-Datei keinen Programmcode ausführen.

Das Programmsymbol erzeugt `packaging/icon_erzeugen.py` (PNG für das Fenster, ICO für Windows,
ICNS für macOS).

## Aufbau

- `src/funktionen_zeichnen/diagramm.py` – Koordinatensystem, Gitter, Achsen, Pfeile, Graphen, Speichern
- `src/funktionen_zeichnen/term.py` – Funktionsterme einlesen und auswerten
- `src/funktionen_zeichnen/datei.py` – Diagramme als TOML speichern und laden
- `src/funktionen_zeichnen/__main__.py` – Start (Oberfläche oder `--export`)
- `src/funktionen_zeichnen/gui/` – Oberfläche: `hauptfenster.py`, `eigenschaften.py`, `vorschau.py`, `eingaben.py`
- `beispiele/` – Beispielskripte (Mathe, Physik, abschnittsweise Funktion, Geraden/Winkel, Polstellen, Einheitskreis)
- `tests/` – automatische Tests

## Linux: Startmenü-Eintrag

`funktionen-zeichnen --desktop-eintrag` (bzw. `python -m funktionen_zeichnen.gui.hauptfenster --desktop-eintrag`,
bei der gebauten Datei `./funktionen-zeichnen --desktop-eintrag`) legt einen Eintrag im Startmenü mit
Programmsymbol an. Danach verschwindet auch die harmlose Startmeldung
„Could not register app ID … App info not found“.

## Lizenz

© 2026 Patrick Hetzel

Dieses Programm ist freie Software: Es darf unter den Bedingungen der **GNU General Public License**,
Version 3 oder (nach Wahl) jeder späteren Version, weitergegeben und verändert werden. Wer es –
auch verändert – weitergibt, muss den Quellcode unter derselben Lizenz mitgeben und den Urheber nennen.
Es wird ohne jede Gewährleistung bereitgestellt. Der vollständige Text steht in [LICENSE](LICENSE).

Verwendete Bausteine: Qt/PySide6 (LGPL), matplotlib, numpy und sympy (jeweils eigene freie Lizenzen).
