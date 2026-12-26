"""Fenster „Über Funktionen zeichnen“: Version, Stand des Programms und Ansprechpartner."""

from __future__ import annotations

import subprocess
from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase, QPixmap
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPlainTextEdit, QVBoxLayout, QWidget

from .. import __version__

ANSPRECHPARTNER = "Patrick Hetzel"
PAKET = Path(__file__).resolve().parent.parent
STAND_DATEI = PAKET / "stand.txt"  # „2026-12-26 a1b2c3d“, entsteht beim Bauen der fertigen Programme


def stand() -> tuple[str, str] | None:
    """(Datum der letzten Änderung am Programm, Kennung des Commits) – None, wenn unbekannt.

    Im Projektordner fragt das Programm git; die gebauten Programme lesen die mitgelieferte Datei.
    """
    text = ""
    projekt = PAKET.parent.parent
    if (projekt / ".git").exists():
        try:
            text = subprocess.run(["git", "-C", str(projekt), "log", "-1", "--format=%cs %h", "--", "src"],
                                  capture_output=True, text=True, timeout=3).stdout
        except (OSError, subprocess.SubprocessError):
            pass
    if not text.strip() and STAND_DATEI.exists():
        text = STAND_DATEI.read_text(encoding="utf-8")
    try:
        tag, kennung = text.split()
        return date.fromisoformat(tag).strftime("%d.%m.%Y"), kennung
    except ValueError:
        return None


class InfoFenster(QDialog):
    def __init__(self, programm: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(f"Über {programm}")
        aussen = QVBoxLayout(self)
        aussen.setSpacing(14)
        zeile = QHBoxLayout()
        zeile.setSpacing(16)
        logo = QLabel()
        bild = QPixmap(str(Path(__file__).with_name("symbol.png")))
        if not bild.isNull():
            faktor = self.devicePixelRatioF()
            bild = bild.scaledToWidth(round(72 * faktor), Qt.TransformationMode.SmoothTransformation)
            bild.setDevicePixelRatio(faktor)
            logo.setPixmap(bild)
        zeile.addWidget(logo, 0, Qt.AlignmentFlag.AlignTop)
        s = stand()
        self.text = QLabel(
            f"<h2 style='margin:0'>{programm}</h2>"
            "<p>Funktionsgraphen für den Mathe- und Physikunterricht</p>"
            "<table cellspacing='0' cellpadding='2'>"
            f"<tr><td>Version:&nbsp;&nbsp;</td><td>{__version__}</td></tr>"
            f"<tr><td>Stand:&nbsp;&nbsp;</td><td>{f'{s[0]} ({s[1]})' if s else 'unbekannt'}</td></tr>"
            f"<tr><td>Ansprechpartner:&nbsp;&nbsp;</td><td>{ANSPRECHPARTNER}</td></tr></table>"
            f"<p>© 2026 {ANSPRECHPARTNER}<br>Freie Software unter der GNU General Public License (GPL),<br>"
            "Version 3 oder neuer – ohne jede Gewährleistung.</p>")
        # Markieren und Kopieren erlauben, z. B. um bei einer Rückfrage die Version zu nennen
        self.text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        zeile.addWidget(self.text, 1)
        aussen.addLayout(zeile)
        knoepfe = QDialogButtonBox()
        knoepfe.addButton("Schließen", QDialogButtonBox.ButtonRole.RejectRole)
        lizenz = knoepfe.addButton("Lizenztext …", QDialogButtonBox.ButtonRole.ActionRole)
        lizenz.clicked.connect(self.lizenz_zeigen)
        knoepfe.rejected.connect(self.reject)
        aussen.addWidget(knoepfe)

    def lizenz_zeigen(self) -> None:
        fenster = QDialog(self)
        fenster.setWindowTitle("GNU General Public License, Version 3 (englischer Originaltext)")
        layout = QVBoxLayout(fenster)
        text = QPlainTextEdit((PAKET / "LICENSE.txt").read_text(encoding="utf-8"))
        text.setReadOnly(True)
        text.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        layout.addWidget(text)
        fenster.resize(720, 560)
        fenster.exec()
