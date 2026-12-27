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
    Bereich,
    Binomial,
    Diagramm,
    Funktion,
    Gitter,
    Flaeche,
    Kreis,
    Normal,
    Pfeil,
    Punkt,
    Steigungsdreieck,
    Strecke,
    Text,
    Vektor,
    Winkel,
    SIGMA_BEREICHE,
    pi_text,
)
from .term import zahl_einlesen

VERSION = 1

# Abschnitte für die Einstellungen und Listen für die Elemente
_EINSTELLUNGEN = {"x_achse": Achse, "y_achse": Achse, "gitter": Gitter, "achsen": AchsenStil}
# Reihenfolge beim Laden: erst Funktionen und Kreise, weil andere Elemente auf sie verweisen
_ELEMENTE = {"funktion": Funktion, "kreis": Kreis, "punkt": Punkt, "steigungsdreieck": Steigungsdreieck,
             "winkel": Winkel, "strecke": Strecke, "vektor": Vektor, "flaeche": Flaeche, "binomial": Binomial, "normal": Normal, "text": Text, "bereich": Bereich}
_VERWEIS_FUNKTION = {"auf", "funktion", "funktion1", "funktion2", "oben", "unten"}
_VERWEIS_KREIS = {"kreis", "kreis1", "kreis2"}
_PAARE = {"scheitel", "punkt1", "punkt2", "mittelpunkt", "anfang", "beschriftung_versatz"}
_VERWEIS_PUNKT = {"bezug1", "bezug2"}
# Zahlen, die in der Datei auch als Text stehen dürfen, z. B. "3pi/2" (beim Speichern so geschrieben)
_ZAHL_FELDER = {
    Achse: {"start", "ende", "schritt", "beschriftung_schritt", "subschritt", "skala_von", "skala_bis"},
    Funktion: {"von", "bis", "beschriftung_x"},
    Punkt: {"x", "y"},
    Steigungsdreieck: {"x1", "x2"},
    Strecke: {"x1", "x2"},
    Vektor: {"dx", "dy"},
    Flaeche: {"von", "bis"},
    Text: {"x", "y"},
    Binomial: {"p"},
    Normal: {"mu", "sigma", "von", "bis"},
    Bereich: {"von", "bis"},
}
_IMMER = {Achse: ("start", "ende", "schritt", "beschriftung"), Funktion: ("term",),
          Winkel: ("art", "beschriftung"), Vektor: ("dx", "dy"), Binomial: ("n", "p"), Normal: ("mu", "sigma")}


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
        if isinstance(wert, (Funktion, Kreis, Punkt, Vektor)):
            wert = wert.id
        elif isinstance(wert, tuple) and wert and isinstance(wert[0], Funktion):
            wert = [f.id for f in wert]
        elif is_dataclass(wert):
            wert = _als_dict(wert)
            if not wert:
                continue
        elif callable(wert):
            raise DateiFehler("Funktionen aus Python-Code (lambda) lassen sich nicht in einer Datei speichern")
        if feld.name in _ZAHL_FELDER.get(type(objekt), ()):
            wert = _pi_als_text(wert)
        elif isinstance(objekt, Achse) and feld.name == "zusatzwerte":
            wert = [_pi_als_text(w) for w in wert]
        ergebnis[feld.name] = wert
    if "id" in ergebnis:  # id zuerst, damit man jeden Block sofort zuordnen kann
        ergebnis = {"id": ergebnis.pop("id"), **ergebnis}
    return ergebnis


def _pi_als_text(wert):
    """π/2 → "pi/2", 3π → "3pi" (lesbarer als 1.5707963…); andere Zahlen bleiben Zahlen."""
    if not isinstance(wert, (int, float)) or isinstance(wert, bool) or float(wert).is_integer():
        return wert
    text = pi_text(wert)
    if text is None:
        return wert
    from fractions import Fraction
    bruch = Fraction(wert / math.pi).limit_denominator(24)
    p, n = bruch.numerator, bruch.denominator
    zaehler = "pi" if p == 1 else "-pi" if p == -1 else f"{p}pi"
    return zaehler if n == 1 else f"{zaehler}/{n}"


