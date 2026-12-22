"""Tests for classification by file content and by archive contents."""

import shutil
import tempfile
import unittest
import uuid
import zipfile
from pathlib import Path
from unittest import mock

from knulli_webdrop.classify import Classifier
from knulli_webdrop.systems import load_system_table

FIXTURE = Path(__file__).parent / "fixtures" / "es_systems.cfg"
ROMS = Path("/userdata/roms")

CUE = b'FILE "Game.bin" BINARY\n'


def pvd(system_id, padding=b"\0"):
    """Start of a Primary Volume Descriptor: type, CD001, version, unused byte, id."""
    return b"\x01CD001\x01\x00" + system_id.ljust(32, padding)


PLAYSTATION_ISO = b"\0" * 0x8000 + pvd(b"PLAYSTATION")


class ClassifyFileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.classifier = Classifier(load_system_table([FIXTURE], ROMS))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def make(self, name, data):
        path = self.dir / name
        path.write_bytes(data)
        return path

    def make_zip(self, name, entries):
        path = self.dir / name
        with zipfile.ZipFile(path, "w") as archive:
            for inner_name, data in entries:
                archive.writestr(inner_name, data)
        return path

    def assert_decision(self, path, system, confidence):
        decision = self.classifier.classify_file(path)
        self.assertEqual((decision.system, decision.confidence), (system, confidence), path.name)
        return decision

    def test_megadrive_header_in_bin(self):
        path = self.make("Game.bin", b"\0" * 0x100 + b"SEGA MEGA DRIVE " + b"\0" * 64)
        self.assert_decision(path, "megadrive", "certain")

    def test_sega32x_header_in_bin(self):
        path = self.make("Game.bin", b"\0" * 0x100 + b"SEGA 32X" + b"\0" * 64)
        self.assert_decision(path, "sega32x", "certain")

    def test_saturn_header_in_iso(self):
        path = self.make("Game.iso", b"SEGA SEGASATURN " + b"\0" * 64)
        self.assert_decision(path, "saturn", "certain")

    def test_iso9660_playstation(self):
        self.assert_decision(self.make("Game.iso", PLAYSTATION_ISO), "psx", "certain")
        spaced = b"\0" * 0x8000 + pvd(b"PLAYSTATION", b" ")
        self.assert_decision(self.make("Spaced.iso", spaced), "psx", "certain")

    def test_iso9660_psp(self):
        path = self.make("Game.iso", b"\0" * 0x8000 + pvd(b"PSP GAME"))
        self.assert_decision(path, "psp", "certain")

    def test_iso9660_other_system_id_stays_ambiguous(self):
        path = self.make("Game.iso", b"\0" * 0x8000 + pvd(b"LINUX"))
        self.assert_decision(path, None, "ambiguous")

    def test_iso9660_without_unused_byte_does_not_match(self):
        old_layout = b"\0" * 0x8000 + b"\x01CD001\x01" + b"PLAYSTATION" + b"\0" * 64
        self.assert_decision(self.make("Game.iso", old_layout), None, "ambiguous")

    def test_raw_2352_iso_in_img(self):
        path = self.make("Game.img", b"\0" * 0x9310 + pvd(b"PLAYSTATION"))
        self.assert_decision(path, "psx", "certain")

    def test_signature_ignored_when_system_rejects_extension(self):
        path = self.make("Game.bin", PLAYSTATION_ISO)
        self.assert_decision(path, None, "ambiguous")

    def test_md_with_megadrive_header(self):
        header = b"\0" * 0x100 + b"SEGA MEGA DRIVE " + b"\0" * 64
        self.assert_decision(self.make("notes.md", header), "megadrive", "certain")
        self.assert_decision(self.make("notes.md", b"# hello"), None, "unknown")

    def test_rom_headers(self):
        self.assert_decision(self.make("Game.rom", b"AB" + b"\0" * 16), "msx1", "probable")
        self.assert_decision(self.make("Game.rom", b"CART" + b"\0" * 16), "atari800", "certain")

    def test_dsk_col_ipf_t64_crt_tzx_lnx_lha_headers(self):
        headers = [
            ("Game.dsk", b"MV - CPC", "amstradcpc", "certain"),
            ("Game.col", b"\xaa\x55", "colecovision", "probable"),
            ("Game.ipf", b"CAPS", "atarist", "probable"),
            ("Game.t64", b"C64 tape image file", "c64", "certain"),
            ("Game.crt", b"C64 CARTRIDGE   ", "c64", "certain"),
            ("Game.tzx", b"ZXTape!\x1a", "zxspectrum", "certain"),
            ("Game.lnx", b"LYNX", "lynx", "certain"),
            ("Game.lha", b"\0\0-lh5-", "amiga1200", "probable"),
        ]
        for name, data, system, confidence in headers:
            self.assert_decision(self.make(name, data + b"\0" * 16), system, confidence)

    def test_empty_file_is_not_inspected(self):
        self.assert_decision(self.make("Game.bin", b""), None, "ambiguous")

    def test_zip_single_inner_extension(self):
        path = self.make_zip("Game.zip", [("Game.nes", b"data")])
        decision = self.assert_decision(path, "nes", "certain")
        self.assertIn(".nes", decision.reason)

    def test_zip_inner_default(self):
        path = self.make_zip("Game.zip", [("Game.sfc", b"data")])
        self.assert_decision(path, "snes", "probable")

    def test_zip_inner_header(self):
        path = self.make_zip("Game.zip", [("Game.dsk", b"MV - CPC" + b"\0" * 16)])
        self.assert_decision(path, "amstradcpc", "certain")

    def test_zip_shared_inner_extension_without_header(self):
        path = self.make_zip("Game.zip", [("Game.rom", b"\0" * 32)])
        decision = self.assert_decision(path, None, "ambiguous")
        self.assertIn("msx1", decision.candidates)

    def test_zip_cue_and_bin_use_bin_header(self):
        path = self.make_zip(
            "Game.zip",
            [("Game.cue", CUE), ("Game.bin", b"SEGA SEGASATURN " + b"\0" * 64)],
        )
        self.assert_decision(path, "saturn", "certain")

    def test_zip_mixed_systems_is_unknown(self):
        path = self.make_zip("Game.zip", [("Game.nes", b"data"), ("Game.sfc", b"data")])
        self.assert_decision(path, None, "unknown")

    def test_zip_for_system_that_rejects_zip_warns(self):
        path = self.make_zip("Game.zip", [("Game.cue", CUE), ("Game.bin", PLAYSTATION_ISO)])
        decision = self.assert_decision(path, "psx", "certain")
        self.assertTrue(any("no acepta .zip" in warning for warning in decision.warnings))

    def test_zip_corrupt_is_unknown(self):
        decision = self.assert_decision(self.make("Game.zip", b"not a zip"), None, "unknown")
        self.assertIn("corrupto", decision.reason)

    def test_7z_uses_inner_names(self):
        with mock.patch(
            "knulli_webdrop.classify.archives.inner_names", return_value=["Game.gb"]
        ):
            self.assert_decision(Path("x.7z"), "gb", "probable")

    def test_zip_with_staging_suffix_is_inspected(self):
        source = self.make_zip("Game.zip", [("Game.nes", b"data")])
        part = self.dir / f"{uuid.uuid4()}.part"
        shutil.copyfile(source, part)
        decision = self.classifier.classify_file(part, name="Game.zip")
        self.assertEqual((decision.system, decision.confidence), ("nes", "certain"))
        with mock.patch(
            "knulli_webdrop.classify.archives.inner_names", return_value=["Game.gb"]
        ) as inner_names:
            decision = self.classifier.classify_file(Path("abc.part"), name="Game.7z")
        self.assertEqual((decision.system, decision.confidence), ("gb", "probable"))
        inner_names.assert_called_once_with(Path("abc.part"), "7z")


if __name__ == "__main__":
    unittest.main()
