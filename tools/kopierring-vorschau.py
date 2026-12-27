"""Vorschau: Fortschrittsring am Dateien-Symbol in der Taskleiste und der Hinweis mit Balken beim Drüberfahren.
   QT_QPA_PLATFORM=offscreen python3 tools/kopierring-vorschau.py bild.png [hell|dunkel]"""
import sys
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlPropertyMap
from PySide6.QtQuick import QQuickView
from PySide6.QtQuickControls2 import QQuickStyle

ROOT = Path(__file__).resolve().parent.parent
QQuickStyle.setStyle("Basic")
app = QGuiApplication(sys.argv)
view = QQuickView()
view.engine().addImportPath(str(ROOT / "shell/creative_shell/qml"))
shell = QQmlPropertyMap()
shell.insert("taskTip", {"screen": "DP-1", "text": "Dateien", "x": 118.0, "count": 1, "key": "creative-files"})
view.rootContext().setContextProperty("shell", shell)
tasks = QQmlPropertyMap()
tasks.insert("progressMap", {"creative-files": {
    "value": 0.44, "text": "Kopiere 312 Dateien · 2,1 GB von 4,8 GB · noch ca. 1 Min."}})
view.rootContext().setContextProperty("tasks", tasks)
tip = QUrl.fromLocalFile(str(ROOT / "shell/creative_shell/qml/surfaces/TaskTip.qml")).toString()
qml = f'''
import QtQuick
import Creative
Rectangle {{
    width: 560; height: 160
    color: "#c9d3ea"
    Loader {{ x: 0; y: 0; width: parent.width; height: 96; source: "{tip}"; onLoaded: item.screenName = "DP-1" }}
    Rectangle {{
        y: 96; width: parent.width; height: 64; color: Theme.surface
        Row {{
            x: 14; anchors.verticalCenter: parent.verticalCenter; spacing: 10
            TaskButton {{ icon: "grid" }}
            TaskButton {{ icon: "browser"; running: true }}
            TaskButton {{ icon: "files"; running: true; active: true; progress: 0.44 }}
            TaskButton {{ icon: "terminal" }}
            TaskButton {{ icon: "music"; running: true }}
            TaskButton {{ icon: "files"; running: true; progress: 0.85 }}
        }}
    }}
}}
'''
Path("/tmp/kopierring-test.qml").write_text(qml)
view.setSource(QUrl.fromLocalFile("/tmp/kopierring-test.qml"))
for e in view.errors():
    print(e.toString())
view.show()
QTimer.singleShot(1500, lambda: (view.grabWindow().save(sys.argv[1]), print("Foto:", sys.argv[1]), app.quit()))
sys.exit(app.exec())
