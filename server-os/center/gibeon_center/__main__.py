import sys


def main():
    if "--selftest" in sys.argv:
        # Prüft im fertigen Abbild, dass alle Teile laden und die Oberfläche vorhanden ist.
        import os

        from . import db, files, freigaben, scripts, server, shop, sites, system, webseite  # noqa: F401
        from .util import SHARE
        for datei in ("web/index.html", "web/app.js", "web/style.css", "neuerungen.json"):
            pfad = os.path.join(SHARE, datei)
            if not os.path.isfile(pfad):
                print(f"FEHLT: {pfad}")
                sys.exit(1)
        import shutil
        for programm in ("smbpasswd", "smbd"):           # Freigaben
            if not shutil.which(programm) and not os.path.exists(f"/usr/sbin/{programm}"):
                print(f"FEHLT: {programm}")
                sys.exit(1)
        import pymysql  # noqa: F401
        print("Gibeon Server Center: Selbsttest bestanden")
        return
    if "--webseite-aktualisieren" in sys.argv:
        # gibeon-webseite-aktualisieren.timer: neue Fassung der Gibeon-OS-Webseite von GitHub holen
        from . import webseite
        try:
            webseite.aktualisiere_jetzt(lambda t: print(t, end=""))
        except Exception as fehler:  # noqa: BLE001 – Timer läuft beim nächsten Mal wieder
            print(f"Gibeon-OS-Webseite: {fehler}")
        return
    if "--code" in sys.argv:
        from . import auth
        print("" if auth.eingerichtet() else auth.einrichtungscode())
        return
    from .server import starte
    starte()


main()
