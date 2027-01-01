"""Funktionsgraphen für den Mathe- und Physikunterricht zeichnen."""

__version__ = "0.3.0"  # einzige Stelle für die Versionsnummer (pyproject.toml liest sie hier)

from .diagramm import (Achse, AchsenStil, Bereich, Binomial, Diagramm, Flaeche, Funktion, Gitter, Kreis, Normal, Pfeil, Punkt, Steigungsdreieck,
                       Strecke, Text, Vektor, Winkel)
from .datei import DateiFehler, laden
from .term import term_einlesen

__all__ = ["Achse", "AchsenStil", "Diagramm", "Funktion", "Gitter", "Pfeil", "Punkt", "Steigungsdreieck", "Winkel",
           "Kreis", "Strecke", "Vektor", "Flaeche", "Text", "Bereich", "Binomial", "Normal",
           "term_einlesen", "laden", "DateiFehler"]
