"""Diagramme als TOML-Datei speichern und laden.

Aufbau einer Datei (gespeichert werden nur Werte, die von der Voreinstellung abweichen):

    version = 1
    ebenen = ["gitter", "achsen", "zahlen", "achsentitel", "f", "g"]   # von unten nach oben

    [x_achse]
    start = -4
    ende = 5

    [[funktion]]
    id = "f"
    term = "0.5x^2 - 2"
    beschriftung = '$K_f$'

    [[punkt]]
    id = "S"
    x = 2
    auf = "f"          # Verweis auf die id einer Funktion
"""

from __future__ import annotations

import math
import tomllib
from dataclasses import MISSING, fields, is_dataclass
from pathlib import Path

from .diagramm import (
    FESTE_EBENEN,
    Achse,
    AchsenStil,
    Diagramm,
    Funktion,
    Gitter,
    Pfeil,
    Punkt,
    Steigungsdreieck,
    Winkel,
)

VERSION = 1

# Abschnitte für die Einstellungen und Listen für die Elemente
_EINSTELLUNGEN = {"x_achse": Achse, "y_achse": Achse, "gitter": Gitter, "achsen": AchsenStil}
_ELEMENTE = {"funktion": Funktion, "punkt": Punkt, "steigungsdreieck": Steigungsdreieck, "winkel": Winkel}
_IMMER = {Achse: ("start", "ende", "schritt", "beschriftung"), Funktion: ("term",),
          Winkel: ("art", "beschriftung")}


class DateiFehler(ValueError):
    """Verständliche Fehlermeldung beim Laden einer Diagramm-Datei."""


# ---------------------------------------------------------------------------- Speichern

def _standard(feld):
    if feld.default is not MISSING:
        return feld.default
    if feld.default_factory is not MISSING:
        return feld.default_factory()
    return MISSING


def _als_dict(objekt) -> dict:
    """Dataclass → dict, nur abweichende Werte; Funktionen werden als id gespeichert."""
    immer = _IMMER.get(type(objekt), ())
    ergebnis = {}
    for feld in fields(objekt):
        wert = getattr(objekt, feld.name)
        if wert is None:
            if _standard(feld) in (None, MISSING):
                continue
            wert = ""  # TOML kennt kein „nichts“: bewusst leere Beschriftung als leeren Text speichern
        if feld.name not in immer and feld.name != "id" and wert == _standard(feld):
            continue
        if isinstance(wert, Funktion):
            wert = wert.id
        elif isinstance(wert, tuple) and wert and isinstance(wert[0], Funktion):
            wert = [f.id for f in wert]
        elif is_dataclass(wert):
            wert = _als_dict(wert)
            if not wert:
                continue
        elif callable(wert):
            raise DateiFehler("Funktionen aus Python-Code (lambda) lassen sich nicht in einer Datei speichern")
        ergebnis[feld.name] = wert
    if "id" in ergebnis:  # id zuerst, damit man jeden Block sofort zuordnen kann
        ergebnis = {"id": ergebnis.pop("id"), **ergebnis}
    return ergebnis


def als_dict(d: Diagramm) -> dict:
    daten: dict = {"version": VERSION}
    if d.schrift != "serif":
        daten["schrift"] = d.schrift
    daten["ebenen"] = [e if isinstance(e, str) else e.id for e in d.ebenen]
    for name in _EINSTELLUNGEN:
        teil = _als_dict(getattr(d, name.replace("_achse", "")))
        if teil:
            daten[name] = teil
    for name, klasse in _ELEMENTE.items():
        liste = [_als_dict(e) for e in d.ebenen if type(e) is klasse]
        if liste:
            daten[name] = liste
    return daten


def _toml_wert(wert) -> str:
    if isinstance(wert, bool):
        return "true" if wert else "false"
    if isinstance(wert, int):
        return str(wert)
    if isinstance(wert, float):
        if not math.isfinite(wert):
            raise DateiFehler(f"Ungültige Zahl {wert}")
        return str(int(wert)) if wert.is_integer() else repr(wert)
    if isinstance(wert, str):
        # Formeln mit Backslash lesbar als 'literal string' schreiben, sonst normal mit Escapes
        if "\\" in wert and "'" not in wert and "\n" not in wert:
            return f"'{wert}'"
        return '"' + wert.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    if isinstance(wert, (list, tuple)):
        return "[" + ", ".join(_toml_wert(w) for w in wert) + "]"
    raise DateiFehler(f"Wert {wert!r} lässt sich nicht speichern")


def _toml_tabelle(daten: dict, kopf: str | None, zeilen: list[str]) -> None:
    einfach = {k: v for k, v in daten.items() if not isinstance(v, dict)}
    unter = {k: v for k, v in daten.items() if isinstance(v, dict)}
    if kopf:
        zeilen.append("")
        zeilen.append(kopf)
    zeilen.extend(f"{k} = {_toml_wert(v)}" for k, v in einfach.items())
    for k, v in unter.items():
        name = kopf.strip("[]") + "." + k if kopf else k
        _toml_tabelle(v, f"[{name}]", zeilen)


