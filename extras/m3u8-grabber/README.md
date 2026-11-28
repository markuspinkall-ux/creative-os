# M3U8 Grabber (persönliche App, nicht Teil von Gibeon OS)

Findet TV-Streams und ordnet sie nach Sprache: Sendername, Sprache, Quelle, Link mit „Link kopieren“,
„M3U herunterladen“ (aktuelle Auswahl als .m3u) und „Erreichbarkeit prüfen“.

**Quellen** (Knopf „Quellen …“, frei erweiterbar):
- M3U-Senderlisten – voreingestellt iptv-org (nach Sprache) und Free-TV (nach Land).
- Webseiten – jede andere Adresse wird samt Unterseiten (gleiche Domain, bis 80 Seiten), eingebetteter
  Player (iframes) und Skripte nach `.m3u8`-Adressen und verlinkten M3U-Listen durchsucht. Name aus dem
  Seitentitel, Sprache aus der `lang`-Angabe der Seite.

Grenzen: Streams, die eine Seite erst beim Abspielen per Skript mit Schlüssel erzeugt, findet ein
Durchsuchen der Seiten nicht. Ob ein Stream genutzt werden darf, entscheidet der jeweilige Anbieter.

Installation (nur für den eigenen Benutzer):

    curl -fsSL https://raw.githubusercontent.com/markuspinkall-ux/creative-os/main/extras/m3u8-grabber/install.sh | sh
