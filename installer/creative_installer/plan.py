"""Gibeon-Installation: reine Logik ohne Oberfläche (testbar ohne Qt und ohne root).

- Festplatten aus ``lsblk --json`` aufbereiten (welche dürfen gewählt werden?)
- Benutzername aus dem vollen Namen vorschlagen
- Eingaben prüfen
- Kickstart-Datei für Anaconda erzeugen (ganze Platte, Btrfs, Gibeon OS aus dem
  Abbild auf dem USB-Stick, danach Updates aus der GitHub-Registry)
"""
try:
    from gibeon_i18n import tr
except ImportError:  # außerhalb von Gibeon OS
    def tr(text, **values):
        return text.format(**values) if values else text

import json
import re
import unicodedata

MIN_BYTES = 40 * 1000 ** 3          # unter 40 GB passt Gibeon OS nicht sinnvoll drauf
IMAGE_REPO = "ghcr.io/markuspinkall-ux/creative-os"
USERNAME_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
HOSTNAME_RE = re.compile(r"^[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?$")
DISK_RE = re.compile(r"^/dev/(sd[a-z]+|nvme\d+n\d+|vd[a-z]+|mmcblk\d+|xvd[a-z]+)$")
RESERVED_USERS = {"root", "bin", "daemon", "adm", "lp", "sync", "shutdown", "halt", "mail",
                  "operator", "games", "ftp", "nobody", "liveuser", "sddm", "wheel"}

def N_(text):
    """Markiert Texte für die Übersetzung (tools/i18n.py); übersetzt wird bei der Anzeige."""
    return text


KEYBOARDS = {  # Anzeige → (vconsole, X11-Layout)
    "Deutsch": ("de-nodeadkeys", "de(nodeadkeys)"),
    "Deutsch (Schweiz)": ("ch-de_nodeadkeys", "ch(de_nodeadkeys)"),
    "Österreich": ("de-nodeadkeys", "at(nodeadkeys)"),
    "Englisch (USA)": ("us", "us"),
    "Englisch (UK)": ("gb", "gb"),
    "Französisch": ("fr-latin9", "fr(latin9)"),
    "Spanisch": ("es", "es"),
    "Italienisch": ("it", "it"),
}
# Sprache des neuen Systems (Installer-Auswahl) → Gebietsschema
LOCALES = {"de": "de_DE.UTF-8", "en": "en_GB.UTF-8"}
TIMEZONE_RE = re.compile(r"^[A-Za-z]+(/[A-Za-z_+-]+){0,2}$")

FS_NAMES = {"ntfs": "Windows", "BitLocker": "Windows (BitLocker)", "vfat": "FAT", "exfat": "exFAT",
            "ext4": "Linux", "btrfs": "Linux", "xfs": "Linux", "crypto_LUKS": tr("verschlüsselt"),
            "swap": "Linux", "LVM2_member": "Linux", "apfs": "macOS", "hfsplus": "macOS"}


