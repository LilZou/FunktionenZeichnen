"""Funktionsterme in Schulschreibweise einlesen und auswerten.

Erlaubt sind z. B. ``"0,5x^2 - 3"``, ``"2sin(x)"``, ``"e^(-x)"``, ``"ln(x)"``, ``"sqrt(x)"``.
Dezimaltrennzeichen ist das Komma (der Punkt geht auch), mehrere Funktionsargumente
werden mit Semikolon getrennt: ``"log(x; 2)"``.

Andere Funktionen des Diagramms dürfen im Term vorkommen, z. B. ``"f(x-2) + 1"`` oder ``"2g(x)"``.
Dafür wird ein Wörterbuch ``funktionen`` (Name → Term) übergeben. Dazu gehören auch
Ableitungen ``"f'(x)"``, ``"f''(x)"`` und Stammfunktionen: ``"F(x)"`` ist die Stammfunktion von f
(mit C = 0), sofern es eine Funktion f gibt – sonst ist F ein ganz normaler Name.

Sicherheit: sympy wertet Terme intern als Python-Code aus. Deshalb werden vorher nur
erlaubte Zeichen und Namen zugelassen – wichtig, weil Diagramm-Dateien weitergegeben werden.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Callable, Mapping

import numpy as np
import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

X = sp.Symbol("x", real=True)

_TRANSFORMATIONEN = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)

_NAMEN = {
    "x": X,
    "e": sp.E,
    "pi": sp.pi,
    "ln": sp.log,
    "log": sp.log,
    "lg": lambda a: sp.log(a, 10),
    "sqrt": sp.sqrt,
    "wurzel": sp.sqrt,
    "abs": sp.Abs,
    "betrag": sp.Abs,
}

# Namen, die in Termen vorkommen dürfen (alles andere wird abgelehnt)
_ERLAUBTE_NAMEN = set(_NAMEN) | {
    "sin", "cos", "tan", "cot", "asin", "acos", "atan", "arcsin", "arccos", "arctan",
    "sinh", "cosh", "tanh", "exp", "floor", "ceiling", "sign",
}
_NAMEN.update({"arcsin": sp.asin, "arccos": sp.acos, "arctan": sp.atan})
_ERLAUBTE_ZEICHEN = re.compile(r"[0-9A-Za-z\s+\-*/^().,;]*")


RESERVIERTE_NAMEN = frozenset(_ERLAUBTE_NAMEN)  # dürfen nicht als Funktionsname vergeben werden

Funktionen = Mapping[str, "str | Callable"]


def _pruefen_und_umwandeln(text: str, eigene_namen: frozenset[str] = frozenset()) -> str:
    """Prüft den Term auf erlaubte Zeichen/Namen und wandelt die Schulschreibweise in Python um."""
    if len(text) > 500:
        raise ValueError("Der Term ist zu lang")
    if not _ERLAUBTE_ZEICHEN.fullmatch(text):
        falsch = sorted(set(re.sub(r"[0-9A-Za-z\s+\-*/^().,;]", "", text)))
        raise ValueError(f"Nicht erlaubte Zeichen im Term: {' '.join(falsch)}")
    tiefe = 0
    for zeichen in text:
        tiefe += {"(": 1, ")": -1}.get(zeichen, 0)
        if tiefe < 0:
            raise ValueError("Zu viele schließende Klammern )")
    if tiefe:
        raise ValueError("Es fehlt eine schließende Klammer )" if tiefe == 1
                         else f"Es fehlen {tiefe} schließende Klammern )")
    for treffer in re.finditer(r"[A-Za-z][A-Za-z0-9_]*", text):
        name = treffer.group()
        if name in eigene_namen:
            if not re.match(r"\s*\(", text[treffer.end():]):
                raise ValueError(f"Nach {name!r} fehlt die Klammer, z. B. {name}(x) oder {name}(x-2)")
            continue
        buchstaben = re.match(r"[A-Za-z]+", name).group()
        if buchstaben not in _ERLAUBTE_NAMEN:
            zusammengeklebt = len(buchstaben) > 1 and any(
                n in buchstaben for n in _ERLAUBTE_NAMEN | eigene_namen if len(n) > 1 or n == "x")
            hilfe = (f" – eine Funktion {buchstaben!r} gibt es nicht"
                     if re.match(r"\s*\(", text[treffer.end():]) and not zusammengeklebt
                     else " (Malzeichen vergessen? z. B. „x*sin(x)“ statt „xsin(x)“)")
            raise ValueError(f"Unbekannter Name im Term: {buchstaben!r}{hilfe}")
    if re.search(r"\.\s*[A-Za-z]", text):
        raise ValueError("Ein Punkt darf nur in Zahlen vorkommen")
    return text.replace(",", ".").replace(";", ",")


_STRICHE = {"'": 1, "′": 1, "’": 1, "´": 1, "`": 1, "″": 2, "‴": 3}
_ABL = "Ableitung"  # interner Name: f''(x) → fAbleitung2(x)


def bezug_muster(name: str) -> str:
    """Regulärer Ausdruck für Bezüge auf die Funktion `name` in einem Term:
    f(…), f'(…), f''(…) und die Stammfunktion F(…), F'(…)."""
    namen = [re.escape(name)]
    if name[:1].islower():
        namen.append(re.escape(name[0].upper() + name[1:]))
    return rf"(?<![A-Za-z0-9_])({'|'.join(namen)})(?=\s*['′″‴’]*\s*\()"


def stammfunktions_namen(funktionen) -> dict[str, str]:
    """Großbuchstabe → Funktion: {"F": "f", "G": "g", "F1": "f1"} für alle f, g, f1 des Diagramms."""
    ergebnis = {}
    for n in funktionen:
        if n[:1].islower():
            gross = n[0].upper() + n[1:]
            if gross not in RESERVIERTE_NAMEN:
                ergebnis[gross] = n
    return ergebnis


def _striche_umwandeln(text: str, bekannte: set[str]) -> tuple[str, set[str]]:
    """f'(x) → fAbleitung1(x); liefert den neuen Text und die vorkommenden internen Namen."""
    text = "".join("'" * _STRICHE[z] if z in _STRICHE else z for z in text)
    neue: set[str] = set()

    def ersetzen(treffer):
        name, striche = treffer.group(1), len(treffer.group(2))
        if name not in bekannte:
            raise ValueError(f"Ableitung {name}{chr(39) * striche}: eine Funktion {name!r} gibt es nicht")
        if striche > 10:
            raise ValueError("Höchstens 10 Ableitungen")
        intern = f"{name}{_ABL}{striche}"
        neue.add(intern)
        return intern

    text = re.sub(r"([A-Za-z][A-Za-z0-9_]*)\s*('+)", ersetzen, text)
    return text, neue


