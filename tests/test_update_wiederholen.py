"""creative-update: Server-Aussetzer bei GitHub (503 & Co.) – neu ansetzen statt gleich abbrechen."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKRIPT = ROOT / "image" / "update" / "creative-update"


def lauf(fehler_bis, meldung):
    """Nachgebautes rpm-ostree: die ersten fehler_bis Aufrufe scheitern mit meldung."""
    tmp = Path(tempfile.mkdtemp())
    b = tmp / "bin"
    b.mkdir()
    (b / "id").write_text("#!/bin/sh\necho 0\n")
    (b / "rpm-ostree").write_text(f"""#!/bin/sh
n=$(cat {tmp}/n 2>/dev/null || echo 0); n=$((n + 1)); echo $n > {tmp}/n
if [ "$n" -le {fehler_bis} ]; then echo "error: {meldung}"; exit 1; fi
echo "Staging deployment...done"
""")
    for f in b.iterdir():
        f.chmod(0o755)
    env = dict(os.environ, PATH=f"{b}:{os.environ['PATH']}", CREATIVE_WACH="1",
               CREATIVE_UPDATE_RUN=str(tmp / "run"), CREATIVE_UPDATE_PAUSE="0")
    r = subprocess.run(["bash", str(SKRIPT)], env=env, capture_output=True, text=True, timeout=60)
    return r.returncode, int((tmp / "n").read_text()), r.stdout + r.stderr


class WiederholenTest(unittest.TestCase):
    def test_503_einmal(self):
        rc, aufrufe, out = lauf(1, "Importing: fetching blob: received unexpected HTTP status: 503 Service Unavailable")
        self.assertEqual(rc, 0, out)
        self.assertEqual(aufrufe, 2)
        self.assertIn("neuer Versuch 1 von 3", out)

    def test_hoechstens_dreimal(self):
        rc, aufrufe, out = lauf(9, "received unexpected HTTP status: 502 Bad Gateway")
        self.assertNotEqual(rc, 0)
        self.assertEqual(aufrufe, 4)          # erster Versuch + drei neue

    def test_echter_fehler_kein_neuer_versuch(self):
        rc, aufrufe, out = lauf(9, "No space left on device")
        self.assertNotEqual(rc, 0)
        self.assertEqual(aufrufe, 1)


if __name__ == "__main__":
    unittest.main()
