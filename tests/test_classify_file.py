"""Tests for classification by file content and by archive contents."""

import shutil
import struct
import tempfile
import unittest
import uuid
import zipfile
from pathlib import Path
from unittest import mock

from knulli_webdrop import archives
from knulli_webdrop.classify import Classifier
from knulli_webdrop.systems import load_system_table

FIXTURE = Path(__file__).parent / "fixtures" / "es_systems.cfg"
ROMS = Path("/userdata/roms")

CUE = b'FILE "Game.bin" BINARY\n'


def pvd(system_id, padding=b"\0"):
    """Start of a Primary Volume Descriptor: type, CD001, version, unused byte, id."""
    return b"\x01CD001\x01\x00" + system_id.ljust(32, padding)


PLAYSTATION_ISO = b"\0" * 0x8000 + pvd(b"PLAYSTATION")


def patch_zip_entry(path, name, *, flags=None, extract_version=None, filename=None):
    data = bytearray(path.read_bytes())
    offset = data.find(b"PK\x01\x02")
    wanted = name.encode("utf-8")
    while offset != -1:
        name_len = struct.unpack_from("<H", data, offset + 28)[0]
        if data[offset + 46:offset + 46 + name_len] == wanted:
            break
        offset = data.find(b"PK\x01\x02", offset + 4)
    if offset == -1:
        raise AssertionError(f"central entry {name!r} not found")
    if flags is not None:
        struct.pack_into("<H", data, offset + 8, flags)
    if extract_version is not None:
        struct.pack_into("<H", data, offset + 6, extract_version)
    if filename is not None:
        old_len = struct.unpack_from("<H", data, offset + 28)[0]
        assert len(filename) == old_len
        data[offset + 46:offset + 46 + old_len] = filename
    path.write_bytes(data)
    return path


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
        decision = self.assert_decision(path, "megadrive", "certain")
        self.assertEqual(decision.reason_code, "classify.signature_header")
        self.assertEqual(decision.reason_params, {"system": "Mega Drive"})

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
        self.assertEqual(decision.reason_code, "classify.inner_single")

    def test_zip_inner_default(self):
        path = self.make_zip("Game.zip", [("Game.sfc", b"data")])
        self.assert_decision(path, "snes", "probable")

    def test_zip_inner_header(self):
        path = self.make_zip("Game.zip", [("Game.dsk", b"MV - CPC" + b"\0" * 16)])
        decision = self.assert_decision(path, "amstradcpc", "certain")
        self.assertEqual(decision.reason_code, "classify.inner_header")
        self.assertEqual(
            decision.reason_params,
            {"ext": "dsk", "system": "Amstrad CPC"},
        )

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
        decision = self.assert_decision(path, None, "unknown")
        self.assertEqual(decision.candidates, ())
        self.assertEqual(decision.reason_code, "classify.inner_mismatch")

    def test_zip_for_system_that_rejects_zip_warns(self):
        path = self.make_zip("Game.zip", [("Game.cue", CUE), ("Game.bin", PLAYSTATION_ISO)])
        decision = self.assert_decision(path, "psx", "certain")
        self.assertTrue(any("no acepta .zip" in warning for warning in decision.warnings))
        self.assertEqual(
            decision.warnings_meta,
            (
                (
                    "classify.warning.container_extract",
                    {"system": "PlayStation", "ext": "zip"},
                ),
            ),
        )

    def test_container_warning_matches_preview(self):
        path = self.make_zip("Game.zip", [("Game.pbp", b"data")])
        decision = self.assert_decision(path, "psx", "probable")
        preview = self.classifier.classify_inner_names("Game.zip", ["Game.pbp"])
        self.assertEqual(decision.warnings, preview.warnings)
        self.assertEqual(decision.warnings_meta, preview.warnings_meta)
        self.assertTrue(any("no acepta .zip" in warning for warning in decision.warnings))

    def test_zip_corrupt_is_unknown_with_empty_candidates_and_code(self):
        decision = self.assert_decision(self.make("Game.zip", b"not a zip"), None, "unknown")
        self.assertIn("corrupto", decision.reason)
        self.assertEqual(decision.candidates, ())
        self.assertEqual(decision.error_code, "archive.zip.corrupt")
        self.assertEqual(decision.reason_code, "archive.zip.corrupt")

    def test_zip_invalid_utf8_name_is_corrupt_not_500(self):
        path = self.make_zip("Bad.zip", [("AAAAAA.nes", b"data")])
        patch_zip_entry(path, "AAAAAA.nes", flags=0x800, filename=b"Bad\xff\xfeX.nes")
        decision = self.assert_decision(path, None, "unknown")
        self.assertEqual(decision.candidates, ())
        self.assertEqual(decision.error_code, "archive.zip.corrupt")

    def test_zip_unsupported_extract_version_is_corrupt_not_500(self):
        path = self.make_zip("Version.zip", [("Game.nes", b"data")])
        patch_zip_entry(path, "Game.nes", extract_version=64)
        decision = self.assert_decision(path, None, "unknown")
        self.assertEqual(decision.candidates, ())
        self.assertEqual(decision.error_code, "archive.zip.corrupt")

    def test_zip_encrypted_is_unknown_with_empty_candidates_and_code(self):
        path = self.make_zip("Encrypted.zip", [("Game.nes", b"data")])
        patch_zip_entry(path, "Game.nes", flags=0x1)
        decision = self.assert_decision(path, None, "unknown")
        self.assertEqual(decision.candidates, ())
        self.assertEqual(decision.error_code, "archive.zip.encrypted")
        self.assertIn("cifrado", decision.reason)

    def test_zip_empty_is_unknown_with_empty_candidates_and_code(self):
        path = self.make_zip("Empty.zip", [])
        decision = self.assert_decision(path, None, "unknown")
        self.assertEqual(decision.candidates, ())
        self.assertEqual(decision.error_code, "archive.zip.empty")
        self.assertIn("vacío", decision.reason)

    def test_zip_second_open_errors_are_corrupt(self):
        errors = (
            UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad"),
            NotImplementedError("zip file version 6.4"),
            EOFError("truncated"),
            ValueError("bad"),
            struct.error("bad"),
        )
        for error in errors:
            with self.subTest(error=type(error).__name__):
                with mock.patch(
                    "knulli_webdrop.classify.archives.inner_names",
                    return_value=["Game.nes"],
                ):
                    with mock.patch(
                        "knulli_webdrop.classify.zipfile.ZipFile",
                        side_effect=error,
                    ):
                        decision = self.classifier.classify_file(
                            Path("x.zip"), name="Game.zip"
                        )
                self.assertEqual(decision.candidates, ())
                self.assertEqual(decision.error_code, "archive.zip.corrupt")
                self.assertEqual(decision.reason, "El .zip está corrupto.")

    def test_7z_uses_inner_names(self):
        with mock.patch(
            "knulli_webdrop.classify.archives.inner_names", return_value=["Game.gb"]
        ):
            self.assert_decision(Path("x.7z"), "gb", "probable")

    def test_7z_archive_error_has_empty_candidates_and_code(self):
        with mock.patch(
            "knulli_webdrop.classify.archives.inner_names",
            side_effect=archives.ArchiveError(
                "El .7z está cifrado.", "archive.7z.encrypted"
            ),
        ):
            decision = self.classifier.classify_file(Path("x.7z"), name="Game.7z")
        self.assertEqual((decision.system, decision.confidence), (None, "unknown"))
        self.assertEqual(decision.candidates, ())
        self.assertEqual(decision.error_code, "archive.7z.encrypted")
        self.assertEqual(decision.reason_code, "archive.7z.encrypted")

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

    def test_explicit_container_warning_helper(self):
        self.assertIsNone(self.classifier.explicit_container_warning("nes", "zip"))
        self.assertEqual(
            self.classifier.explicit_container_warning("psx", "zip"),
            "PlayStation no acepta .zip: es posible que no aparezca.",
        )

    def test_verify_archive_warnings(self):
        path = self.make_zip("Game.zip", [("Game.nes", b"data")])
        self.assertEqual(self.classifier.verify_archive(path, "Game.zip", "nes"), ())
        self.assertEqual(
            self.classifier.verify_archive(path, "Game.zip", "psx"),
            ("PlayStation no acepta .zip: es posible que no aparezca.",),
        )
        bad = self.make("Bad.zip", b"not a zip")
        self.assertEqual(
            self.classifier.verify_archive(bad, "Bad.zip", "nes"),
            ("El .zip está corrupto.",),
        )
        self.assertEqual(
            self.classifier.verify_archive(self.make("Game.nes", b"data"), "Game.nes", "psx"),
            (),
        )


if __name__ == "__main__":
    unittest.main()