def term_einlesen(text: str, funktionen: Funktionen | None = None, name: str | None = None,
                  _stapel: tuple[str, ...] = ()) -> sp.Expr:
    """Wandelt einen Term-Text in einen sympy-Ausdruck um (Variable: x).

    `funktionen`: andere Funktionen (Name → Term), auf die sich der Term beziehen darf –
    auch als Ableitung f'(x) oder Stammfunktion F(x).
    `name`: Name der Funktion selbst – damit wird z. B. f(x) = f(x-1) als Kreisbezug erkannt.
    """
    funktionen = {n: t for n, t in (funktionen or {}).items() if n not in RESERVIERTE_NAMEN}
    stamm = stammfunktions_namen(funktionen)
    stapel = _stapel + ((name,) if name else ())
    text_intern, abgeleitet = _striche_umwandeln(text, set(funktionen) | set(stamm))
    eigene = set(funktionen) | set(stamm) | abgeleitet
    python_text = _pruefen_und_umwandeln(text_intern, frozenset(eigene))
    lokal = dict(_NAMEN)
    lokal.update({n: sp.Function(n) for n in eigene})
    try:
        ausdruck = parse_expr(python_text, local_dict=lokal, transformations=_TRANSFORMATIONEN)
    except Exception as fehler:  # sympy wirft sehr verschiedene Fehlertypen
        raise ValueError(f"Term nicht lesbar: {text!r} ({fehler})") from fehler
    if eigene:
        ausdruck = _bezuege_einsetzen(ausdruck, funktionen, stamm, stapel)
    fremde = ausdruck.free_symbols - {X}
    if fremde:
        namen = ", ".join(sorted(str(s) for s in fremde))
        raise ValueError(f"Unbekannte Variable(n) im Term {text!r}: {namen}")
    return ausdruck


