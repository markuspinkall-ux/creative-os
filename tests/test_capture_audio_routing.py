import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'media' / 'creative_media'))
import audio_routing as routing

class AudioRoutingTests(unittest.TestCase):
    def select(self, sources, candidates, target='/usb/capture'):
        with patch.object(routing, 'video_usb', return_value=target), \
             patch.object(routing, 'source_usb', side_effect=lambda p: p.get('physical', '')), \
             patch.object(routing.subprocess, 'run', return_value=SimpleNamespace(returncode=0, stdout=json.dumps(sources))):
            return routing.matching_audio('/dev/video2', [{'id': c} for c in candidates])

    def test_usb_interfaces_share_the_same_physical_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            usb = Path(tmp) / '1-2'
            video = usb / '1-2:1.0' / 'video4linux' / 'video2'
            audio = usb / '1-2:1.2' / 'sound' / 'card3'
            video.mkdir(parents=True)
            audio.mkdir(parents=True)
            (usb / 'idVendor').write_text('1234')
            (usb / 'idProduct').write_text('5678')
            self.assertEqual(routing.usb_parent(video), str(usb))
            self.assertEqual(routing.usb_parent(audio), str(usb))

    def test_pcie_card_video_and_audio_on_same_slot(self):
        with tempfile.TemporaryDirectory() as tmp:
            slot = Path(tmp) / 'pci0000:00' / '0000:00:1c.0'
            video = slot / '0000:03:00.0' / 'video4linux' / 'video0'
            audio = slot / '0000:03:00.1' / 'sound' / 'card2'
            gpu_audio = Path(tmp) / 'pci0000:00' / '0000:01:00.1' / 'sound' / 'card1'
            for d in (video, audio, gpu_audio):
                d.mkdir(parents=True)
            for d in (slot / '0000:03:00.0', slot / '0000:03:00.1', Path(tmp) / 'pci0000:00' / '0000:01:00.1', slot):
                (d / 'vendor').write_text('0x1cd7')
            self.assertEqual(routing.device_key(video), 'pci:0000:03:00')
            self.assertEqual(routing.device_key(audio), routing.device_key(video))
            self.assertNotEqual(routing.device_key(gpu_audio), routing.device_key(video))

    def test_usb_wins_over_pci_controller(self):
        with tempfile.TemporaryDirectory() as tmp:
            ctrl = Path(tmp) / '0000:00:14.0'
            usb = ctrl / 'usb1' / '1-2'
            video = usb / '1-2:1.0' / 'video4linux' / 'video2'
            video.mkdir(parents=True)
            (ctrl / 'vendor').write_text('0x8086')
            (usb / 'idVendor').write_text('07ca')
            (usb / 'idProduct').write_text('0337')
            self.assertEqual(routing.device_key(video), str(usb))

    def test_selects_same_usb_device_instead_of_camera(self):
        sources = [{'name': 'camera', 'properties': {'physical': '/usb/camera'}},
                   {'name': 'capture', 'properties': {'physical': '/usb/capture'}}]
        self.assertEqual(self.select(sources, ['camera', 'capture']), 'capture')

    def test_no_matching_source_does_not_fall_back_to_camera(self):
        self.assertEqual(self.select([{'name': 'camera', 'properties': {'physical': '/usb/camera'}}], ['camera']), '')

    def test_ambiguous_profiles_require_manual_choice(self):
        sources = [{'name': n, 'properties': {'physical': '/usb/capture'}} for n in ['analog', 'digital']]
        self.assertEqual(self.select(sources, ['analog', 'digital']), '')

    def test_monitor_is_never_selected(self):
        self.assertEqual(self.select([{'name': 'capture.monitor', 'properties': {'physical': '/usb/capture'}}], ['capture.monitor']), '')

    def test_source_must_be_available_in_qt(self):
        self.assertEqual(self.select([{'name': 'capture', 'properties': {'physical': '/usb/capture'}}], ['camera']), '')

    def test_unknown_video_device_does_not_guess(self):
        self.assertEqual(self.select([], ['camera'], target=''), '')

    def test_unavailable_pactl_does_not_crash(self):
        with patch.object(routing, 'video_usb', return_value='/usb/capture'), \
             patch.object(routing.subprocess, 'run', side_effect=FileNotFoundError):
            self.assertEqual(routing.matching_audio('/dev/video2', []), '')

if __name__ == '__main__':
    unittest.main()


class CaptureCardTests(unittest.TestCase):
    """Capture listet nur Capture-Karten – Webcams und virtuelle Kameras nicht."""

    def _fake(self, root, n, label, vendor=None):
        import os
        dev = root / "usb1" / f"1-{n}"
        (dev / "1.0").mkdir(parents=True)
        if vendor:
            (dev / "idVendor").write_text(vendor + "\n")
        node = root / "v4l" / f"video{n}"
        node.mkdir(parents=True)
        (node / "name").write_text(label + "\n")
        os.symlink(dev / "1.0", node / "device")

    def test_nur_capture_karten(self):
        import tempfile
        from pathlib import Path
        capture_card = routing.capture_card
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            self._fake(root, 0, "Elgato HD60 X", "0fd9")
            self._fake(root, 1, "Live Gamer MINI: Live Gamer MINI", "07ca")
            self._fake(root, 2, "HD Pro Webcam C920", "046d")
            self._fake(root, 3, "Integrated Camera", "04f2")
            self._fake(root, 4, "USB Video: USB Video", "534d")
            self._fake(root, 5, "Gibeon Kamera")
            v = root / "v4l"
            self.assertEqual(capture_card("/dev/video0", v), "Elgato")
            self.assertEqual(capture_card("/dev/video1", v), "AVerMedia")
            self.assertEqual(capture_card("/dev/video2", v), "")
            self.assertEqual(capture_card("/dev/video3", v), "")
            self.assertEqual(capture_card("/dev/video4", v), "MacroSilicon")
            self.assertEqual(capture_card("/dev/video5", v), "")


