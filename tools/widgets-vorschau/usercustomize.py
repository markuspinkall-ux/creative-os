"""Nur für die Widget-Vorschau im Build: das Entwickler-Widget mit Beispielzahlen zeigen
(ohne GitHub-Zugang). Wird über PYTHONPATH geladen, die Shell selbst bleibt unverändert."""
import os

if os.environ.get("GIBEON_WIDGET_DEMO"):
    try:
        from creative_shell import entwickler

        entwickler.load_conf = lambda: {"x": 0.0, "y": 0.0, "regionen_url": "demo", "token": "demo", "login": "demo"}
        entwickler.owner_of = lambda repo: "demo"        # Konto „demo“ gilt als Besitzer
        entwickler.fetch = lambda *a, **k: {
            "views": 1284, "uniques": 391, "image": 5120, "iso": 214, "apps": {"Studio": 88, "3D Studio": 41},
            "reports": [
                {"number": 412, "title": "WLAN-Symbol bleibt nach dem Aufwachen grau", "quelle": "App", "url": "https://github.com"},
                {"number": 409, "title": "Startmenü: Suche findet Flatpak-Apps doppelt", "quelle": "Forum", "url": "https://github.com"},
                {"number": 405, "title": "Drucker wird erst nach Neustart erkannt", "quelle": "App", "url": "https://github.com"},
            ],
            "regionen": {"monat": "2026-12", "installationen": {"DE": 812, "AT": 96, "CH": 71, "US": 40},
                         "aktiv": {"DE": 640, "AT": 70, "CH": 52, "US": 21},
                         # jetzt online + 24 Stunden Verlauf (abends mehr, nachts wenige)
                         "online": {"jetzt": {"DE": 37, "AT": 5, "CH": 3, "US": 1},
                                    "verlauf": [[0, int(6 + 40 * max(0, __import__("math").sin((i - 28) / 96 * 6.283)) ** 1.5
                                                        + (i * 7) % 5)] for i in range(96)]}},
        }
    except Exception as exc:  # noqa: BLE001
        print("Widget-Vorschau: Beispielzahlen nicht gesetzt:", exc)


# Kino-Widget: Beispielfilme statt TMDB (immer, die Vorschau hat keinen Schlüssel)
try:
    from creative_shell import desktopwidgets as _dw

    _dw.kino = lambda key: ({"kino": [
        {"titel": "Die Rückkehr der Polarlichter", "jahr": "2026", "original": "Return of the Aurora", "wertung": 8.1, "stimmen": 412, "bild": "", "link": ""},
        {"titel": "Hafenlichter", "jahr": "2026", "original": "", "wertung": 6.7, "stimmen": 88, "bild": "", "link": ""},
        {"titel": "Der letzte Zug nach Würzburg", "jahr": "2026", "original": "", "wertung": 5.4, "stimmen": 31, "bild": "", "link": ""},
        {"titel": "Neu im Kino", "jahr": "2026", "original": "", "wertung": 0, "stimmen": 0, "bild": "", "link": ""},
    ]}, [], "")
except Exception as exc:  # noqa: BLE001
    print("Widget-Vorschau: Beispielfilme nicht gesetzt:", exc)


# Twitch-Favoriten: feste Beispiel-Zustände (einer live, mitten in der Liste)
try:
    from creative_shell import widget_extras as _we

    _live = {"arnidegger"}
    _we.twitch_status = lambda name: {"name": name, "status": "live" if name in _live else "offline"}
except Exception as exc:  # noqa: BLE001
    print("Widget-Vorschau: Twitch-Beispiel nicht gesetzt:", exc)
