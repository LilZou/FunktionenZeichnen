"""Terme in der Schulschreibweise als echte Formel darstellen (für die Ebenen-Kärtchen).

`term_latex("0,5x^2 - (x+1)/(x-2)")` → `0{,}5x^{2} - \\dfrac{x+1}{x-2}` – in der Reihenfolge,
in der der Term eingegeben wurde (sympy würde umsortieren). matplotlib zeichnet daraus ein Bild.
Kann der Term nicht gelesen werden, gibt es None (dann zeigt das Kärtchen den Text).
"""

from __future__ import annotations

import io
import re

_FUNKTIONEN = {
    "sin": r"\sin", "cos": r"\cos", "tan": r"\tan", "cot": r"\cot",
    "sinh": r"\sinh", "cosh": r"\cosh", "tanh": r"\tanh",
    "asin": r"\arcsin", "acos": r"\arccos", "atan": r"\arctan",
    "arcsin": r"\arcsin", "arccos": r"\arccos", "arctan": r"\arctan",
    "ln": r"\ln", "log": r"\ln", "lg": r"\lg",
}
_SONDER = {"sqrt", "wurzel", "abs", "betrag", "exp", "floor", "ceiling", "sign"}

_TOKEN = re.compile(r"\s*(?:(\d+(?:[.,]\d*)?|[.,]\d+)|([A-Za-z][A-Za-z0-9_]*)('*)|(\*\*|[-+*/^();]))")


class _Fehler(Exception):
    pass


def _tokens(text: str) -> list[tuple[str, str]]:
    text = re.sub(r"[′’´`]", "'", text).replace("″", "''").replace("‴", "'''")
    ergebnis, pos = [], 0
    while pos < len(text):
        if text[pos:].strip() == "":
            break
        m = _TOKEN.match(text, pos)
        if not m or m.end() == pos:
            raise _Fehler(text[pos:])
        zahl, name, striche, zeichen = m.groups()
        if zahl is not None:
            ergebnis.append(("zahl", zahl))
        elif name is not None:
            ergebnis.append(("name", name + striche))
        else:
            ergebnis.append(("op", "^" if zeichen == "**" else zeichen))
        pos = m.end()
    return ergebnis


