"""„Jetzt neu starten“ ohne echtes Update: Startparameter nur einmal vormerken, Test-Kanal behalten,
gleiche Version mit anderen Startparametern gilt nicht als Update."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class QuietBootTest(unittest.TestCase):
    def run_script(self, cmdline, staged="False"):
        """creative-quiet-boot mit nachgebautem /proc/cmdline und rpm-ostree – gibt die rpm-ostree-Aufrufe zurück."""
        tmp = Path(self.tmp)
        script = (ROOT / "image/quiet-boot/creative-quiet-boot").read_text(encoding="utf-8")
        script = script.replace("/proc/cmdline", str(tmp / "cmdline")).replace("/var/lib/creative-os", str(tmp / "var"))
        # nur der Startparameter-Teil (GRUB-Teil braucht /boot)
        script = script.split("# Gerätename")[0]
        (tmp / "cmdline").write_text(cmdline)
        (tmp / "qb").write_text(script)
        bin_ = tmp / "bin"
        bin_.mkdir(exist_ok=True)
        (bin_ / "rpm-ostree").write_text(
            "#!/bin/sh\nif [ \"$1\" = status ]; then echo '{\"deployments\": [{\"staged\": %s}]}'; else echo \"$@\" >> %s/aufrufe; fi\n"
            % ("true" if staged == "True" else "false", tmp))
        (bin_ / "rpm-ostree").chmod(0o755)
        env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}")
        subprocess.run(["sh", str(tmp / "qb")], env=env, check=True, capture_output=True)
        f = tmp / "aufrufe"
        return f.read_text().splitlines() if f.exists() else []

    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def test_nur_einmal_vormerken(self):
        alt = "root=x rhgb quiet"
        erster = self.run_script(alt)
        self.assertEqual(len(erster), 1, erster)
        self.assertIn("kargs", erster[0])
        # nach dem Neustart ist der Parameter immer noch nicht da → kein zweites Mal
        zweiter = self.run_script(alt)
        self.assertEqual(zweiter, erster, "Startparameter bei jedem Start neu vorgemerkt")

    def test_alles_da_nichts_vormerken(self):
        voll = ("rhgb quiet splash plymouth.use-simpledrm loglevel=3 rd.udev.log_level=3 "
                "rd.systemd.show_status=false systemd.show_status=false "
                "intel_iommu=on iommu.passthrough=0 sysctl.kernel.kexec_load_disabled=1")
        self.assertEqual(self.run_script(voll), [])


class QuelleTest(unittest.TestCase):
    def test_testkanal_bleibt(self):
        s = (ROOT / "image/update/creative-fix-origin").read_text(encoding="utf-8")
        self.assertNotIn("nvidia-testing*) variant=nvidia", s)
        self.assertNotIn("amd-testing*) variant=amd", s)


class UpdateSeiteTest(unittest.TestCase):
    def test_gleiche_version_kein_update(self):
        s = (ROOT / "settings/creative_settings/system.py").read_text(encoding="utf-8")
        self.assertIn('staged.get("checksum") == booted.get("checksum")', s)


if __name__ == "__main__":
    unittest.main()
