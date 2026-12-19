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
                         "aktiv": {"DE": 640, "AT": 70, "CH": 52, "US": 21}},
        }
    except Exception as exc:  # noqa: BLE001
        print("Widget-Vorschau: Beispielzahlen nicht gesetzt:", exc)