def _bezuege_einsetzen(ausdruck: sp.Expr, funktionen: Funktionen, stamm: dict[str, str],
                       stapel: tuple[str, ...]) -> sp.Expr:
    """f(x-2) → Term von f mit x-2 statt x; f'(x) → Ableitung; F(x) → Stammfunktion von f.
    Auch mehrstufig; Kreisbezüge werden gemeldet."""
    from sympy.core.function import AppliedUndef

    def term_von(n: str) -> sp.Expr:
        if n in stapel:
            kette = " → ".join(stapel[stapel.index(n):] + (n,))
            raise ValueError(f"Kreisbezug: {kette}")
        term = funktionen[n]
        if not isinstance(term, str):
            raise ValueError(f"{n} ist in Python-Code definiert und kann nicht in einem Term stehen")
        return term_einlesen(term, funktionen, name=n, _stapel=stapel)

    def einsetzen(aufruf):
        n = aufruf.func.__name__
        grund, _, striche = n.partition(_ABL)
        k = int(striche) if striche else 0
        anzeige = grund + "'" * k
        if len(aufruf.args) != 1:
            raise ValueError(f"{anzeige}(…) braucht genau ein Argument")
        if grund in stamm:  # Stammfunktion F von f (hat Vorrang vor einer Funktion namens F)
            innen = term_von(stamm[grund])
            innen = sp.diff(innen, X, k - 1) if k >= 1 else stammfunktion(innen)
        else:
            innen = term_von(grund)
            if k:
                innen = sp.diff(innen, X, k)
                if innen.has(sp.Derivative):
                    raise ValueError(f"{anzeige}(x) lässt sich nicht bilden")
        return innen.subs(X, aufruf.args[0])

    try:
        return ausdruck.replace(lambda e: isinstance(e, AppliedUndef), einsetzen)
    except RecursionError:
        raise ValueError("Die Funktionen beziehen sich zu tief aufeinander") from None


@lru_cache(maxsize=256)
def stammfunktion(ausdruck: sp.Expr) -> sp.Expr:
    """Eine Stammfunktion (C = 0). Exakt mit sympy, sonst numerisch mit F(0) = 0.

    ln(x) wird zu ln|x|, damit z. B. die Stammfunktion von 1/x auch für x < 0 gezeichnet wird.
    """
    try:
        ergebnis = sp.integrate(ausdruck, X, manual=True)
        if not ergebnis.has(sp.Integral):
            ergebnis = ergebnis.replace(lambda e: isinstance(e, sp.log), lambda e: sp.log(sp.Abs(e.args[0])))
            # Sonderfunktionen wie erfi (aus e^(x²)) kann numpy nicht rechnen → dann numerisch
            with np.errstate(all="ignore"):
                sp.lambdify(X, ergebnis, modules="numpy")(np.array([0.5, 1.5]))
            return ergebnis
    except Exception:  # sympy gibt bei schwierigen Integralen sehr verschiedene Fehler
        pass
    return _numerische_stammfunktion(ausdruck)


_zaehler = iter(range(1, 10 ** 9))


