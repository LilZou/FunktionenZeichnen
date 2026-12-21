import tomllib

import pytest

from funktionen_zeichnen import Achse, AchsenStil, DateiFehler, Diagramm, Pfeil, laden
from funktionen_zeichnen.datei import aus_dict, toml_text


def beispiel() -> Diagramm:
    d = Diagramm(x=Achse(-3, 6, subschritt=0.5), y=Achse(-2, 6, beschriftung="$v$ in $\\frac{m}{s}$"),
                 achsen=AchsenStil(pfeil=Pfeil(stil="offen")))
    g = d.funktion("0.5x + 1", id="g", beschriftung="$K_g$")
    h = d.funktion("-x + 4", id="h")
    d.steigungsdreieck(g, 4, 6)
    d.steigungswinkel(g, beschriftung=r"$\alpha$")
    d.schnittwinkel(g, h, beschriftung=r"$\gamma$")
    d.winkel((0, 0), (1, 0), (0, 1), beschriftung=None)
    d.punkt(2, auf=h, name="S", koordinaten=True)
    d.ueber(g, h)
    d.nach_vorne("zahlen")
    return d


def test_hin_und_zurueck(tmp_path):
    d = beispiel()
    pfad = d.als_toml(tmp_path / "diagramm")
    assert pfad.suffix == ".toml"
    neu = laden(pfad)
    assert toml_text(neu) == toml_text(d)
    assert neu.ebenen_uebersicht() == d.ebenen_uebersicht()
    assert neu.y.beschriftung == "$v$ in $\\frac{m}{s}$"
    assert neu.achsen.pfeil.stil == "offen"
    assert neu.element("S").auf is neu.element("h")
    assert neu.speichern(tmp_path / "bild").suffix == ".svg"


def test_datei_ist_lesbar():
    text = toml_text(beispiel())
    assert "[[funktion]]" in text and 'id = "g"' in text
    assert "beschriftung = '$\\gamma$'" in text      # Formeln ohne doppelte Backslashes
    assert 'beschriftung = ""' in text                # Winkel ohne Beschriftung bleibt ohne
    assert "staerke_pt" not in text.split("[[funktion]]")[1].split("[[")[0]  # Standardwerte weglassen
    tomllib.loads(text)


def test_winkel_folgt_geaenderter_geraden():
    daten = tomllib.loads(toml_text(beispiel()))
    daten["funktion"][0]["term"] = "x + 2"         # g ändern
    neu = aus_dict(daten)
    alpha = next(w for w in neu.winkel_liste if w.art == "steigung")
    assert neu.winkel_geometrie(alpha)[0] == pytest.approx((-2, 0))


def test_ebenen_ohne_liste_und_neue_elemente():
    daten = {"funktion": [{"id": "f", "term": "x^2"}, {"term": "x"}],
             "punkt": [{"x": 1, "auf": "f", "name": "P"}],
             "ebenen": ["gitter", "achsen", "zahlen", "achsentitel", "f"]}
    d = aus_dict(daten)
    assert [e if isinstance(e, str) else e.id for e in d.ebenen] == \
        ["gitter", "achsen", "zahlen", "achsentitel", "f", "f1", "P"]


@pytest.mark.parametrize("daten, meldung", [
    ({"funktion": [{"term": "x", "dicke": 2}]}, "Unbekannte Einstellung"),
    ({"punkt": [{"x": 1, "auf": "g"}]}, "keine Funktion mit der id"),
    ({"funktion": [{"term": "x^2", "id": "f"}], "winkel": [{"art": "steigung", "geraden": ["f"]}]}, "keine Gerade"),
    ({"funktion": [{"term": "x", "id": "f"}, {"term": "x^2", "id": "f"}]}, "schon vergeben"),
    ({"diagramm": {}}, "Unbekannte Abschnitte"),
    ({"funktion": [{"von": 1}]}, "Fehlende oder falsche Angabe"),
])
def test_verstaendliche_fehler(daten, meldung):
    with pytest.raises(DateiFehler, match=meldung):
        aus_dict(daten)


def test_kaputte_datei(tmp_path):
    pfad = tmp_path / "kaputt.toml"
    pfad.write_text("[x_achse\nstart = 1", encoding="utf-8")
    with pytest.raises(DateiFehler, match="keine gültige TOML-Datei"):
        laden(pfad)
