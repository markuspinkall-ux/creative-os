"""Mini-Player: Links und Kanalnamen werden richtig erkannt und eingebettet."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shell"))
from creative_shell import miniplayer as m  # noqa: E402


def test_youtube():
    for link in ("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10", "youtu.be/dQw4w9WgXcQ",
                 "https://www.youtube.com/live/dQw4w9WgXcQ?si=abc", "https://m.youtube.com/shorts/dQw4w9WgXcQ",
                 "dQw4w9WgXcQ"):
        q = m.quelle(link)
        assert q == {"art": "youtube", "video": "dQw4w9WgXcQ"}, link
        assert m.einbettung(q).startswith("https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?")
    assert m.quelle("https://www.youtube.com/playlist?list=PL123") == {"art": "youtube", "liste": "PL123"}


def test_twitch():
    for link in ("https://www.twitch.tv/Gronkh", "twitch.tv/gronkh", "gronkh", "twitch:gronkh"):
        q = m.quelle(link)
        assert q == {"art": "twitch", "kanal": "gronkh"}, link
        url = m.einbettung(q)
        assert "channel=gronkh" in url and "parent=markuspinkall-ux.github.io" in url
    assert m.quelle("https://www.twitch.tv/videos/123456") == {"art": "twitch", "vod": "123456"}


def test_unbekannt_und_sicher():
    for link in ("", "https://example.com/watch?v=dQw4w9WgXcQ", "javascript:alert(1)", "<script>", "a b c"):
        assert m.quelle(link) is None, link
    html = m.seite(m.quelle("https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PL1'><b"))
    assert "<b" not in html.split("<iframe", 1)[1].split(">", 1)[0]


def test_laeuft_mit_electron():
    """Mini-Player startet mit der Electron-Laufzeit des Browsers (H.264 für Twitch), feste Größe."""
    root = Path(__file__).resolve().parents[1]
    start = (root / "shell/bin/creative-miniplayer").read_text(encoding="utf-8")
    assert "--miniplayer" in start and "electron" in start
    main = (root / "webbrowser/app/miniplayer/main.js").read_text(encoding="utf-8")
    assert "resizable: false" in main and "baseURLForDataURL: HERKUNFT" in main and "miniPlayerReady" in main
    # Karte in der Shell (Ziehen auf andere Monitore wie alle Widgets), KWin legt das Video darüber
    wall = (root / "shell/creative_shell/qml/surfaces/Wallpaper.qml").read_text(encoding="utf-8")
    assert 'key: "miniplayer"' in wall and "widgetExtras.placeMiniPlayer" in wall
    import importlib
    we = importlib.import_module("creative_shell.widget_extras") if _pyside() else None
    if we:
        js = we.kwin_miniplayer_js(10, 20, 498, 280, True)
        assert "w.keepBelow = true" in js and "width: 498" in js and "w.skipTaskbar = true" in js
        assert "w.opacity = 0" in we.kwin_miniplayer_js(0, 0, 1, 1, False)


def _pyside():
    try:
        import PySide6  # noqa: F401
        return True
    except ImportError:
        return False
    assert "require('./miniplayer/main.js')" in (root / "webbrowser/app/main.js").read_text(encoding="utf-8")


def test_startet_erst_auf_play():
    """Ein eingefügtes Video oder ein Stream läuft nicht von selbst los."""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "miniplayer_np", Path(__file__).resolve().parents[1] / "shell/creative_shell/miniplayer.py")
    mp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mp)
    for text in ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "https://www.youtube.com/playlist?list=PL0123456789",
                 "https://www.twitch.tv/kanalname"):
        url = mp.einbettung(mp.quelle(text))
        assert "autoplay=1" not in url and "autoplay=true" not in url, url


def test_chat_unter_dem_video():
    from creative_shell import miniplayer as m
    assert m.chat_adresse(m.quelle("twitch.tv/papaplatte")) == "https://www.twitch.tv/popout/papaplatte/chat?popout="
    assert m.chat_adresse(m.quelle("https://www.youtube.com/watch?v=dQw4w9WgXcQ")) == \
        "https://www.youtube.com/live_chat?is_popout=1&v=dQw4w9WgXcQ"
    assert m.chat_adresse(m.quelle("https://www.twitch.tv/videos/123456")) == ""            # Twitch-Video: kein Live-Chat
    assert m.chat_adresse(m.quelle("https://www.youtube.com/playlist?list=PL1234567890")) == ""
    assert m.chat_adresse(None) == ""
    assert "Chrome/" in m.BROWSER_KENNUNG                                                     # Anmeldeseiten akzeptieren den Browser
    qml = (Path(__file__).resolve().parents[1] / "shell" / "creative_shell" / "qml" / "MiniPlayer.qml").read_text(encoding="utf-8")
    assert 'storageName: "gibeon-miniplayer-chat"' in qml and "ForcePersistentCookies" in qml   # Anmeldung bleibt
    assert "onNewWindowRequested: (req) => { chatWeb.url = req.requestedUrl }" in qml
    assert "player.chatUmschalten()" in qml and 'I18n.tr("Zurück zum Chat")' in qml


def test_chat_in_der_widget_karte(tmp_path, monkeypatch):
    """Die Widget-Karte (Electron-Player) zeigt den Chat – nicht nur das alte Qt-Fenster."""
    root = Path(__file__).resolve().parents[1]
    js = (root / "webbrowser" / "app" / "miniplayer" / "main.js").read_text(encoding="utf-8")
    assert "new WebContentsView(" in js and "persist:miniplayer-chat" in js
    assert "setWindowOpenHandler" in js and "browserKennung" in js
    quelle = (root / "webbrowser" / "app" / "miniplayer" / "quelle.js").read_text(encoding="utf-8")
    assert "twitch.tv/popout/${q.kanal}/chat?popout=" in quelle
    wall = (root / "shell" / "creative_shell" / "qml" / "surfaces" / "Wallpaper.qml").read_text(encoding="utf-8")
    assert "miniPlayerLink.chatUmschalten()" in wall and 'icon: "chat"' in wall
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    import importlib
    from creative_shell import miniplayer as m
    importlib.reload(m)
    from creative_shell import widget_extras as we
    m.speichere_einstellungen({"zuletzt": "twitch.tv/papaplatte"})
    link = we.MiniPlayerLink()
    assert link.chatMoeglich and link.chatAn and link.hoehe == we.MINI_H + we.CHAT_GAP + we.CHAT_H
    link.chatUmschalten()
    assert not link.chatAn and link.hoehe == we.MINI_H
    assert m.lade_einstellungen()["chat"] is False
    assert "w.caption" in we.kwin_miniplayer_js(0, 0, 1, 1, True)     # Anmeldefenster nicht festnageln


def test_chat_zustimmung_gross_oeffnen():
    """Cookie-/Werbe-Abfrage passt nicht in die Chat-Karte: Chat öffnet sich dann einmal groß in derselben
    Sitzung (man wählt selbst, nichts wird automatisch angeklickt) und lädt danach neu."""
    js = (Path(__file__).resolve().parents[1] / "webbrowser/app/miniplayer/main.js").read_text(encoding="utf-8")
    assert "zustimmungPruefen(wc, 0)" in js
    assert "partition: CHAT_SITZUNG" in js[js.index("function zustimmungFenster"):]
    assert "zustimmungGefragt.add(chatLink)" in js
    teil = js[js.index("const ZUSTIMMUNG_JS"):js.index("let zustimmungOffen")]
    assert ".click()" not in teil