def human_size(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB", "MB") or n >= 100 else f"{n:.1f} {unit}".replace(".", ",")
        n /= 1000
    return f"{n:.0f} TB"


def _previous(dev):
    """Was liegt bisher auf der Platte? (für den Hinweis „bisher: Windows“)"""
    found, labels = [], []
    for part in dev.get("children") or []:
        fs = part.get("fstype") or ""
        name = FS_NAMES.get(fs)
        if name and name not in found and fs not in ("vfat", "swap"):
            found.append(name)
        label = (part.get("label") or "").strip()
        if label and label not in labels and label.upper() not in ("EFI", "SYSTEM", "BOOT", "RECOVERY", "WINRE_DRV"):
            labels.append(label)
    if not dev.get("children"):
        fs = dev.get("fstype") or ""
        if FS_NAMES.get(fs):
            found.append(FS_NAMES[fs])
    if not found and not labels:
        return N_("leer")
    text = " + ".join(found) if found else N_("Daten")
    if labels:
        text += " (" + ", ".join(labels[:2]) + ")"
    return text


def parse_disks(lsblk_json, live_disks=()):
    """Liste der Festplatten für die Auswahl.

    ``live_disks``: Geräte, von denen gerade gestartet wurde (der USB-Stick) – nie wählbar.
    """
    data = json.loads(lsblk_json) if isinstance(lsblk_json, str) else lsblk_json
    disks = []
    for dev in data.get("blockdevices", []):
        if dev.get("type") != "disk":
            continue
        name = (dev.get("name") or "").removeprefix("/dev/")
        path = dev.get("path") or "/dev/" + name
        if name.startswith(("loop", "zram", "sr", "ram")):
            continue
        size = int(dev.get("size") or 0)
        model = " ".join((dev.get("model") or "").split()) or "Festplatte"
        tran = (dev.get("tran") or "").lower()
        removable = bool(dev.get("rm")) or tran == "usb"
        kind = {"nvme": "NVMe-SSD", "sata": "SATA", "usb": "USB", "virtio": N_("virtuell")}.get(tran, tran.upper() or N_("Festplatte"))
        if name.startswith("nvme"):
            kind = "NVMe-SSD"
        elif name.startswith("vd"):
            kind = N_("virtuell")
        reason, reason_arg = "", ""
        if path in live_disks:
            reason = N_("Von diesem Stick läuft gerade die Installation")
        elif size < MIN_BYTES:
            reason, reason_arg = N_("Zu klein (mindestens %1)"), human_size(MIN_BYTES)
        elif dev.get("ro"):
            reason = N_("Schreibgeschützt")
        disks.append({
            "path": path,
            "name": name,
            "model": model,
            "size": size,
            "sizeText": human_size(size),
            "kind": kind,
            "removable": removable,
            "previous": _previous(dev),
            "eligible": not reason,
            "reason": reason,
            "reasonArg": reason_arg,
        })
    disks.sort(key=lambda d: (not d["eligible"], d["removable"], d["name"]))
    return disks


def suggest_username(full_name):
    first = (full_name or "").strip().split(" ")[0] if (full_name or "").strip() else ""
    text = first.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(a, b)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9_-]", "", text)
    if text and not re.match(r"[a-z_]", text[0]):
        text = "u" + text
    text = text[:32]
    if text in RESERVED_USERS:
        text += "1"
    return text


def password_strength(pw):
    """0 = leer, 1 = schwach, 2 = mittel, 3 = gut"""
    if not pw:
        return 0
    score = 0
    score += len(pw) >= 8
    score += len(pw) >= 12
    score += bool(re.search(r"[A-Z]", pw) and re.search(r"[a-z]", pw))
    score += bool(re.search(r"[0-9]", pw))
    score += bool(re.search(r"[^A-Za-z0-9]", pw))
    return 1 if score <= 2 else (2 if score <= 3 else 3)


def validate(cfg, disks=None):
    """Gibt eine verständliche Fehlermeldung zurück oder "" wenn alles passt."""
    disk = cfg.get("disk", "")
    if not DISK_RE.match(disk or ""):
        return N_("Bitte eine Festplatte auswählen.")
    if disks is not None:
        match = next((d for d in disks if d["path"] == disk), None)
        if match is None:
            return N_("Die gewählte Festplatte ist nicht mehr vorhanden.")
        if not match["eligible"]:
            return match["reason"]
    if not (cfg.get("fullName") or "").strip():
        return N_("Bitte deinen Namen eintragen.")
    if any(c in cfg["fullName"] for c in ':\n"\\'):
        return N_("Der Name darf keine Doppelpunkte, Anführungszeichen oder Zeilenumbrüche enthalten.")
    user = cfg.get("userName", "")
    if not USERNAME_RE.match(user or ""):
        return N_("Der Benutzername darf nur Kleinbuchstaben, Ziffern, - und _ enthalten und muss mit einem Buchstaben beginnen.")
    if user in RESERVED_USERS:
        return tr("Der Benutzername „{user}“ ist reserviert.", user=user)
    pw = cfg.get("password", "")
    if len(pw) < 6:
        return N_("Das Passwort muss mindestens 6 Zeichen haben.")
    if pw != cfg.get("password2", pw):
        return N_("Die Passwörter stimmen nicht überein.")
    host = cfg.get("hostName", "creative-os")
    if not HOSTNAME_RE.match(host or ""):
        return N_("Der Computername darf nur Buchstaben, Ziffern und - enthalten.")
    if cfg.get("keyboard", "Deutsch") not in KEYBOARDS:
        return N_("Unbekannte Tastaturbelegung.")
    if cfg.get("lang", "de") not in LOCALES:
        return N_("Unbekannte Sprache.")
    if not TIMEZONE_RE.match(cfg.get("timezone", "Europe/Berlin") or ""):
        return N_("Unbekannte Zeitzone.")
    if cfg.get("variant", "amd") not in ("amd", "nvidia"):
        return N_("Unbekannte Variante.")
    return ""


