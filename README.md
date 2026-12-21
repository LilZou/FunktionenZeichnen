# Funktionen zeichnen

Ein Programm, mit dem sich Funktionsgraphen für den Mathe- und Physikunterricht
(Baden-Württemberg) sauber und einfach zeichnen lassen – als Ersatz für MuPAD.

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

Zeichen-Kern fertig (Version 0.1): Diagramme werden per Python-Skript beschrieben und als
PDF/SVG/PNG maßstabsgetreu gespeichert (1 Kästchen = `cm_pro_schritt` cm). Eine grafische Oberfläche folgt.

## Starten (Entwicklung)

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"        # Windows: .venv\Scripts\pip install -e ".[dev]"
.venv/bin/python beispiele/mathe.py      # Ergebnis landet in ausgabe/
.venv/bin/python -m pytest               # automatische Tests
```

## Kurzbeispiel

```python
from funktionen_zeichnen import Achse, Diagramm

d = Diagramm(
    x=Achse(0, 10, schritt=1, subschritt=0.5, beschriftung="$t$ in s"),
    y=Achse(0, 40, schritt=10, subschritt=5, beschriftung=r"$v$ in $\frac{\mathrm{m}}{\mathrm{s}}$"),
)
d.funktion("10x", von=0, bis=3, farbe="red")
d.funktion("30", von=3, bis=7, farbe="red")
d.speichern("ausgabe/vt-diagramm.pdf")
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

Terme in Schulschreibweise: `0.5x^2 - 3`, `2sin(x)`, `e^(-x)`, `ln(x)`, `sqrt(x)` (Dezimalpunkt, kein Komma).

## Aufbau

- `src/funktionen_zeichnen/diagramm.py` – Koordinatensystem, Gitter, Achsen, Pfeile, Graphen, Speichern
- `src/funktionen_zeichnen/term.py` – Funktionsterme einlesen und auswerten
- `beispiele/` – Beispielskripte (Mathe, Physik, abschnittsweise Funktion, Geraden/Winkel, Polstellen)
- `tests/` – automatische Tests
