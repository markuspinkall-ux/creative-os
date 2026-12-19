# Gibeon OS Server

Schlankes Server-System auf Basis von Fedora bootc – gedacht für ältere Rechner wie einen
Mac mini (2014), die im Heimnetz Webseiten, Skripte und Datenbanken bereitstellen.

- **Kein Desktop.** Am Bildschirm startet nur das **Gibeon Server Center** im Vollbild
  (cage + Firefox im Kiosk-Modus). Im Heimnetz ist es unter `http://gibeon-server.local:8770` erreichbar.
- **Schreibgeschützt** wie Gibeon OS: Updates kommen als Ganzes, ein missglücktes Update
  lässt sich im Bootmenü auf den vorherigen Stand zurückdrehen.
- **Läuft durch:** Bereitschaft und Ruhezustand sind gesperrt (Targets maskiert, logind und
  `sleep.conf` abgeschaltet), Standby-Taste und Untätigkeit werden ignoriert.
- **Updates automatisch:** `rpm-ostreed-automatic` lädt täglich im Hintergrund; liegt ein Update
  bereit, startet `gibeon-update-neustart.timer` den Server um 4:30 Uhr neu (im Server Center
  abschaltbar). Von Hand: System › Updates. `bootc-fetch-apply-updates` ist maskiert, damit nichts
  ungefragt neu startet.
- **Anwendungen** aus dem Shop (Klassik Neo Forum) holt das Server Center von GitHub, legt eine
  PHP-Webseite mit eigener Datenbank an und richtet sie ohne Browser-Installer ein (`center/gibeon_center/anwendungen/`).
- **Erweiterungen** aus dem Shop (PHP, Node.js, Go, Rust, Java, PostgreSQL, Valkey, Composer)
  legt `rpm-ostree install --apply-live` dazu – sofort nutzbar und bei Updates dabei.

## Server Center

| Bereich | Was es kann |
|---|---|
| Übersicht | Prozessor, Arbeitsspeicher, Speicherplatz, Laufzeit, Dienste, Webseiten, Skripte |
| Shop | Programmiersprachen, Datenbanken und Dienste installieren und entfernen; Anwendungen (Klassik Neo Forum) als fertige Webseite einrichten |
| Webseiten | Statisch, PHP, Python, Node.js oder Weiterleitung; HTTPS automatisch über Caddy; Dateien bearbeiten und hochladen |
| Skripte | Bash, Python, Node.js, PHP; von Hand oder zeitgesteuert (systemd-Timer); Protokoll |
| Datenbanken | MariaDB: Datenbanken, Tabellen, Struktur, SQL-Editor, Benutzer und Rechte, Import/Export |
| System | Updates (Testkanal/Stabil), Gerät und Netzwerk, Firewall, SSH, Ports, Befehle, Systemprotokoll, Neustart |

Technik: Python-Standardbibliothek (plus `python3-PyMySQL`), läuft als `gibeon-center.service`
(root). Oberfläche ohne Fremdbibliotheken in `center/web/`. Zustand liegt in `/var/lib/gibeon-server/`,
Webseiten unter `/var/srv/sites/<name>`, Caddy-Einstellungen in `/etc/caddy/Caddyfile.d/`.

**Anmeldung:** Beim ersten Aufruf legt man ein Passwort fest. Am Bildschirm des Servers geht das
direkt; aus dem Heimnetz braucht man zusätzlich den Einrichtungscode, der an der Textkonsole
(Strg+Alt+F2) und im Journal steht. Das Server Center ist nur aus privaten Netzen erreichbar
(Firewall), Webseiten auf 80/443 von überall.

## Bauen und veröffentlichen

- Workflow **„Gibeon OS Server bauen“** (`.github/workflows/server-os.yml`): bei Änderungen unter
  `server-os/` auf `main` → `ghcr.io/markuspinkall-ux/gibeon-server:testing`.
  `[freigeben]` in der Commit-Nachricht oder „Freigeben“ beim manuellen Start → zusätzlich `:stable`.
- Workflow **„Gibeon OS Server – Installations-ISO“**: erzeugt eine Offline-ISO aus `:stable`
  (oder `:testing`) und legt sie als `gibeon-os-server.iso` in das Release `server-installer`.
- Das Paket `gibeon-server` in der GitHub-Registry muss **öffentlich** sein, damit installierte
  Server Updates laden können (Paket-Einstellungen → Sichtbarkeit).

Lokal testen (ohne Systemänderungen):

```sh
python3 -m unittest tests/test_gibeon_server.py
GIBEON_DRY=1 GIBEON_STATE=/tmp/gs GIBEON_SITES=/tmp/gs/sites GIBEON_ETC=/tmp/gs/etc \
GIBEON_SHARE=server-os/center PYTHONPATH=server-os/center python3 -m gibeon_center
```

## Installation auf dem Mac mini (2014)

1. ISO mit Fedora Media Writer oder balenaEtcher auf einen USB-Stick schreiben.
2. Mac mini mit gedrückter **Alt-Taste** einschalten und „EFI Boot“ wählen.
3. Im Installer die Festplatte wählen und einen Benutzer anlegen (für SSH).
4. Nach dem Neustart erscheint das Server Center – Passwort festlegen, fertig.

Hinweise: Das WLAN-Modul (Broadcom) braucht einen proprietären Treiber und ist nicht dabei –
bitte per **Ethernet** anschließen. Der Arbeitsspeicher ist fest verlötet; mit 4 GB reicht es
für einfache Seiten, ab 8 GB ist es angenehm.

## Webseiten von außen erreichbar machen

Im Router die Ports 80 und 443 auf die (feste) Adresse des Servers weiterleiten – steht ein
zweiter Router dazwischen (z. B. ein Mesh-System), dort ebenfalls. Seiten, die auf einem anderen
Rechner im Heimnetz laufen, legt man im Server Center als **Weiterleitung** an; so bleibt der
Server der einzige Eingang, und die Seiten sind auch erreichbar, wenn der andere Rechner aus ist
(die Weiterleitung selbst natürlich nur, solange er läuft).
