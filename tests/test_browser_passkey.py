"""Gibeon Browser: Passkey-Anfragen hängen nicht mehr (preload-passkey.js).

Electron hat kein Auswahlfenster für Passkeys – die Seite wartete sonst endlos (z. B. die
PSN-Anmeldung von PS5 Remote). Der Preload meldet „kein Passkey auf dem Gerät“ und fragt bei
einer Anfrage: mit Passwort weiter (Seite bekommt sofort NotAllowedError) oder Sicherheitsschlüssel."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRELOAD = ROOT / "webbrowser" / "app" / "preload-passkey.js"


class Passkey(unittest.TestCase):
    def test_eingebunden(self):
        main = (ROOT / "webbrowser" / "app" / "main.js").read_text(encoding="utf-8")
        self.assertIn("preload-passkey.js", main)
        self.assertIn("ipcMain.handle('passkey-frage'", main)
        self.assertIn("T('Mit Passwort anmelden')", main)

    def test_ablauf(self):
        if not shutil.which("node"):
            self.skipTest("node fehlt")
        with tempfile.TemporaryDirectory() as d:
            e = Path(d) / "node_modules" / "electron"
            e.mkdir(parents=True)
            (e / "index.js").write_text(
                "module.exports = { contextBridge: { executeInMainWorld: ({ func, args }) => { global.__run = () => func(...args); } },\n"
                "  ipcRenderer: { invoke: async (ch, art, host) => { global.__gefragt = [ch, art, host]; return global.__antwort; } } };\n")
            r = subprocess.run(["node", str(ROOT / "tests" / "data" / "passkey-probe.js"), str(PRELOAD)],
                               capture_output=True, text=True, timeout=30,
                               env=dict(os.environ, NODE_PATH=str(Path(d) / "node_modules")))
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertFalse(out["plattform"])               # kein „Passkey vom Gerät“
        self.assertFalse(out["conditional"])             # kein stilles Ausfüllen
        self.assertEqual(out["cond"], "NotAllowedError")
        self.assertEqual(out["pw"], "NotAllowedError")   # „Mit Passwort“: sofort abgebrochen statt endlos laden
        self.assertEqual(out["key"], "cred")             # Sicherheitsschlüssel: echte Anfrage läuft
        self.assertEqual(out["pwd"], "cred")             # Passwort-Anmeldedaten unberührt
        self.assertEqual(out["gefragt"], ["passkey-frage", "anmelden", "my.account.sony.com"])
        self.assertEqual(out["echte"], 2)


if __name__ == "__main__":
    unittest.main()
