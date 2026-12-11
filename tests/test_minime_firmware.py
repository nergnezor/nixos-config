import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

source = Path(__file__).resolve().parents[1] / "uxstream/noctalia-plugins/minime-firmware/update.py"
spec = importlib.util.spec_from_file_location("minime_firmware", source)
fw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fw)


class FirmwareTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for bank, address in enumerate((0x08020000, 0x08210000)):
            body = struct.pack("<II", 0x20000000, address + 1025)
            header = struct.pack("<7I", 1, 2, 3, 568 << 16 | 1210, sum(body), len(body), bank + 1)
            (self.root / f"bank{bank}.bin").write_bytes(header.ljust(1024, b"\0") + body)

    def test_requires_matching_versions_and_valid_checksum(self):
        self.assertEqual(fw.firmware_version(self.root), "1.2.3")
        bank = self.root / "bank1.bin"
        data = bytearray(bank.read_bytes())
        data[8] = 4
        bank.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "olika versioner"):
            fw.firmware_version(self.root)
        data[-1] ^= 1
        bank.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "giltig MiniMe-bank"):
            fw.firmware_version(self.root)

    def test_build_choices_skip_invalid_sets_and_duplicates(self):
        missing = self.root / "missing"
        builds = fw.build_choices([(missing, "broken"), (self.root, "er/canary"), (self.root, "er/canary")])
        self.assertEqual(builds, [{"version": "1.2.3", "branch": "er/canary", "path": str(self.root.resolve())}])

    def run_flasher(self, output):
        tool = self.root / "flasher"
        tool.write_text("#!/bin/sh\ncat <<'END'\n" + output + "\nEND\n")
        tool.chmod(0o700)
        with patch.object(fw.shutil, "which", return_value=str(tool)), patch.object(fw, "paired_peer", return_value=None):
            fw.flash("40", self.root, self.root, "1.2.3")

    def status(self):
        return json.loads((self.root / "job.json").read_text())

    def test_publishes_intermediate_progress_for_both_flasher_formats(self):
        samples = []
        save = fw.save

        def capture(state, job):
            samples.append(job["progress"])
            save(state, job)

        with patch.object(fw, "save", side_effect=capture):
            self.run_flasher("Writing 800000 bytes to bank 0\n200000 bytes confirmed\n400000/800000\n"
                             "Firmware sent. Waiting for reboot\n"
                             "Companion 40 restarted on bank 0. Firmware checksum verified.")
        self.assertIn(0.25, samples)
        self.assertIn(0.5, samples)

    def test_reports_verified_reboot(self):
        self.run_flasher("Writing 8 bytes to bank 0\n8 bytes confirmed\nFirmware sent. Waiting for reboot\n"
                         "Companion 40 restarted on bank 0. Firmware checksum verified.")
        job = self.status()
        self.assertFalse(job["active"])
        self.assertFalse(job["error"])
        self.assertEqual(job["progress"], 1)
        self.assertIn("bank 0 verifierad", job["message"])

    def test_sent_without_reboot_is_an_error(self):
        with self.assertRaisesRegex(RuntimeError, "verifiera"):
            self.run_flasher("Firmware sent. Waiting for reboot")
        self.assertTrue(self.status()["error"])
        self.assertFalse(self.status()["active"])