class _Leser:
    """Rekursiver Abstieg: Summe → Produkt → Potenz → Grundbaustein. Liefert (LaTeX, Art)."""

    def __init__(self, tokens, eigene: set[str]):
        self.t, self.i, self.eigene = tokens, 0, eigene

    def sieh(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def nimm(self, wert=None):
        art, w = self.sieh()
        if art is None or (wert is not None and w != wert):
            raise _Fehler(wert)
        self.i += 1
        return art, w

    def summe(self) -> str:
        teile = []
        art, w = self.sieh()
        if w in ("+", "-"):
            self.nimm()
            teile.append("-" if w == "-" else "")
        teile.append(self.produkt())
        while self.sieh()[1] in ("+", "-"):
            _, w = self.nimm()
            teile.append(f" {w} ")
            teile.append(self.produkt())
        return "".join(teile)

    def produkt(self) -> str:
        links = self.potenz()
        while True:
            art, w = self.sieh()
            if w == "/":
                self.nimm()
                rechts = self.potenz()
                links = (rf"\dfrac{{{_ohne_klammern(links)}}}{{{_ohne_klammern(rechts)}}}", "bruch")
                continue
            if w == "*":
                self.nimm()
            elif not (art in ("zahl", "name") or w == "("):
                return links[0]
            rechts = self.potenz()  # 2*x, 2x, 3(x+1), x sin(x)
            if _beginnt_mit_ziffer(rechts[0]) or (w == "*" and rechts[1] == "zahl"):
                trenner = r" \cdot "  # 2·3, x·2
            elif rechts[1] == "funktion" or links[1] == "funktion":
                trenner = r"\,"
            else:
                trenner = ""
            links = (f"{links[0]}{trenner}{rechts[0]}", "produkt")

    def potenz(self):
        art, w = self.sieh()
        if w == "-":  # −x^2 innerhalb eines Produkts, z. B. 2*-x
            self.nimm()
            basis = self.potenz()
            return (f"-{basis[0]}", "produkt")
        basis = self.grund()
        if self.sieh()[1] == "^":
            self.nimm()
            exp_art, exp_w = self.sieh()
            if exp_w == "-":
                self.nimm()
                hoch = self.potenz()
                hoch = ("-" + _ohne_klammern(hoch), "produkt")
            else:
                hoch = self.potenz()
            b = basis[0] if basis[1] in ("zahl", "name", "klammer", "betrag") else _klammer(basis[0])
            hoch_text = _ohne_klammern(hoch).replace(r"\dfrac", r"\frac")  # im Exponenten klein
            return (f"{b}^{{{hoch_text}}}", "potenz")
        return basis

    def grund(self):
        art, w = self.nimm()
        if art == "zahl":
            return (w.replace(".", ",").replace(",", "{,}"), "zahl")
        if art == "op" and w == "(":
            innen = self.summe()
            self.nimm(")")
            return (_klammer(innen), "klammer")
        if art != "name":
            raise _Fehler(w)
        name, striche = w.rstrip("'"), w[len(w.rstrip("'")):]
        if self.sieh()[1] == "(":
            return self.aufruf(name, striche)
        if name == "pi":
            return (r"{\pi}", "name")
        if name in ("x", "e") or len(name) == 1:
            return (name, "name")
        if all(z in "xe" for z in name):  # xe, ex … (eigentlich ungültig, nur zur Sicherheit)
            return (" ".join(name), "name")
        return (rf"\mathrm{{{name}}}", "name")

    def aufruf(self, name: str, striche: str):
        self.nimm("(")
        argumente = [self.summe()]
        while self.sieh()[1] in (";", ","):
            self.nimm()
            argumente.append(self.summe())
        self.nimm(")")
        a = argumente[0]
        if name in ("sqrt", "wurzel"):
            return (rf"\sqrt{{{a}}}", "zahl")
        if name in ("abs", "betrag"):
            return (rf"\left|{a}\right|" if _hoch(a) else f"|{a}|", "betrag")
        if name == "exp":
            return (rf"e^{{{a}}}", "potenz")
        if name in _FUNKTIONEN:
            return (_FUNKTIONEN[name] + _klammer(a), "funktion")
        if name in _SONDER:
            return (rf"\mathrm{{{name}}}" + _klammer(a), "funktion")
        kopf = (name if len(name) == 1 else rf"\mathrm{{{name}}}") + r"\prime" * len(striche)
        return (kopf + _klammer("; ".join(argumente)), "klammer")


def _hoch(text: str) -> bool:
    """Ist der Inhalt höher als eine Zeile (Bruch, Wurzel)? Dann mitwachsende Klammern."""
    return any(k in text for k in (r"\frac", r"\dfrac", r"\sqrt"))


def _klammer(innen: str) -> str:
    return rf"\left({innen}\right)" if _hoch(innen) else f"({innen})"


def _ohne_klammern(teil) -> str:
    """(x+1)/(x−2) → Zähler/Nenner ohne die Klammern, die nur der Eingabe dienten."""
    text, art = teil if isinstance(teil, tuple) else (teil, "")
    if art != "klammer":
        return text
    for auf, zu in ((r"\left(", r"\right)"), ("(", ")")):
        if text.startswith(auf) and text.endswith(zu) and _ausgeglichen(text[len(auf):-len(zu)]):
            return text[len(auf):-len(zu)]
    return text


def _ausgeglichen(text: str) -> bool:
    tiefe = 0
    for zeichen in re.sub(r"\\left|\\right", "", text):
        tiefe += {"(": 1, ")": -1}.get(zeichen, 0)
        if tiefe < 0:
            return False
    return tiefe == 0


def _beginnt_mit_ziffer(text: str) -> bool:
    return bool(re.match(r"\d", text))


def term_latex(text: str, eigene: set[str] | None = None) -> str | None:
    """Term → LaTeX für matplotlib-mathtext, oder None, wenn er sich nicht lesen lässt."""
    try:
        leser = _Leser(_tokens(text), eigene or set())
        ergebnis = leser.summe()
        if leser.i != len(leser.t):
            return None
        return ergebnis
    except (_Fehler, RecursionError):
        return None


def formel_png(formel: str, farbe: str, dpi: float, groesse_pt: float = 12) -> bytes:
    """mathtext-Formel (mit $…$) als PNG mit durchsichtigem Hintergrund."""
    import matplotlib
    from matplotlib.figure import Figure
    with matplotlib.rc_context({"mathtext.fontset": "stix", "font.size": groesse_pt}):
        fig = Figure(figsize=(0.01, 0.01))
        fig.text(0, 0, formel, color=farbe)
        puffer = io.BytesIO()
        fig.savefig(puffer, format="png", dpi=dpi, transparent=True, bbox_inches="tight", pad_inches=0.02)
    return puffer.getvalue()
