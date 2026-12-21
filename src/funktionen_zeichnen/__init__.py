"""Funktionsgraphen für den Mathe- und Physikunterricht zeichnen."""

from .diagramm import Achse, AchsenStil, Diagramm, Funktion, Gitter, Pfeil, Punkt, Steigungsdreieck, Winkel
from .datei import DateiFehler, laden
from .term import term_einlesen

__all__ = ["Achse", "AchsenStil", "Diagramm", "Funktion", "Gitter", "Pfeil", "Punkt", "Steigungsdreieck", "Winkel",
           "term_einlesen", "laden", "DateiFehler"]
