"""Gemeinsame Einrichtung der Tests.

Qt-Objekte müssen geordnet aufgeräumt werden, bevor Python sich beendet – sonst kann es
beim Beenden zu einem Absturz (Segmentation fault) kommen, obwohl alle Tests bestanden haben.
"""

import gc
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session", autouse=True)
def qt_aufraeumen():
    yield
    try:
        from PySide6.QtCore import QCoreApplication, QEvent
        from PySide6.QtWidgets import QApplication
    except ImportError:
        return
    app = QApplication.instance()
    if app is None:
        return
    for fenster in app.topLevelWidgets():
        fenster.close()
        fenster.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
    gc.collect()
