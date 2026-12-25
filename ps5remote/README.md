# PS5 Remote

PS5 Remote ist der Gibeon-OS-Fork von [chiaki-ng](https://github.com/streetpea/chiaki-ng)
(selbst ein Fork von [Chiaki](https://git.sr.ht/~thestr4ng3r/chiaki)): PlayStation 4/5 Remote Play
über das Netzwerk.

- `UPSTREAM` – gepinnte chiaki-ng-Version (Tag und Commit)
- `patches/` – unsere Änderungen (Name, helles Gibeon-Design, Übersetzungen laden, Info-Dialog)
- `assets/` – Symbol und Schriftzug
- `translations/` – deutsche Oberfläche (Qt-Linguist)
- `build.sh` – baut alles in einem Fedora-Container nach `/usr/lib/ps5-remote`

Lizenz: GNU Affero General Public License v3 wie chiaki-ng (siehe `COPYING` im Quelltext,
installiert unter `/usr/lib/ps5-remote/share/licenses/ps5-remote`). Der vollständige Quelltext ist
chiaki-ng in der Version aus `UPSTREAM` plus die Patches in diesem Ordner.

Einrichten: in PS5 Remote mit dem PSN-Konto anmelden, auf der PS5 *Einstellungen → System →
Remote Play → Gerät verknüpfen* öffnen und die angezeigte PIN eingeben.
