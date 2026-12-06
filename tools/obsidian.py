#!/usr/bin/env python3
"""Design „Obsidian“ (schwarz) aus Graphit erzeugen: KDE-Farbschema, Terminal und GTK.

  python3 tools/obsidian.py

Dunkle Graphit-Flächen werden fast schwarz (wie look.darken()), Schrift- und Signalfarben bleiben.
"""
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("look", ROOT / "shell/creative_shell/look.py")
look = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(look)


def rgb_line(m):
    r, g, b = (int(x) for x in m.group(1, 2, 3))
    h = look.darken(f"#{r:02x}{g:02x}{b:02x}")
    return f"{int(h[1:3], 16)},{int(h[3:5], 16)},{int(h[5:7], 16)}"


def convert(text):
    text = re.sub(r"(?<![\d,])(\d{1,3}),(\d{1,3}),(\d{1,3})(?![\d,])", rgb_line, text)
    return re.sub(r"#[0-9a-fA-F]{6}\b", lambda m: look.darken(m.group(0).lower()), text)


def main():
    t = ROOT / "theme"
    colors = convert((t / "CreativeGraphit.colors").read_text())
    colors = re.sub(r"(?m)^Name=.*$", "Name=Gibeon Obsidian", colors).replace("ColorScheme=CreativeGraphit", "ColorScheme=CreativeObsidian")
    (t / "CreativeObsidian.colors").write_text(colors)
    kon = convert((t / "konsole/CreativeGraphit.colorscheme").read_text())
    kon = re.sub(r"(?m)^Description=.*$", "Description=Gibeon Obsidian", kon)
    (t / "konsole/CreativeObsidian.colorscheme").write_text(kon)
    prof = (t / "konsole/CreativeGraphit.profile").read_text().replace("CreativeGraphit", "CreativeObsidian")
    prof = re.sub(r"(?m)^Name=.*$", "Name=CreativeObsidian", prof)
    (t / "konsole/CreativeObsidian.profile").write_text(prof)
    css = convert((t / "gtk/gtk.css").read_text())
    (t / "gtk/gtk-obsidian.css").write_text(css)
    print("geschrieben: CreativeObsidian.colors, konsole/CreativeObsidian.*, gtk/gtk-obsidian.css")


if __name__ == "__main__":
    main()
