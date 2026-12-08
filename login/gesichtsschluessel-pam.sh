#!/bin/sh
# Gesichtsschlüssel in PAM eintragen (beim Bau des Abbilds):
#   Anmeldebildschirm (sddm) und Sperrbildschirm (kde).
# Leeres Passwortfeld + Enter → Kamera; getipptes Passwort → normaler Weg.
# Erkennung fehlgeschlagen → „ignore“, das Passwort wird ganz normal geprüft.
set -eu
ZEILE='auth       [success=done ignore=ignore default=ignore] pam_exec.so quiet expose_authtok /usr/libexec/gibeon-gesichtsschluessel pam'
for dienst in sddm kde; do
    for f in /etc/pam.d/$dienst /usr/lib/pam.d/$dienst; do
        [ -f "$f" ] || continue
        grep -q gibeon-gesichtsschluessel "$f" && continue
        # vor die erste auth-Zeile setzen
        awk -v z="$ZEILE" '!done && /^[[:space:]]*-?auth[[:space:]]/ { print z; done=1 } { print }' "$f" > "$f.neu"
        cat "$f.neu" > "$f" && rm -f "$f.neu"
        echo "Gesichtsschlüssel: $f"
    done
done
