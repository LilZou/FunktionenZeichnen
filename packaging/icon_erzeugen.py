"""Erzeugt das Programmsymbol in allen nötigen Größen und Formaten.

    .venv/bin/python packaging/icon_erzeugen.py

Ergebnis:
- src/funktionen_zeichnen/gui/symbol.png   (Fenster- und Taskleistensymbol, 256 px)
- packaging/symbol.ico                     (Windows-exe, 16–256 px)
- packaging/symbol.icns                    (macOS-App)
- packaging/symbol_vorschau.png            (alle Größen nebeneinander, zum Anschauen)

Jede Größe wird einzeln gezeichnet: Bei 16 px braucht es dickere Linien und kein Gitter,
sonst sieht man nichts.
"""

import io
from pathlib import Path

import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch
from PIL import Image

ORDNER = Path(__file__).resolve().parent
PAKET = ORDNER.parent / "src" / "funktionen_zeichnen" / "gui"

BLAU = "#1f4e9c"
ROT = "#c0392b"
GRUND = "#ffffff"
RAND = "#1f4e9c"


def zeichnen(px: int) -> Image.Image:
    fig = Figure(figsize=(1, 1), dpi=px)
    fig.patch.set_alpha(0)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_axis_off()

    def pt(anteil: float, mindest_px: float) -> float:
        """Linienstärke in pt: Anteil der Bildgröße, aber mindestens `mindest_px` Pixel."""
        return max(anteil * px, mindest_px) * 72 / px

    klein = px <= 24
    rand = 0.04 if px >= 32 else 0.0
    ax.add_patch(FancyBboxPatch((rand, rand), 1 - 2 * rand, 1 - 2 * rand,
                                boxstyle=f"round,pad=0,rounding_size={0.2 if px >= 32 else 0.12}",
                                facecolor=GRUND, edgecolor=RAND, linewidth=pt(0.025, 1.0)))

    # Koordinatensystem mit Kästchengitter
    links, rechts, unten, oben = (0.13, 0.89, 0.11, 0.89) if px >= 32 else (0.08, 0.94, 0.06, 0.94)
    x0, y0 = links + 0.10, unten + 0.10
    if px >= 32:
        for t in np.arange(x0 + 0.1, rechts - 0.05, 0.1):
            ax.plot([t, t], [unten + 0.02, oben - 0.06], color="#c9d3e6", lw=pt(0.006, 0.6),
                    solid_capstyle="butt")
        for t in np.arange(y0 + 0.1, oben - 0.05, 0.1):
            ax.plot([links + 0.02, rechts - 0.06], [t, t], color="#c9d3e6", lw=pt(0.006, 0.6),
                    solid_capstyle="butt")

    achse = dict(color="#222222", lw=pt(0.022, 1.0), solid_capstyle="butt", zorder=3)
    spitze = 0.08 if px >= 32 else 0.14
    ax.plot([links, rechts - spitze * 0.6], [y0, y0], **achse)
    ax.plot([x0, x0], [unten, oben - spitze * 0.6], **achse)
    ax.fill([rechts, rechts - spitze, rechts - spitze], [y0, y0 + spitze * 0.45, y0 - spitze * 0.45],
            color="#222222", zorder=3, lw=0)
    ax.fill([x0, x0 + spitze * 0.45, x0 - spitze * 0.45], [oben, oben - spitze, oben - spitze],
            color="#222222", zorder=3, lw=0)

    # Parabel (blau) und Gerade (rot), die sich schneiden
    xs = np.linspace(x0 - 0.02, rechts - 0.06, 400)
    mitte = (x0 + rechts) / 2 + 0.01
    ys = y0 + 0.12 + 3.4 * (xs - mitte) ** 2
    sichtbar = ys < oben - 0.03
    ax.plot(xs[sichtbar], ys[sichtbar], color=BLAU, lw=pt(0.055, 1.6), solid_capstyle="round", zorder=5)
    if px >= 24:
        gx = np.array([x0 + 0.02, rechts - 0.08])
        ax.plot(gx, y0 + 0.08 + 0.72 * (gx - x0), color=ROT, lw=pt(0.04, 1.2), solid_capstyle="round",
                zorder=4)

    puffer = io.BytesIO()
    fig.savefig(puffer, format="png", dpi=px, transparent=True)
    return Image.open(puffer).convert("RGBA").resize((px, px), Image.LANCZOS)


def main() -> None:
    groessen = [16, 24, 32, 48, 64, 128, 256, 512, 1024]
    bilder = {g: zeichnen(g) for g in groessen}
    bilder[256].save(PAKET / "symbol.png")
    ico = [16, 24, 32, 48, 64, 128, 256]
    bilder[256].save(ORDNER / "symbol.ico", sizes=[(g, g) for g in ico],
                     append_images=[bilder[g] for g in ico if g != 256])
    bilder[1024].save(ORDNER / "symbol.icns", append_images=[bilder[g] for g in (16, 32, 64, 128, 256, 512)])

    vorschau = Image.new("RGBA", (sum(groessen[:7]) + 10 * 8, 276), (240, 240, 240, 255))
    x = 10
    for g in groessen[:7]:
        vorschau.paste(bilder[g], (x, 10), bilder[g])
        x += g + 10
    vorschau.save(ORDNER / "symbol_vorschau.png")
    print("fertig:", PAKET / "symbol.png", ORDNER / "symbol.ico", ORDNER / "symbol.icns")


if __name__ == "__main__":
    main()
