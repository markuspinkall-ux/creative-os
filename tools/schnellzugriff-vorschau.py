"""Vorschau des Schnellzugriffs (QuickPanel) mit Beispieldaten.
   QT_QPA_PLATFORM=offscreen python3 tools/schnellzugriff-vorschau.py bild.png [an|aus] [vpn-an|vpn-aus|vpn-leer] [teil]
   teil: network (Standard), volume, printer, calendar, konto – welcher Teil des Schnellzugriffs gezeigt wird"""
import sys
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlPropertyMap
from PySide6.QtQuick import QQuickView
from PySide6.QtQuickControls2 import QQuickStyle

ROOT = Path(__file__).resolve().parent.parent
out = sys.argv[1]
awake = len(sys.argv) > 2 and sys.argv[2] == "an"
vpn_state = sys.argv[3] if len(sys.argv) > 3 else "vpn-aus"
section = sys.argv[4] if len(sys.argv) > 4 else ""

QQuickStyle.setStyle("Basic")
app = QGuiApplication(sys.argv)
view = QQuickView()
view.engine().addImportPath(str(ROOT / "shell/creative_shell/qml"))
keep = []


def ctx(ctxname, **values):
    m = QQmlPropertyMap()
    for k, v in values.items():
        m.insert(k, v)
    keep.append(m)
    view.rootContext().setContextProperty(ctxname, m)


ctx("audioOutput", available=True, muted=False, value=40)
ctx("network", available=True, busy=False, connected=True, message="", ssid="Zuhause",
    wifiEnabled=True, wired=False,
    networks=[{"ssid": "Zuhause", "strength": 80, "secured": True, "inUse": True, "known": True}])
ctx("brightness", displays=[{"name": "Hauptbildschirm", "key": "1", "value": 70}])
ctx("printers", attention=False, available=True, name="Brother HL-L2350DW", statusText="Bereit")
ctx("session", keepAwake=awake, keepAwakeAvailable=True, avatar="", avatarPreview="", initials="MP",
    fullName="Markus Pinkall")
ctx("shell", panelFocus=section, quickPanelOpenOn="")
servers = [] if vpn_state == "vpn-leer" else [
    {"uuid": "u1", "name": "Proton VPN · Niederlande (NL-FREE#12)", "country": "Niederlande",
     "server": "NL-FREE#12", "active": vpn_state == "vpn-an"}]
ctx("vpn", available=True, busy=False, message="", servers=servers, connected=vpn_state == "vpn-an",
    activeCountry="Niederlande" if vpn_state == "vpn-an" else "", lastCountry="Niederlande" if servers else "",
    lastUuid="u1")
view.setResizeMode(QQuickView.SizeRootObjectToView)
view.setSource(QUrl.fromLocalFile(str(ROOT / "shell/creative_shell/qml/surfaces/QuickPanel.qml")))
for e in view.errors():
    print(e.toString())
view.resize(420, 1420)
view.show()


def shoot():
    view.grabWindow().save(out)
    print("gespeichert:", out)
    app.quit()


QTimer.singleShot(2500, shoot)
sys.exit(app.exec())
