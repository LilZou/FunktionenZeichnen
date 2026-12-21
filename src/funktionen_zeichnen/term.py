"""Funktionsterme in Schulschreibweise einlesen und auswerten.

Erlaubt sind z. B. ``"0.5x^2 - 3"``, ``"2sin(x)"``, ``"e^(-x)"``, ``"ln(x)"``, ``"sqrt(x)"``.
Dezimaltrennzeichen ist der Punkt (das Komma trennt Funktionsargumente).
"""

from __future__ import annotations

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


def term_einlesen(text: str) -> sp.Expr:
    """Wandelt einen Term-Text in einen sympy-Ausdruck um (Variable: x)."""
    try:
        ausdruck = parse_expr(text, local_dict=dict(_NAMEN), transformations=_TRANSFORMATIONEN)
    except Exception as fehler:  # sympy wirft sehr verschiedene Fehlertypen
        raise ValueError(f"Term nicht lesbar: {text!r} ({fehler})") from fehler
    fremde = ausdruck.free_symbols - {X}
    if fremde:
        namen = ", ".join(sorted(str(s) for s in fremde))
        raise ValueError(f"Unbekannte Variable(n) im Term {text!r}: {namen}")
    return ausdruck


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