def kickstart(cfg, password_hash, source_ref=None):
    """Kickstart für Anaconda. ``password_hash``: SHA-512-crypt (vom Helfer mit openssl erzeugt)."""
    variant = cfg.get("variant", "amd")
    target = f"{IMAGE_REPO}:{variant}"
    source = source_ref or target
    disk = cfg["disk"].removeprefix("/dev/")
    vc, xl = KEYBOARDS[cfg.get("keyboard", "Deutsch")]
    gecos = cfg["fullName"].strip()
    # „KI gleich mit einrichten“: Nach dem ersten Start lädt gibeon-ki-erststart.service Qwen 4,
    # die Spracherkennung und die Frauenstimme im Hintergrund.
    ki_marke = ("# KI nach dem ersten Start im Hintergrund laden (Installer: „KI gleich mit einrichten“)\n"
                "mkdir -p /var/lib/creative-ki && touch /var/lib/creative-ki/beim-start-laden\n") if cfg.get("kiMitladen") else ""
    return f"""# Gibeon OS – automatisch erzeugt von der Gibeon-Installation
lang {LOCALES[cfg.get("lang", "de")]}
keyboard --vckeymap={vc} --xlayouts='{xl}'
timezone {cfg.get("timezone", "Europe/Berlin")} --utc
network --bootproto=dhcp --activate --hostname={cfg.get("hostName", "creative-os")}
ignoredisk --only-use={disk}
zerombr
clearpart --all --initlabel --drives={disk}
autopart --type=btrfs --noswap
bootloader --boot-drive={disk}
rootpw --lock
# Grafische Anmeldung nach dem Start (sonst setzt die Kommandozeilen-Installation multi-user)
xconfig --startxonboot
user --name={cfg["userName"]} --gecos="{gecos}" --groups=wheel --iscrypted --password={password_hash}
# Gibeon OS kommt vom Stick (ohne Internet) …
ostreecontainer --url={source} --transport=containers-storage --no-signature-verification

%pre-install --log=/tmp/creative-pre-install.log
# Beim Entpacken braucht ostree viel Platz in /var/tmp – im Live-System ist das nur RAM.
# Darum für die Dauer der Installation einen Ordner auf der Zielplatte nehmen.
mkdir -p /mnt/sysimage/.creative-tmp
mount --bind /mnt/sysimage/.creative-tmp /var/tmp
%end

%post --erroronfail --log=/root/creative-install-post.log
# … und holt sich Updates danach direkt aus der GitHub-Registry
bootc switch --mutate-in-place --transport registry {target} || rpm-ostree rebase --experimental ostree-unverified-registry:{target} || true
{ki_marke}%end

%post --nochroot --log=/mnt/sysroot/root/creative-install-efi.log
# Platz für die Installation wieder freigeben (siehe %pre-install)
umount /var/tmp 2>/dev/null || true
rm -rf /mnt/sysroot/.creative-tmp /mnt/sysimage/.creative-tmp 2>/dev/null || true
# Secure Boot: Schlüssel der Gibeon-OS-Treiber zur Freischaltung vormerken (Passwort: creative)
if [ -d /sys/firmware/efi ] && mokutil --sb-state 2>/dev/null | grep -qi enabled; then
    key=/usr/share/creative-os/secureboot/creative-os-mok.der   # die Live-Umgebung ist Gibeon OS selbst
    [ -f "$key" ] && printf 'creative\\ncreative\\n' | mokutil --import "$key" || true
fi
# Eintrag im Startmenü des PCs: „Gibeon OS“ statt „Fedora“
if [ -d /sys/firmware/efi ] && command -v efibootmgr >/dev/null 2>&1; then
    num=$(efibootmgr 2>/dev/null | grep -E '^Boot[0-9A-F]{{4}}\\*? +Fedora' | head -1 | sed -E 's/^Boot([0-9A-F]{{4}}).*/\\1/')
    part=$(lsblk -lnpo NAME,PARTTYPE /dev/{disk} | awk 'tolower($2)=="c12a7328-f81f-11d2-ba4b-00a0c93ec93b"{{print $1; exit}}')
    pnum=$(cat "/sys/class/block/$(basename "$part")/partition" 2>/dev/null)
    if [ -n "$num" ] && [ -n "$pnum" ] && efibootmgr -q -c -d /dev/{disk} -p "$pnum" -L "Gibeon OS" -l '\\EFI\\fedora\\shimx64.efi'; then
        efibootmgr -q -b "$num" -B || true
    fi
fi
%end
"""