def als_dict(d: Diagramm) -> dict:
    daten: dict = {"version": VERSION}
    if d.schrift != "serif":
        daten["schrift"] = d.schrift
    if d.kaestchen_cm:
        daten["kaestchen_cm"] = d.kaestchen_cm
    daten["ebenen"] = [e if isinstance(e, str) else e.id for e in d.ebenen]
    if d.ausgeblendet:
        daten["ausgeblendet"] = sorted(d.ausgeblendet)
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
    _toml_tabelle({k: v for k, v in daten.items() if not isinstance(v, (dict, list)) or k in ("ebenen", "ausgeblendet")},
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
    for name in _PAARE:
        if name in daten:
            daten[name] = tuple(daten[name])
    for name in _ZAHL_FELDER.get(klasse, set()) & set(daten):
        daten[name] = _zahl(daten[name], f"{wo} {name}")
    if klasse is Achse:
        if "zusatzwerte" in daten:
            daten["zusatzwerte"] = tuple(_zahl(w, f"{wo} zusatzwerte") for w in daten["zusatzwerte"])
    try:
        return klasse(**daten)
    except TypeError as fehler:
        raise DateiFehler(f"Fehlende oder falsche Angabe in {wo}: {fehler}") from fehler


def _zahl(wert, wo: str) -> float:
    if isinstance(wert, str):
        try:
            return zahl_einlesen(wert)
        except ValueError as fehler:
            raise DateiFehler(f"{wo}: {fehler}") from fehler
    return wert


def aus_dict(daten: dict) -> Diagramm:
    version = daten.get("version", VERSION)
    if version > VERSION:
        raise DateiFehler(f"Die Datei hat Version {version}, dieses Programm kennt nur bis Version {VERSION}")
    bekannt = {"version", "schrift", "kaestchen_cm", "ebenen", "ausgeblendet"} | set(_EINSTELLUNGEN) | set(_ELEMENTE)
    fremd = set(daten) - bekannt
    if fremd:
        raise DateiFehler(f"Unbekannte Abschnitte: {', '.join(sorted(fremd))}")

    einstellungen = {name.replace("_achse", ""): _baue(klasse, daten[name], f"[{name}]")
                     for name, klasse in _EINSTELLUNGEN.items() if name in daten}
    kaestchen = daten.get("kaestchen_cm")
    if kaestchen is not None and (isinstance(kaestchen, bool) or not isinstance(kaestchen, (int, float))
                                  or not 0.1 <= kaestchen <= 5):
        raise DateiFehler("kaestchen_cm muss eine Zahl zwischen 0.1 und 5 sein")
    d = Diagramm(**einstellungen, schrift=daten.get("schrift", "serif"), kaestchen_cm=kaestchen)
    for name in daten.get("ausgeblendet", []):
        if name not in FESTE_EBENEN or name == "gitter":
            raise DateiFehler(f"ausgeblendet: {name!r} geht nicht – erlaubt sind achsen, zahlen, achsentitel")
        d.ausgeblendet.add(name)

    def funktion_zu(id_, wo):
        try:
            f = d.element(id_)
        except KeyError:
            raise DateiFehler(f"{wo}: Es gibt keine Funktion mit der id {id_!r}") from None
        if not isinstance(f, Funktion):
            raise DateiFehler(f"{wo}: {id_!r} ist keine Funktion")
        return f

    def punkt_zu(id_, wo):
        try:
            p = d.element(id_)
        except KeyError:
            raise DateiFehler(f"{wo}: Es gibt keinen Punkt mit der id {id_!r}") from None
        if not isinstance(p, Punkt):
            raise DateiFehler(f"{wo}: {id_!r} ist kein Punkt")
        return p

    def kreis_zu(id_, wo):
        try:
            k = d.element(id_)
        except KeyError:
            raise DateiFehler(f"{wo}: Es gibt keinen Kreis mit der id {id_!r}") from None
        if not isinstance(k, Kreis):
            raise DateiFehler(f"{wo}: {id_!r} ist kein Kreis")
        return k

    verbinden: list[tuple[Vektor, dict, str]] = []
    for name in _ELEMENTE:  # in dieser Reihenfolge, damit Verweise aufgelöst werden können
        for nummer, eintrag in enumerate(daten.get(name, []), start=1):
            wo = f"[[{name}]] Nr. {nummer}"
            eintrag = dict(eintrag)
            for schluessel in list(eintrag):
                if schluessel in _VERWEIS_FUNKTION and name != "funktion":
                    eintrag[schluessel] = funktion_zu(eintrag[schluessel], wo)
                elif schluessel in _VERWEIS_KREIS:
                    eintrag[schluessel] = kreis_zu(eintrag[schluessel], wo)
                elif schluessel in _VERWEIS_PUNKT:
                    eintrag[schluessel] = punkt_zu(eintrag[schluessel], wo)
            if name == "winkel" and "geraden" in eintrag:
                eintrag["geraden"] = tuple(funktion_zu(g, wo) for g in eintrag["geraden"])
            if name == "vektor":  # Vektoren können aneinander hängen: erst alle anlegen, dann verbinden
                verweise = {s: eintrag.pop(s) for s in ("bezug", "ende_bezug") if s in eintrag}
            element = _baue(_ELEMENTE[name], eintrag, wo)
            if name == "vektor":
                verbinden.append((element, verweise, wo))
            try:
                if name == "punkt":
                    d.punkt_lage(element)
                if name == "winkel":
                    d.winkel_geometrie(element)
                if name == "strecke":
                    d.strecken_punkte(element)
                if name == "binomial":
                    _pruefe_binomial(element)
                if name == "normal":
                    _pruefe_normal(element)
                if name == "flaeche" and element.streifen not in ("", "unter", "ober", "beide"):
                    raise ValueError(f"streifen: {element.streifen!r} geht nicht – erlaubt sind unter, ober, beide")
                if name == "flaeche" and not (type(element.streifen_anzahl) is int
                                              and 1 <= element.streifen_anzahl <= 500):
                    raise ValueError("streifen_anzahl muss eine ganze Zahl zwischen 1 und 500 sein")
                if name in ("strecke", "vektor") and not 0 < element.pfeil_mm <= 50:
                    raise ValueError("pfeil_mm muss zwischen 0 und 50 liegen")
                if name in ("strecke", "vektor") and element.pfeil_stil not in ("gefuellt", "offen"):
                    raise ValueError(f"pfeil_stil: {element.pfeil_stil!r} geht nicht – erlaubt sind gefuellt, offen")
                if name == "vektor" and not {element.bezug_teil, element.ende_teil} <= {"spitze", "anfang"}:
                    raise ValueError("bezug_teil und ende_teil: erlaubt sind spitze, anfang")
                if name == "strecke" and element.pfeil not in ("keine", "anfang", "ende", "beide"):
                    raise ValueError(f"pfeil: {element.pfeil!r} geht nicht – erlaubt sind keine, anfang, ende, beide")
                if name == "funktion" and element.farbe is None:
                    element.farbe = _naechste_farbe(d)
                d._einfuegen(element)
            except ValueError as fehler:
                raise DateiFehler(f"{wo}: {fehler}") from fehler

    for vektor, verweise, wo in verbinden:
        for schluessel, id_ in verweise.items():
            ziel = next((x for x in (*d.punkte, *d.vektoren) if x.id == id_), None)
            if ziel is None:
                raise DateiFehler(f"{wo}: Es gibt keinen Punkt oder Vektor mit der id {id_!r}")
            setattr(vektor, schluessel, ziel)
    for vektor, _, wo in verbinden:
        try:
            d.vektor_punkte(vektor)
        except ValueError as fehler:
            raise DateiFehler(f"{wo}: {fehler}") from fehler

    if "ebenen" in daten:
        _ordne(d, daten["ebenen"])
    return d


def _pruefe_binomial(b: Binomial) -> None:
    if type(b.n) is not int or not 1 <= b.n <= 1000:
        raise ValueError("n muss eine ganze Zahl zwischen 1 und 1000 sein")
    if isinstance(b.p, bool) or not isinstance(b.p, (int, float)) or not 0 <= b.p <= 1:
        raise ValueError("p muss eine Zahl zwischen 0 und 1 sein")
    if type(b.von) is not int or type(b.bis) is not int:
        raise ValueError("von und bis müssen ganze Zahlen sein")
    if b.markiert not in ("", "gleich", "hoechstens", "mindestens", "zwischen", *SIGMA_BEREICHE):
        raise ValueError(f"markiert: {b.markiert!r} geht nicht – erlaubt sind gleich, hoechstens, mindestens, zwischen, "
                         "sigma1, sigma2, sigma3")
    if isinstance(b.breite, bool) or not isinstance(b.breite, (int, float)) or not 0 < b.breite <= 1:
        raise ValueError("breite muss größer als 0 und höchstens 1 sein")


def _pruefe_normal(v: Normal) -> None:
    if not 0.01 <= v.sigma <= 10_000:
        raise ValueError("sigma muss zwischen 0,01 und 10000 liegen")
    if not abs(v.mu) <= 100_000:
        raise ValueError("mu muss zwischen −100000 und 100000 liegen")
    if v.markiert not in ("", "hoechstens", "mindestens", "zwischen", *SIGMA_BEREICHE):
        raise ValueError(f"markiert: {v.markiert!r} geht nicht – erlaubt sind hoechstens, mindestens, zwischen, "
                         "sigma1, sigma2, sigma3")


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
