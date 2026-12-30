"""Exercise the installer with fake hardware and a private copy of /boot."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from firmware.installer import update


class FirmwareTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        root = Path(work.name)
        self.image = root / "firmware.img"
        self.manifest = root / "firmware.json"
        self.manifest.write_text(json.dumps({
            "wired": {"aliases": ["pci:v00008086*"], "firmware": []},
            "wifi": {"aliases": ["usb:v1111*"], "firmware": ["chip/*.bin", "board.fw"]},
        }))
        self.sysfs = root / "sys"
        pci = self.sysfs / "bus/pci/devices/0000:00:03.0/modalias"
        pci.parent.mkdir(parents=True)
        pci.write_text("pci:v00008086d0000100E")
        self.usb = self.sysfs / "bus/usb/devices/1-1:1.0/modalias"
        self.usb.parent.mkdir(parents=True)
        self.firmware = root / "firmware"
        chip = self.firmware / "chip"
        chip.mkdir(parents=True)
        (chip / "test.bin.zst").write_bytes(b"test")
        (chip / "escape.bin").symlink_to(self.manifest)
        (self.firmware / "other.xz").write_bytes(b"board")
        (self.firmware / "board.fw.xz").symlink_to("other.xz")

    def refresh(self):
        update(self.manifest, self.sysfs, self.firmware, self.image)

    def test_hotplug(self):
        self.refresh()
        self.assertFalse(self.image.exists())
        self.usb.write_text("usb:v1111p0000")
        self.refresh()
        with self.image.open("rb") as archive:
            subprocess.run(["cpio", "-id", "--quiet"], stdin=archive,
                           cwd=self.image.parent, check=True)
        folder = self.image.parent / "usr/lib/firmware"
        self.assertEqual((folder / "board.fw.xz").read_bytes(), b"board")
        self.assertEqual((folder / "chip/test.bin.zst").read_bytes(), b"test")
        self.assertFalse((folder / "chip/escape.bin").exists())
        self.assertFalse((folder / "other.xz").exists())
        self.usb.unlink()
        self.refresh()
        self.assertFalse(self.image.exists())

    def test_packing_failure_keeps_previous_image(self):
        self.usb.write_text("usb:v1111p0000")
        self.image.write_bytes(b"previous")
        with patch("subprocess.run", side_effect=OSError("cpio failed")):
            with self.assertRaises(OSError):
                self.refresh()
        self.assertEqual(self.image.read_bytes(), b"previous")


if __name__ == "__main__":
    unittest.main()
