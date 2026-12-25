"""Design von Gibeon OS: seit Dez. 2026 nur noch „Aurora“ – hell, Pastellwellen, Akzent Indigo.
Intern heißt das helle Design weiter „porzellan“ (Farbtabellen, Symbole „icons-light“, KDE-Schema
CreativePorzellan). Graphit (dunkel), die Wahl der Akzentfarbe und das Einfärben gibt es nicht mehr:
read() liefert immer ("porzellan", "blau"), egal was in look.conf steht.

Gespeichert in ~/.config/creative-os/look.conf (INI, wird auch von QML gelesen: Theme.qml).
Python-Programme mit eigenen Farben holen sich hier ihre Palette: palette().
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import configparser
import os
import shutil
import subprocess
from pathlib import Path

DESIGNS = ("porzellan",)
ACCENTS = {"blau": ("#8fb3ff", "#4f5be3"), "gruen": ("#6fdcc0", "#1f9e7f"),
           "orange": ("#ffb07a", "#d9773a"), "lila": ("#c3a6ff", "#7c4ddb"),
           "grau": ("#444448", "#505055")}      # dunkles Grau, helle Schrift darauf

GRAPHIT = {"ground": "#12151b", "surface": "#1c2029", "side": "#171a22", "raised": "#232836",
           "track": "#3a4252", "line": "#2a303d", "text": "#dce6ff", "muted": "#9aa6c4", "dim": "#6f7a92",
           "accent": "#8fb3ff", "accentText": "#12151b", "accentHover": "#a6c3ff", "select": "#2a3a5c",
           "flame": "#ffb07a", "ok": "#6fdcc0", "danger": "#ff8a8e", "star": "#f2d58a", "view": "#161920"}
PORZELLAN = {"ground": "#eef0f8", "surface": "#ffffff", "side": "#f5f6fb", "raised": "#f0f1f9",
             "track": "#d6d9ec", "line": "#e0e3f0", "text": "#1b1f3a", "muted": "#5c6283", "dim": "#8b90ab",
             "accent": "#4f5be3", "accentText": "#ffffff", "accentHover": "#4250d6", "select": "#e2e4fb",
             "flame": "#d9773a", "ok": "#1f9e7f", "danger": "#d23c45", "star": "#c99a1e", "view": "#ffffff"}



def path():
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "creative-os" / "look.conf"


def read():
    cp = configparser.ConfigParser()
    try:
        cp.read(path(), encoding="utf-8")
    except (OSError, configparser.Error):
        pass
    return "porzellan", "blau"        # Aurora: fest hell, fest Indigo


# Tönung in der Akzentfarbe (Systemsteuerung › Darstellung): Fenster, Fensterrahmen und Startmenü
# nehmen den Farbton der Akzentfarbe an – Sättigung und Helligkeit bleiben die des Designs (so dezent
# wie das Blaugrau von Graphit/Porzellan). Blau = Design unverändert, Grau = neutral grau.
# Dazu die Deckkraft des Startmenüs 10–100 % (0 = Standard des Designs).
# (Bis Dez. 2026 gab es freie Farbregler windowHue/menuHue – werden nicht mehr gelesen.)
COLOR_KEYS = {"accentTint": 1, "menuOpacity": 0}
TINT_HUES = {"gruen": 164, "orange": 24, "lila": 260}     # Farbton der Akzentfarben (Grad)


def read_colors():
    cp = configparser.ConfigParser()
    try:
        cp.read(path(), encoding="utf-8")
    except (OSError, configparser.Error):
        pass
    out = {}
    for key, default in COLOR_KEYS.items():
        try:
            v = cp.getint("Look", key, fallback=default)
        except ValueError:
            v = default
        if key == "accentTint":
            v = 0 if v == 0 else 1
        else:
            v = v if 10 <= v <= 100 else 0
        out[key] = v
    return out


def _write_all(design, accent, colors):
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".neu")   # ersetzen statt überschreiben: die Taskleiste bemerkt es sofort
    extra = "".join(f"{k}={colors[k]}\n" for k in COLOR_KEYS if colors.get(k, COLOR_KEYS[k]) != COLOR_KEYS[k])
    tmp.write_text(f"[Look]\ndesign={design}\naccent={accent}\n{extra}", encoding="utf-8")
    tmp.replace(p)


def write(design=None, accent=None):
    # Aurora: Design und Akzent sind fest – geschrieben wird nur, damit alte Werte verschwinden
    design, accent = read()
    _write_all(design, accent, read_colors())
    return design, accent


def write_colors(**values):
    """accentTint (0/1), menuOpacity (0 oder 10–100) setzen; Rest bleibt."""
    colors = read_colors()
    for key, v in values.items():
        if key in COLOR_KEYS:
            colors[key] = int(v)
    _write_all(*read(), colors)
    return read_colors()


def tint_for(accent=None):
    """Tönung der Flächen: Farbton in Grad, "grau" (neutral) oder None (Design unverändert)."""
    if accent is None:
        accent = read()[1]
    if not read_colors()["accentTint"]:
        return None
    if accent == "grau":
        return "grau"
    return TINT_HUES.get(accent)


def tinted(value, tint):
    """Fläche in den Farbton der Akzentfarbe bringen – Sättigung und Helligkeit bleiben."""
    import colorsys
    h = value.lstrip("#")
    if tint is None or len(h) != 6:
        return value
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    _h, l, s = colorsys.rgb_to_hls(r, g, b)
    if tint == "grau":
        r, g, b = colorsys.hls_to_rgb(0, l, 0)
    else:
        r, g, b = colorsys.hls_to_rgb(tint / 360, l, s)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def kde_colorscheme(text, accent_rgb, tint):
    """KDE-Farbschema (Fensterrahmen, KDE-Programme) tönen: Hintergründe in den Farbton der
    Akzentfarbe, Blau (143,179,255 bzw. 79,91,227) durch die Akzentfarbe ersetzen."""
    import re
    blau = {"143,179,255", "79,91,227", "120,155,230"}

    def zeile(m):
        key, r, g, b = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
        trip = f"{r},{g},{b}"
        if trip in blau:
            return f"{key}={accent_rgb}"
        if key.startswith("Background") or key.endswith(("Background", "Blend")) or key == "Color":
            t = tinted("#%02x%02x%02x" % (r, g, b), tint)
            return f"{key}={int(t[1:3], 16)},{int(t[3:5], 16)},{int(t[5:7], 16)}"
        return m.group(0)
    return re.sub(r"^(\w+)=(\d+),(\d+),(\d+)$", zeile, text, flags=re.M)


def write_kde_scheme(src_dir="/usr/share/color-schemes", dst_dir=None):
    """Farbschema für Fensterrahmen und KDE-Programme in Akzentfarbe schreiben; gibt den Namen zurück
    (für plasma-apply-colorscheme). Blau ohne Tönung = mitgeliefertes Schema unverändert."""
    design, accent = read()
    base = "CreativeAurora" if design == "porzellan" else "CreativeGraphit"     # Aurora: seichter Fensterrahmen
    tint = tint_for(accent)
    if accent == "blau" and tint is None:
        return base
    try:
        text = (Path(src_dir) / f"{base}.colors").read_text(encoding="utf-8")
    except OSError:
        return base
    acc = ACCENTS[accent][1 if design == "porzellan" else 0].lstrip("#")
    rgb = f"{int(acc[0:2], 16)},{int(acc[2:4], 16)},{int(acc[4:6], 16)}"
    # eigener Name je Akzent und Tönung: plasma-apply-colorscheme übernimmt nur einen neuen Namen
    name = f"{base}{accent.capitalize()}" + ("" if tint is not None else "Ungetoent")
    text = kde_colorscheme(text, rgb, tint)
    text = text.replace(f"ColorScheme={base}", f"ColorScheme={name}")
    dst = Path(dst_dir) if dst_dir else Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "color-schemes"
    dst.mkdir(parents=True, exist_ok=True)
    (dst / f"{name}.colors").write_text(text, encoding="utf-8")
    return name


def is_light():
    return read()[0] == "porzellan"


def palette(base=None):
    """Farbtabelle für das gewählte Design (Schlüssel wie oben); base: eigene Tabelle eines Programms,
    deren bekannte Schlüssel ersetzt werden."""
    design, accent = read()
    pal = dict(PORZELLAN if design == "porzellan" else GRAPHIT)
    dark_acc, light_acc = ACCENTS[accent]
    pal["accent"] = light_acc if design == "porzellan" else dark_acc
    if accent != "blau":
        pal["accentHover"] = pal["accent"]
    if accent == "grau":
        pal["accentText"] = "#eef1f6"       # auf dunklem Grau helle Schrift
        pal["select"] = "#2a2a2d" if design != "porzellan" else "#e2e2e6"
    tint = tint_for(accent)
    if tint is not None:
        for key in ("ground", "surface", "side", "raised", "track", "line", "view"):
            pal[key] = tinted(pal[key], tint)
    if base is None:
        return pal
    out = dict(base)
    for key in out:
        if key in pal:
            out[key] = pal[key]
    return out


def wallpaper_dir(qml_dir):
    return Path(qml_dir) / "Creative" / ("wallpapers-light" if is_light() else "wallpapers")


# Bewegte Hintergründe: Gibeon OS 5 „Jolly Jupiter“ (tools/jupiter-wallpaper.py) ist Standard,
# „Aurora“ aus Gibeon OS 4 (tools/aurora-wallpaper.py) bleibt wählbar. Früher gewählte Szenen
# („szene:welle“, „szene:erde“ …) zeigen automatisch den Standard.
SCENES = (("jupiter", tr("Jupiter")), ("aurora", tr("Aurora")))
SCENE_PREFIX = "szene:"
DEFAULT_SCENE = "jupiter"


def scene_dir(qml_dir, name):
    """Ordner einer Szene im aktuellen Design – None, wenn es sie nicht gibt."""
    if name not in dict(SCENES):
        return None
    folder = wallpaper_dir(qml_dir) / "szenen" / name
    return folder if (folder / "ebenen.json").exists() else None


def accent_file(folder, name):
    """Datei der Welle in der gewählten Akzentfarbe (z. B. bild-gruen.svg), sonst die blaue."""
    accent = read()[1]
    folder = Path(folder)
    if accent != "blau":
        own = folder / name.replace(".svg", f"-{accent}.svg")
        if own.exists():
            return own
    return folder / name


def accent_scene(data):
    """ebenen.json der Welle auf die Akzentfarbe umstellen: Grund, Lichtbänder, Funkeln."""
    acc = (data.get("accents") or {}).get(read()[1])
    if not acc:
        return data
    data["grund"] = acc.get("grund", "grund.svg")
    data["starColor"] = acc.get("starColor", data.get("starColor"))
    for layer in data.get("layers", []):
        if layer.get("kind") == "waves":
            layer["color"] = acc.get("color", layer.get("color"))
    return data


def default_wallpaper(qml_dir):
    """Standbild des Standards: die Welle in Design und Akzentfarbe."""
    scene = scene_dir(qml_dir, DEFAULT_SCENE)
    if scene is not None:
        return accent_file(scene, "bild.svg")
    folder = wallpaper_dir(qml_dir)
    for name in ("porzellan.svg", "graphit.svg"):
        if (folder / name).exists():
            return folder / name
    return Path(qml_dir) / "Creative" / "wallpapers" / "graphit.svg"


def apply_system():
    """GTK-, KDE- und Terminal-Farben ans Design anpassen (läuft als Benutzer)."""
    tool = shutil.which("creative-look-apply") or "/usr/libexec/creative-look-apply"
    if os.path.exists(tool):
        subprocess.Popen([tool], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


# ---- Fertige Apps mit festen Graphit-Farben ins gewählte Design bringen ------------------------
# Viele Gibeon-Apps schreiben ihre Farben als Graphit-Hexwerte. themed() übersetzt diese Werte
# (in Stylesheets, Paletten, einzelnen Farben) ins helle Design „Porzellan“ und die Akzentfarbe
# ins gewählte Akzent – Programmcode der Apps bleibt dabei unverändert.
_LIGHT = {
    # Flächen
    "#12151b": "#eef0f8", "#101218": "#e4e9f2", "#10131d": "#e4e9f2", "#111827": "#e9eef6",
    "#131722": "#eef1f6", "#141720": "#eef1f6", "#161920": "#f4f6fa", "#161922": "#f4f6fa",
    "#171a22": "#f5f6fb", "#171b22": "#f4f6fa", "#18192a": "#eef1f6", "#1b1f28": "#f4f6fa", "#1c2029": "#ffffff",
    "#1d2230": "#ffffff", "#1e222c": "#f2f5fa", "#202634": "#f4f6fa", "#232836": "#f0f1f9",
    "#252643": "#eef1f6", "#252842": "#eef1f6", "#262b39": "#eef1f6", "#2a3040": "#e3e8f0",
    "#2a303d": "#e0e3f0", "#2a3144": "#e3e8f0", "#2c3242": "#e3e8f0", "#293246": "#e3e8f0",
    "#30384a": "#d9dfe9", "#30384f": "#d9dfe9", "#343b4d": "#d2d9e5", "#343c53": "#d2d9e5",
    "#3a4252": "#d6d9ec", "#3a4460": "#c6cfde", "#3b455e": "#c6cfde", "#404774": "#c6cfde",
    "#475576": "#b9c3d6", "#4d5568": "#b5bfd0", "#5a6171": "#8a93a8",
    # Auswahl
    "#2f4675": "#dbe6fb", "#2c3650": "#e3ebfb", "#33405e": "#d3defa", "#243451": "#dbe6fb",
    "#293855": "#dbe6fb", "#2a3a5c": "#e2e4fb",
    # Schrift
    "#dce6ff": "#1b1f3a", "#eaf0ff": "#1b1f3a", "#b8c3de": "#3a4660", "#b9c9ff": "#2f4b8f",
    "#9aa6c4": "#5d6884", "#9aa6c2": "#5d6884", "#aab4cb": "#5d6884", "#8993a6": "#5d6884",
    "#8590a6": "#5d6884", "#6f7a92": "#8a93a8",
    # Signalfarben (auf hellem Grund dunkler)
    "#6fdcc0": "#1f9e7f", "#ffb07a": "#d9773a", "#f2d58a": "#a8800f", "#d7a8ff": "#8a3fc9",
    "#ff8a8e": "#d23c45", "#5a4a22": "#f6e7bd", "#5c2a30": "#fbe0e2", "#174249": "#d6efe9",
}
_FLAECHEN = tuple(list(_LIGHT)[:list(_LIGHT).index("#2f4675")])   # Graphit-Flächen (bis „Auswahl“)
_ACCENTS = ("#8fb3ff", "#9cbcff", "#84a9f7", "#68a0ff")
_ACCENT_HOVER = ("#a3c1ff", "#a6c3ff")
_HEX = None


def _table():
    design, accent = read()
    table = dict(_LIGHT) if design == "porzellan" else {}
    pal = palette()
    if design == "porzellan" or accent != "blau":
        for h in _ACCENTS:
            table[h] = pal["accent"]
        for h in _ACCENT_HOVER:
            table[h] = pal["accentHover"]
    tint = tint_for(accent)
    if tint is not None:            # Flächen im Farbton der Akzentfarbe
        for h in _FLAECHEN:
            table[h] = tinted(table.get(h, h), tint)
    return table, design == "porzellan"


def themed(value):
    """Graphit-Farben in einem Text (Stylesheet, HTML, einzelne Farbe) ins gewählte Design übersetzen."""
    global _HEX
    if not isinstance(value, str) or "#" not in value and "rgba(" not in value:
        return value
    table, light = _table()
    if not table:
        return value
    import re
    if _HEX is None:
        _HEX = re.compile(r"#[0-9a-fA-F]{6}\b")
    out = _HEX.sub(lambda m: table.get(m.group(0).lower(), m.group(0)), value)
    if light:
        out = re.sub(r"rgba\(\s*255\s*,\s*255\s*,\s*255\s*,", "rgba(27,31,58,", out)

        # Gedämpfte Schrift (Graphit-Textfarbe #dce6ff mit Deckkraft) wäre auf hellem Grund fast
        # unsichtbar – dunkle Schrift, etwas kräftiger, damit Überschriften wie „WAS MÖCHTEST DU?“
        # gut lesbar bleiben. Akzent mit Deckkraft (#8fb3ff) wird zum Aurora-Indigo.
        def schrift(m):
            a = float(m.group(1))
            return f"rgba(27,31,58,{a + (1 - a) * 0.5:.2f})"
        out = re.sub(r"rgba\(\s*220\s*,\s*230\s*,\s*255\s*,\s*([0-9.]+)\s*\)", schrift, out)
        out = re.sub(r"rgba\(\s*143\s*,\s*179\s*,\s*255\s*,", "rgba(79,91,227,", out)
    if read()[1] == "grau":
        # Knöpfe in Akzentfarbe: auf dunklem Grau helle statt dunkle Schrift
        acc = palette()["accent"].lower()

        def fix(m):
            block = m.group(0)
            if re.search(r"background(?:-color)?\s*:\s*" + acc, block, re.I):
                block = re.sub(r"(?<![-\w])color\s*:\s*#(?:000000|12151b|000205)", "color:#eef1f6", block, flags=re.I)
            return block
        out = re.sub(r"\{[^{}]*\}", fix, out)
    return out


# Scrollbalken wie im Startmenü: schmal, rund, ohne Pfeile; beim Drüberfahren in Akzentfarbe
# (in Graphit-Farben geschrieben – themed() macht daraus die Aurora-Farben)
SCROLLBAR = """
QScrollBar:vertical { background:transparent; width:10px; margin:2px 2px 2px 0; border:none; }
QScrollBar:horizontal { background:transparent; height:10px; margin:0 2px 2px 2px; border:none; }
QScrollBar::handle:vertical { background:rgba(255,255,255,0.28); border-radius:3px; min-height:36px; margin:0 2px; }
QScrollBar::handle:horizontal { background:rgba(255,255,255,0.28); border-radius:3px; min-width:36px; margin:2px 0; }
QScrollBar::handle:hover, QScrollBar::handle:pressed { background:#8fb3ff; }
QScrollBar::add-line, QScrollBar::sub-line { width:0; height:0; border:none; background:transparent; }
QScrollBar::add-page, QScrollBar::sub-page { background:transparent; }
"""


def install():
    """In einer Qt-Widgets-App aufrufen (nach dem Import von PySide6): alle Stylesheets laufen dann
    durch themed(). Für Farben im Programmcode: QColor(themed("#12151b"))."""
    try:
        from PySide6.QtWidgets import QApplication, QWidget
    except ImportError:
        return
    if getattr(QWidget, "_creative_themed", False):
        return
    widget_set = QWidget.setStyleSheet
    app_set = QApplication.setStyleSheet

    def set_widget(self, css):
        # Fenster ohne eigene Scrollbalken-Regeln bekommen den schmalen Gibeon-Scrollbalken
        if css and self.isWindow() and "QScrollBar" not in css:
            css = css + SCROLLBAR
        widget_set(self, themed(css))

    def set_app(self, css):
        if "QScrollBar" not in (css or ""):
            css = (css or "") + SCROLLBAR
        app_set(self, themed(css))

    QWidget.setStyleSheet = set_widget
    QApplication.setStyleSheet = set_app
    QWidget._creative_themed = True


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["kde-farbschema"]:      # für creative-look-apply: Namen des Schemas ausgeben
        print(write_kde_scheme())
