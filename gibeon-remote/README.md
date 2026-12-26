# Gibeon Remote

Android-App im Gibeon-Glas-Design: den PC mit dem Handy einschalten (Wake-on-LAN), ausschalten,
neu starten, schlafen legen, sperren und die Lautstärke ändern.

- **Koppeln:** Am PC Systemsteuerung › Gibeon Remote › „Handy koppeln“, QR-Code mit der App scannen.
- **Unterwegs:** Im Server Center (Gibeon OS Server) unter „Gibeon Remote“ den QR-Code zeigen und in der
  App unter „Mehr › Server für unterwegs koppeln“ scannen. Der Server weckt den PC dann im Heimnetz.
- **Sicherheit:** Jede Anfrage ist mit einem Schlüssel nur für dieses Handy signiert (HMAC-SHA256);
  der Schlüssel selbst geht nie übers Netz.

Download: `https://github.com/markuspinkall-ux/creative-os/releases/download/gibeon-remote/GibeonRemote.apk`
