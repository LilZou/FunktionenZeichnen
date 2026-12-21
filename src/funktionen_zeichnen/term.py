"""Funktionsterme in Schulschreibweise einlesen und auswerten.

Erlaubt sind z. B. ``"0,5x^2 - 3"``, ``"2sin(x)"``, ``"e^(-x)"``, ``"ln(x)"``, ``"sqrt(x)"``.
Dezimaltrennzeichen ist das Komma (der Punkt geht auch), mehrere Funktionsargumente
werden mit Semikolon getrennt: ``"log(x; 2)"``.

Sicherheit: sympy wertet Terme intern als Python-Code aus. Deshalb werden vorher nur
erlaubte Zeichen und Namen zugelassen – wichtig, weil Diagramm-Dateien weitergegeben werden.
"""

from __future__ import annotations

import re
from typing import Callable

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


def _pruefen_und_umwandeln(text: str) -> str:
    """Prüft den Term auf erlaubte Zeichen/Namen und wandelt die Schulschreibweise in Python um."""
    if len(text) > 500:
        raise ValueError("Der Term ist zu lang")
    if not _ERLAUBTE_ZEICHEN.fullmatch(text):
        falsch = sorted(set(re.sub(r"[0-9A-Za-z\s+\-*/^().,;]", "", text)))
        raise ValueError(f"Nicht erlaubte Zeichen im Term: {' '.join(falsch)}")
    for name in re.findall(r"[A-Za-z]+", text):
        if name not in _ERLAUBTE_NAMEN:
            raise ValueError(f"Unbekannter Name im Term: {name!r} "
                             f"(Malzeichen vergessen? z. B. „x*sin(x)“ statt „xsin(x)“)")
    if re.search(r"\.\s*[A-Za-z]", text):
        raise ValueError("Ein Punkt darf nur in Zahlen vorkommen")
    return text.replace(",", ".").replace(";", ",")


def term_einlesen(text: str) -> sp.Expr:
    """Wandelt einen Term-Text in einen sympy-Ausdruck um (Variable: x)."""
    python_text = _pruefen_und_umwandeln(text)
    try:
        ausdruck = parse_expr(python_text, local_dict=dict(_NAMEN), transformations=_TRANSFORMATIONEN)
    except Exception as fehler:  # sympy wirft sehr verschiedene Fehlertypen
        raise ValueError(f"Term nicht lesbar: {text!r} ({fehler})") from fehler
    fremde = ausdruck.free_symbols - {X}
    if fremde:
        namen = ", ".join(sorted(str(s) for s in fremde))
        raise ValueError(f"Unbekannte Variable(n) im Term {text!r}: {namen}")
    return ausdruck


def zahl_einlesen(text: str) -> float:
    """Zahl aus einem Eingabefeld: „1,5“, „-2“, aber auch „pi/2“ oder „sqrt(2)“."""
    ausdruck = term_einlesen(text.strip())
    if ausdruck.free_symbols:
        raise ValueError(f"{text!r} ist keine Zahl (enthält x)")
    wert = complex(ausdruck.evalf())
    if wert.imag != 0 or not np.isfinite(wert.real):
        raise ValueError(f"{text!r} ist keine gültige Zahl")
    return wert.real


def polstellen(term: str | Callable, von: float, bis: float, punkte: int = 4000) -> list[float]:
    """Polstellen (senkrechte Asymptoten) im Intervall [von, bis].

    Bei Term-Texten exakt mit sympy, sonst näherungsweise über Vorzeichenwechsel mit Sprung.
    Hebbare Lücken wie bei (x^2-1)/(x-1) werden aussortiert.
    """
    werte = auswerter(term)
    kandidaten: list[float] = []
    if isinstance(term, str):
        try:
            menge = sp.singularities(term_einlesen(term), X, domain=sp.Interval(von, bis))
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


def auswerter(term: str | Callable) -> Callable[[np.ndarray], np.ndarray]:
    """Liefert eine Funktion, die ein numpy-Array von x-Werten auswertet.

    Ungültige Stellen (z. B. Wurzel aus negativen Zahlen) werden zu NaN.
    """
    if callable(term):
        roh = term
    else:
        roh = sp.lambdify(X, term_einlesen(term), modules="numpy")

    def werte(x: np.ndarray) -> np.ndarray:
        with np.errstate(all="ignore"):
            y = np.asarray(roh(x))
        if np.iscomplexobj(y):
            y = np.where(np.abs(y.imag) < 1e-12, y.real, np.nan)
        y = np.broadcast_to(y, np.shape(x)).astype(float)
        return np.where(np.isfinite(y), y, np.nan)

    return werte
