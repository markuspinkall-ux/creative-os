# Gibeon TV (früher Orbit TV)

Fire-TV-App (Android TV) im Gibeon-OS-Look (Graphit/Porzellan).

- **Sender:** Das Erste, ZDF, die Dritten und weitere öffentlich-rechtliche Programme direkt.
  Die Stream-Adressen werden beim Start aus der freien Zapp-Schnittstelle (MediathekView) aktualisiert.
- **Eigene Sender:** ☰ → „Neuer Sender …“ oder Kachel „＋ Sender hinzufügen“: Name und Adresse
  (M3U, M3U8 oder direkter Stream) eintragen. Wird auf dem Gerät gespeichert.
- **Ordnen:** ☰ auf einer Kachel → Favorit, Gruppe zuordnen (auch neue Gruppen), Verschieben, Ausblenden;
  eigene Sender zusätzlich Bearbeiten und Löschen.
- **Bedienung:** OK ansehen · im Bild ▲▼ umschalten · OK oder Zurück → Übersicht · 0–9 Senderplatz.

Installation: App „Downloader“ auf dem Fire TV, Adresse
`https://github.com/markuspinkall-ux/creative-os/releases/download/gibeon-tv/GibeonTV.apk`.
Geht auf Fire-TV-Geräten mit Fire OS; die neuesten Sticks mit Vega OS können keine APKs installieren.

**Mit der Senderliste vom PC:** Im Player von Gibeon OS (IPTV › „Gibeon TV erstellen“) entsteht
`GibeonTV.apk` im persönlichen Ordner – dieselbe App, aber mit der gemeinsamen Senderliste des Players
(Reihenfolge, gelöschte Sender, Gruppen) als `assets/playlist.m3u` – und nur diese Sender: die eingebaute
ARD/ZDF-Liste und auf dem Gerät angelegte eigene Sender sind in dieser Fassung ausgeblendet (bleiben aber gespeichert). Signiert mit demselben Schlüssel,
lässt sich also über Gibeon TV bzw. das alte Orbit TV installieren. „Jetzt läuft“ gibt es auch dort für
ARD, ZDF und die Dritten.

Hinweis: Paketname (`de.orbitos.tv`), Signierschlüssel und gespeicherte Einstellungen bleiben aus der
Orbit-TV-Zeit, damit sich vorhandene Installationen samt eigener Sender aktualisieren lassen.