def toml_text(d: Diagramm) -> str:
    daten = als_dict(d)
    zeilen = ["# Diagramm für funktionen-zeichnen"]
    _toml_tabelle({k: v for k, v in daten.items() if not isinstance(v, (dict, list)) or k == "ebenen"},
                  None, zeilen)
    for name in _EINSTELLUNGEN:
        if name in daten:
            _toml_tabelle(daten[name], f"[{name}]", zeilen)
    for name in _ELEMENTE:
        for eintrag in daten.get(name, []):
            _toml_tabelle(eintrag, f"[[{name}]]", zeilen)
    return "\n".join(zeilen) + "\n"


def speichern_toml(d: Diagramm, pfad: str | Path) -> Path:
    pfad = Path(pfad)
    if not pfad.suffix:
        pfad = pfad.with_suffix(".toml")
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(toml_text(d), encoding="utf-8")
    return pfad


# ---------------------------------------------------------------------------- Laden

def _pruefe_schluessel(daten: dict, klasse, wo: str) -> None:
    erlaubt = {f.name for f in fields(klasse)}
    fremd = set(daten) - erlaubt
    if fremd:
        raise DateiFehler(f"Unbekannte Einstellung in {wo}: {', '.join(sorted(fremd))}. "
                          f"Erlaubt sind: {', '.join(sorted(erlaubt))}")


def _baue(klasse, daten: dict, wo: str):
    _pruefe_schluessel(daten, klasse, wo)
    daten = dict(daten)
    if klasse is AchsenStil and "pfeil" in daten:
        daten["pfeil"] = _baue(Pfeil, daten["pfeil"], f"{wo}.pfeil")
    for name in ("scheitel", "punkt1", "punkt2"):
        if name in daten:
            daten[name] = tuple(daten[name])
    try:
        return klasse(**daten)
    except TypeError as fehler:
        raise DateiFehler(f"Fehlende oder falsche Angabe in {wo}: {fehler}") from fehler


def aus_dict(daten: dict) -> Diagramm:
    version = daten.get("version", VERSION)
    if version > VERSION:
        raise DateiFehler(f"Die Datei hat Version {version}, dieses Programm kennt nur bis Version {VERSION}")
    bekannt = {"version", "schrift", "ebenen"} | set(_EINSTELLUNGEN) | set(_ELEMENTE)
    fremd = set(daten) - bekannt
    if fremd:
        raise DateiFehler(f"Unbekannte Abschnitte: {', '.join(sorted(fremd))}")

    einstellungen = {name.replace("_achse", ""): _baue(klasse, daten[name], f"[{name}]")
                     for name, klasse in _EINSTELLUNGEN.items() if name in daten}
    d = Diagramm(**einstellungen, schrift=daten.get("schrift", "serif"))

    def funktion_zu(id_, wo):
        try:
            f = d.element(id_)
        except KeyError:
            raise DateiFehler(f"{wo}: Es gibt keine Funktion mit der id {id_!r}") from None
        if not isinstance(f, Funktion):
            raise DateiFehler(f"{wo}: {id_!r} ist keine Funktion")
        return f

    for name in _ELEMENTE:  # Funktionen zuerst, damit Verweise auf sie aufgelöst werden können
        for nummer, eintrag in enumerate(daten.get(name, []), start=1):
            wo = f"[[{name}]] Nr. {nummer}"
            eintrag = dict(eintrag)
            if name == "punkt" and "auf" in eintrag:
                eintrag["auf"] = funktion_zu(eintrag["auf"], wo)
            if name == "steigungsdreieck" and "funktion" in eintrag:
                eintrag["funktion"] = funktion_zu(eintrag["funktion"], wo)
            if name == "winkel" and "geraden" in eintrag:
                eintrag["geraden"] = tuple(funktion_zu(g, wo) for g in eintrag["geraden"])
            element = _baue(_ELEMENTE[name], eintrag, wo)
            try:
                if name == "punkt" and element.y is None and element.auf is None:
                    raise ValueError("Punkt braucht entweder y oder auf")
                if name == "winkel":
                    d.winkel_geometrie(element)
                if name == "funktion" and element.farbe is None:
                    element.farbe = _naechste_farbe(d)
                d._einfuegen(element)
            except ValueError as fehler:
                raise DateiFehler(f"{wo}: {fehler}") from fehler

    if "ebenen" in daten:
        _ordne(d, daten["ebenen"])
    return d


def _naechste_farbe(d: Diagramm) -> str:
    from .diagramm import FARBEN
    return FARBEN[len(d.funktionen) % len(FARBEN)]


def _ordne(d: Diagramm, reihenfolge: list[str]) -> None:
    """Ebenen nach der Liste aus der Datei ordnen; nicht genannte Elemente behalten ihre Standardstelle."""
    nach_name = {e if isinstance(e, str) else e.id: e for e in d.ebenen}
    unbekannt = [n for n in reihenfolge if n not in nach_name]
    if unbekannt:
        raise DateiFehler(f"In 'ebenen' stehen unbekannte Namen: {', '.join(unbekannt)}")
    genannt = [nach_name[n] for n in reihenfolge]
    uebrige = [e for e in d.ebenen if not any(e is g for g in genannt)]
    d.ebenen = genannt
    for e in uebrige:
        if isinstance(e, str):
            d.ebenen.insert(FESTE_EBENEN.index(e), e)
        else:
            d._einfuegen_ohne_id(e)


def laden(pfad: str | Path) -> Diagramm:
    pfad = Path(pfad)
    try:
        daten = tomllib.loads(pfad.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as fehler:
        raise DateiFehler(f"{pfad.name} ist keine gültige TOML-Datei: {fehler}") from fehler
    return aus_dict(daten)