def _numerische_stammfunktion(ausdruck: sp.Expr) -> sp.Expr:
    """Stammfunktion durch numerisches Integrieren von 0 bis x (Trapezregel auf feinem Raster)."""
    from sympy.utilities.lambdify import implemented_function

    f = sp.lambdify(X, ausdruck, modules="numpy")

    def stamm(x):
        x = np.asarray(x, dtype=float)
        flach = x.ravel()
        endlich = flach[np.isfinite(flach)]
        if endlich.size == 0:
            return np.full(x.shape, np.nan)
        von, bis = min(0.0, endlich.min()), max(0.0, endlich.max())
        if bis == von:
            return np.zeros(x.shape)
        raster = np.linspace(von, bis, 20001)
        with np.errstate(all="ignore"):
            y = np.broadcast_to(np.asarray(f(raster), dtype=complex), raster.shape)
        y = np.where(np.abs(y.imag) < 1e-12, y.real, np.nan)
        summe = np.concatenate([[0.0], np.cumsum((y[1:] + y[:-1]) / 2 * np.diff(raster))])
        summe -= np.interp(0.0, raster, summe)
        return np.interp(flach, raster, summe).reshape(x.shape)

    name = f"Stammfunktion_{next(_zaehler)}"
    return implemented_function(sp.Function(name), stamm)(X)


def zahl_einlesen(text: str) -> float:
    """Zahl aus einem Eingabefeld: „1,5“, „-2“, aber auch „pi/2“ oder „sqrt(2)“."""
    ausdruck = term_einlesen(text.strip())
    if ausdruck.free_symbols:
        raise ValueError(f"{text!r} ist keine Zahl (enthält x)")
    wert = complex(ausdruck.evalf())
    if wert.imag != 0 or not np.isfinite(wert.real):
        raise ValueError(f"{text!r} ist keine gültige Zahl")
    return wert.real


def polstellen(term: str | Callable, von: float, bis: float, punkte: int = 4000,
               funktionen: Funktionen | None = None, name: str | None = None) -> list[float]:
    """Polstellen (senkrechte Asymptoten) im Intervall [von, bis].

    Bei Term-Texten exakt mit sympy, sonst näherungsweise über Vorzeichenwechsel mit Sprung.
    Hebbare Lücken wie bei (x^2-1)/(x-1) werden aussortiert.
    """
    werte = auswerter(term, funktionen, name)
    kandidaten: list[float] = []
    if isinstance(term, str):
        try:
            menge = sp.singularities(term_einlesen(term, funktionen, name), X, domain=sp.Interval(von, bis))
            kandidaten = [float(k) for k in menge] if menge.is_finite_set else []
        except Exception:
            kandidaten = []
    if not kandidaten:
        xs = np.linspace(von, bis, punkte)
        ys = werte(xs)
        sprung = np.abs(np.diff(ys)) > 1e3 * (np.nanmedian(np.abs(ys)) + 1)
        ergebnis = []
        for a, b in zip(xs[:-1][sprung], xs[1:][sprung]):
            ya = werte(np.array([a]))[0]
            if np.sign(ya) == np.sign(werte(np.array([b]))[0]):
                ergebnis.append((a + b) / 2)  # z. B. 1/x²: kein Vorzeichenwechsel, Mitte genügt
                continue
            for _ in range(60):  # Intervallhalbierung auf den Vorzeichenwechsel
                m = (a + b) / 2
                if np.sign(werte(np.array([m]))[0]) == np.sign(ya):
                    a = m
                else:
                    b = m
            ergebnis.append((a + b) / 2)
        return ergebnis

    ergebnis = []
    for k in sorted(kandidaten):
        nah = werte(np.array([k - 1e-6, k + 1e-6]))
        if np.max(np.nan_to_num(np.abs(nah), nan=0.0)) > 1e4:
            ergebnis.append(k)
    return ergebnis


def auswerter(term: str | Callable, funktionen: Funktionen | None = None,
              name: str | None = None) -> Callable[[np.ndarray], np.ndarray]:
    """Liefert eine Funktion, die ein numpy-Array von x-Werten auswertet.

    Ungültige Stellen (z. B. Wurzel aus negativen Zahlen) werden zu NaN.
    """
    if callable(term):
        roh = term
    else:
        roh = sp.lambdify(X, term_einlesen(term, funktionen, name), modules="numpy")

    def werte(x: np.ndarray) -> np.ndarray:
        with np.errstate(all="ignore"):
            y = np.asarray(roh(x))
        if np.iscomplexobj(y):
            y = np.where(np.abs(y.imag) < 1e-12, y.real, np.nan)
        y = np.broadcast_to(y, np.shape(x)).astype(float)
        return np.where(np.isfinite(y), y, np.nan)

    return werte