class EchoTests(unittest.TestCase):
    def test_alte_wiedergabe_erkennen(self):
        stale_monitors = routing.stale_monitors
        ps = ("  101 /usr/bin/python3 -m creative_capture\n"
              "  202 ffmpeg -nostdin -f pulse -name gibeon-capture-mithoeren -i alsa_input.x -f pulse Capture\n"
              "  303 ffmpeg -i film.mp4 out.mkv\n")
        self.assertEqual(stale_monitors(ps), [202])
        self.assertEqual(stale_monitors(ps, own_pid=202), [])

    def test_studio_spielt_schon(self):
        other_players = routing.other_players
        inputs = [{"properties": {"application.name": "Studio (Mithören)", "media.name": "Studio (Mithören)"}},
                  {"properties": {"application.name": "Firefox", "media.name": "YouTube"}},
                  {"properties": {"application.name": "gibeon-capture-mithoeren"}}]
        self.assertEqual(other_players(inputs, "alsa_input.usb-Elgato"), ["Studio (Mithören)"])
        self.assertEqual(other_players([{"properties": {"application.name": "Firefox"}}], "x"), [])


class NurCaptureTonTests(unittest.TestCase):
    def test_webcam_mikrofon_nie(self):
        with patch.object(routing, 'source_usb', return_value='/usb/anker'), \
             patch.object(routing, '_usb_label', return_value='anker powerconf c200'), \
             patch.object(routing, '_usb_vendor', return_value='291a'):
            self.assertFalse(routing.capture_audio_source({"device.description": "PowerConf C200 Analog Stereo"}))

    def test_elgato_ja(self):
        with patch.object(routing, 'source_usb', return_value='/usb/elgato'), \
             patch.object(routing, '_usb_label', return_value='elgato game capture hd60 s+'), \
             patch.object(routing, '_usb_vendor', return_value='0fd9'):
            self.assertTrue(routing.capture_audio_source({"device.description": "Game Capture HD60 S+"}))

    def test_avermedia_ueber_gleiches_geraet(self):
        with patch.object(routing, 'source_usb', return_value='/usb/x'), \
             patch.object(routing, '_usb_label', return_value=''), \
             patch.object(routing, '_usb_vendor', return_value='1234'):
            self.assertTrue(routing.capture_audio_source({}, video_target='/usb/x'))
            self.assertFalse(routing.capture_audio_source({"device.description": "HyperX QuadCast S"}, video_target='/usb/y'))


class NurKonsolenTonTests(unittest.TestCase):
    def test_nur_ton_der_gewaehlten_konsole(self):
        quellen = [{"name": "ps5"}, {"name": "switch"}, {"name": "webcam"}, {"name": "ps5.monitor"}]
        keys = {"ps5": "/usb/a", "switch": "/usb/b", "webcam": "/usb/c", "ps5.monitor": "/usb/a"}
        with patch.object(routing, 'source_usb', side_effect=lambda p: keys[p["n"]]), \
             patch.object(routing, 'capture_audio_source', side_effect=lambda p, t: p["n"] != "webcam"):
            for q in quellen:
                q["properties"] = {"n": q["name"]}
            self.assertEqual(routing.pick_console_audio(quellen, "/usb/a"), ["ps5"])
            self.assertEqual(routing.pick_console_audio(quellen, "/usb/z"), ["ps5", "switch"])


class AufnahmeTonTests(unittest.TestCase):
    def test_ton_endet_mit_dem_bild(self):
        self.assertAlmostEqual(routing.end_aligned_offset(10.0, 10.4), 0.4)
        self.assertEqual(routing.end_aligned_offset(10.0, 9.0), 0.0)
        self.assertEqual(routing.end_aligned_offset(0, 9.0), 0.0)
        self.assertEqual(routing.end_aligned_offset(10.0, 60.0), 5.0)


class EchtePCQuellenTests(unittest.TestCase):
    """Quellen wie auf Markus' PC (pactl list sources, 23.11.2026)."""
    def _pick(self, target):
        src = [("live", {"device.description": "Live Gamer MINI", "alsa.card_name": "Live Gamer MINI", "alsa.card": "4"}, "/u/3-3.1", "07ca", "avermedia live gamer mini"),
               ("hyperx", {"device.description": "HyperX DuoCast", "alsa.card_name": "HyperX DuoCast", "alsa.card": "5"}, "/u/1-4.4", "03f0", "hp, inc hyperx duocast"),
               ("anker", {"device.description": "Anker PowerConf C200", "alsa.card": "3"}, "/u/3-1.4", "291a", "anker powerconf c200"),
               ("intern", {"device.description": "Internes Audio", "alsa.card": "1", "device.vendor.id": "0x8086"}, "pci:0000:00:1f", "", "")]
        keys = {p["alsa.card"]: k for _, p, k, _, _ in src}
        ven = {k: v for _, _, k, v, _ in src}
        lab = {k: l for _, _, k, _, l in src}
        with patch.object(routing, 'source_usb', lambda p: keys[p["alsa.card"]]), \
             patch.object(routing, '_usb_vendor', lambda k: ven.get(k, "")), \
             patch.object(routing, '_usb_label', lambda k: lab.get(k, "")):
            return routing.pick_console_audio([{"name": n, "properties": p} for n, p, *_ in src], target)

    def test_nur_live_gamer(self):
        self.assertEqual(self._pick("/u/3-3.1"), ["live"])
        self.assertEqual(self._pick(""), ["live"])