# Fortschritt aus den Zeilen von „anaconda --cmdline“ ablesen: (Schlüsselwort, Prozent, Text)
STAGES = [
    ("Starting installer", 2, N_("Installation wird vorbereitet")),
    ("Checking storage", 4, N_("Festplatte wird geprüft")),
    ("Configuring storage", 6, N_("Festplatte wird eingerichtet")),
    ("Creating disklabel", 7, N_("Festplatte wird eingerichtet")),
    ("Creating btrfs", 9, N_("Dateisystem wird angelegt")),
    ("Creating efi", 9, N_("Startpartition wird angelegt")),
    ("Running pre-installation", 11, N_("Installation wird vorbereitet")),
    ("Starting package installation", 12, N_("Gibeon OS wird kopiert")),
    ("Deployment starting", 14, N_("Gibeon OS wird kopiert")),
    ("Pulling", 20, N_("Gibeon OS wird kopiert")),
    ("Importing", 40, N_("Gibeon OS wird kopiert")),
    ("Writing objects", 60, N_("Gibeon OS wird kopiert")),
    ("Deployment complete", 75, N_("Gibeon OS ist kopiert")),
    ("Configuring installed system", 78, N_("System wird eingerichtet")),
    ("Creating users", 82, N_("Dein Benutzerkonto wird angelegt")),
    ("Installing boot loader", 86, N_("Startmenü wird eingerichtet")),
    ("Performing post-installation", 90, N_("Letzte Schritte")),
    ("Running post-installation", 92, N_("Letzte Schritte")),
    ("Storing configuration", 96, N_("Einstellungen werden gespeichert")),
    ("Installation complete", 100, N_("Fertig")),
    # Anaconda spricht Deutsch, sobald der Kickstart „lang de_DE“ setzt
    ("Speicher konfigurieren", 6, N_("Festplatte wird eingerichtet")),
    ("Vor-Installations-Aufgaben", 11, N_("Installation wird vorbereitet")),
    ("Installieren der Software", 12, N_("Gibeon OS wird kopiert")),
    ("Deployment startet", 14, N_("Gibeon OS wird kopiert")),
    ("Deployment abgeschlossen", 75, N_("Gibeon OS ist kopiert")),
    ("Bootloader installieren", 78, N_("Startmenü wird eingerichtet")),
    ("Post-Installationsaufgaben", 80, N_("System wird eingerichtet")),
    ("Installiertes System konfigurieren", 82, N_("System wird eingerichtet")),
    ("Erstelle Benutzer", 84, N_("Dein Benutzerkonto wird angelegt")),
    ("erzeuge initramfs", 88, N_("Startdateien werden erzeugt")),
    ("Speichere Kickstart", 92, N_("Einstellungen werden gespeichert")),
    ("Post-Installationsskripte", 94, N_("Letzte Schritte")),
    ("Fertig!", 100, N_("Fertig")),
]


def stage_for(line, current=0):
    """Neuer (Prozent, Text) für eine Ausgabezeile – oder None. Geht nie rückwärts."""
    for key, pct, text in STAGES:
        if key.lower() in line.lower() and pct >= current:
            return pct, text
    return None
