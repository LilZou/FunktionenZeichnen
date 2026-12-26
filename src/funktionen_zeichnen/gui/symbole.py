"""Symbole der Werkzeugleiste aus den SVG-Dateien im Ordner „icons“.

In den Dateien haben die Umrisse die Farbe LINIE. Beim Laden wird sie durch die Textfarbe des Fensters
ersetzt, deshalb sind die Symbole auch im dunklen Design gut zu sehen.
"""

from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ORDNER = Path(__file__).with_name("icons")
LINIE = "#1a1a1a"


def symbol(name: str, linie: QColor) -> QIcon:
    """Symbol in Größen für 100 % bis 400 % Bildschirm-Skalierung (jeweils frisch aus dem SVG, also scharf)."""
    svg = (ORDNER / f"{name}.svg").read_text(encoding="utf-8")
    if linie.lightness() > 128:  # dunkles Design: alles etwas gedämpft, sonst leuchten die Symbole zu sehr
        svg = re.sub(r"#[0-9a-f]{6}", lambda m: m.group() if m.group() == LINIE
                     else QColor(m.group()).darker(122).name(), svg)
        linie = linie.darker(125)
    svg = svg.replace(LINIE, linie.name())
    zeichner = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    icon = QIcon()
    for groesse in (24, 30, 36, 42, 48, 60, 72, 96):
        bild = QPixmap(groesse, groesse)
        bild.fill(Qt.GlobalColor.transparent)
        p = QPainter(bild)
        zeichner.render(p)
        p.end()
        icon.addPixmap(bild)
    return icon
