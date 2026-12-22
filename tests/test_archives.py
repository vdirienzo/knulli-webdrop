"""Tests for listing the contents of archives without extracting them."""

import io
import os
import shutil
import struct
import subprocess
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from knulli_webdrop.archives import (
    MAX_7Z_LISTING_BYTES,
    MAX_ARCHIVE_ENTRIES,
    MAX_ENTRY_NAME_BYTES,
    MAX_TOTAL_NAME_BYTES,
    MAX_ZIP_DIRECTORY_BYTES,
    MAX_ZIP_ENTRIES,
    ZIP_ENCRYPTED_FLAGS,
    ZIP_READ_ERRORS,
    ArchiveError,
    archive_error,
    base_names,
    inner_names,
    message_for,
    parse_7z_list,
)

SEVEN_ZIP_LISTING = """\
7-Zip (a) [64] 17.05 : Copyright (c) 1999-2021 Igor Pavlov

Scanning the drive for archives:
1 file, 1339892 bytes (1309 KiB)

Listing archive: /userdata/roms/gba/Gem Smashers.7z

--
Path = /userdata/roms/gba/Gem Smashers.7z
Type = 7z
Physical Size = 1339892

----------
Path = Gem Smashers.gba
Size = 4194304
Folder = -
Attributes = A

Path = docs
Folder = +

Path = docs/readme.txt
Size = 12
Folder = -

----------
Everything is Ok
"""

EMPTY_LISTING = """\
7-Zip (a) [64] 17.05 : Copyright (c) 1999-2021 Igor Pavlov

Listing archive: /userdata/roms/gba/Empty.7z

--
Path = /userdata/roms/gba/Empty.7z
Type = 7z

----------
Everything is Ok
"""

ATTRIBUTES_LISTING = """\
7-Zip (r) 26.06 (x64) : Igor Pavlov

Listing archive: /userdata/roms/gb/Game.7z

--
Path = /userdata/roms/gb/Game.7z
Type = 7z

----------
Path = docs
Size = 0
Attributes = D drwxrwx---

Path = Game.gb
Size = 1024
Attributes = A -rw-rw----
"""


class _FakeStdout:
    def __init__(self, data: bytes):
        self._data = data
        self._offset = 0

    def fileno(self):
        raise io.UnsupportedOperation("fileno")

    def read(self, size=-1):
        if self._offset >= len(self._data):
            return b""
        if size is None or size < 0:
            end = len(self._data)
        else:
            end = min(len(self._data), self._offset + size)
        chunk = self._data[self._offset:end]
        self._offset = end
        return chunk


class _FakeProcess:
    def __init__(self, stdout, returncode=0):
        self.stdout = stdout
        self.returncode = returncode
        self.killed = False
        self.waited = False

    def wait(self, timeout=None):
        self.waited = True
        return self.returncode

    def kill(self):
        self.killed = True


def _central_entry_offset(data: bytes, name: bytes) -> int:
    offset = data.find(b"PK\x01\x02")
    while offset != -1:
        name_len = struct.unpack_from("<H", data, offset + 28)[0]
        if data[offset + 46:offset + 46 + name_len] == name:
            return offset
        offset = data.find(b"PK\x01\x02", offset + 4)
    raise AssertionError(f"central entry {name!r} not found")


class ZipListingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def make_zip(self, name, entries):
        path = self.dir / name
        with zipfile.ZipFile(path, "w") as archive:
            for entry in entries:
                archive.writestr(entry, b"")
        return path

    def patch_entry(self, path, name, *, flags=None, extract_version=None, filename=None):
        data = bytearray(path.read_bytes())
        offset = _central_entry_offset(data, name.encode("utf-8"))
        if flags is not None:
            struct.pack_into("<H", data, offset + 8, flags)
        if extract_version is not None:
            struct.pack_into("<H", data, offset + 6, extract_version)
        if filename is not None:
            old_len = struct.unpack_from("<H", data, offset + 28)[0]
            self.assertEqual(len(filename), old_len)
            data[offset + 46:offset + 46 + old_len] = filename
        path.write_bytes(data)
        return path

    def assert_archive_error(self, path, code, fragment=None):
        with self.assertRaises(ArchiveError) as caught:
            inner_names(path)
        self.assertEqual(caught.exception.code, code)
        if fragment is not None:
            self.assertIn(fragment, str(caught.exception))
        return caught.exception

    def test_constants(self):
        self.assertEqual(MAX_ARCHIVE_ENTRIES, 5000)
        self.assertEqual(MAX_ZIP_ENTRIES, MAX_ARCHIVE_ENTRIES)
        self.assertEqual(MAX_ENTRY_NAME_BYTES, 4096)
        self.assertEqual(MAX_TOTAL_NAME_BYTES, 2 * 1024 * 1024)
        self.assertEqual(ZIP_ENCRYPTED_FLAGS, 0x1 | 0x40 | 0x2000)
        self.assertEqual(MAX_7Z_LISTING_BYTES, 4 * 1024 * 1024)
        self.assertEqual(MAX_ZIP_DIRECTORY_BYTES, 8 * 1024 * 1024)
        self.assertIn(UnicodeDecodeError, ZIP_READ_ERRORS)
        self.assertIn(NotImplementedError, ZIP_READ_ERRORS)

    def test_zip_single_file(self):
        self.assertEqual(inner_names(self.make_zip("one.zip", ["Game.sfc"])), ["Game.sfc"])

    def test_zip_drops_directories_and_metadata(self):
        path = self.make_zip(
            "mixed.zip",
            [
                "dir/",
                "dir/Game.sfc",
                "__MACOSX/._Game.sfc",
                ".DS_Store",
                "Thumbs.db",
                "desktop.ini",
                "sub/dir/Other.nes",
            ],
        )
        self.assertEqual(inner_names(path), ["Game.sfc", "Other.nes"])

    def test_zip_keeps_order_and_drops_duplicates(self):
        path = self.make_zip("dupes.zip", ["b.nes", "a.nes", "x/b.nes"])
        self.assertEqual(inner_names(path), ["b.nes", "a.nes"])

    def test_zip_empty(self):
        path = self.make_zip("empty.zip", [])
        self.assert_archive_error(path, "archive.zip.empty", "vacío")

    def test_zip_only_metadata_is_empty(self):
        path = self.make_zip(
            "metadata.zip", ["dir/", "__MACOSX/._Game.nes", ".DS_Store", "Thumbs.db"]
        )
        self.assert_archive_error(path, "archive.zip.empty", "vacío")

    def test_zip_corrupt(self):
        path = self.dir / "x.zip"
        path.write_bytes(b"not a zip")
        self.assert_archive_error(path, "archive.zip.corrupt", "corrupto")

    def test_zip_invalid_utf8_name_is_corrupt(self):
        path = self.make_zip("badutf8.zip", ["AAAAAA.nes"])
        self.patch_entry(
            path, "AAAAAA.nes", flags=0x800, filename=b"Bad\xff\xfeX.nes"
        )
        self.assert_archive_error(path, "archive.zip.corrupt", "corrupto")

    def test_zip_unsupported_extract_version_is_corrupt(self):
        path = self.make_zip("version.zip", ["Game.nes"])
        self.patch_entry(path, "Game.nes", extract_version=64)
        self.assert_archive_error(path, "archive.zip.corrupt", "corrupto")

    def test_zip_encrypted_flags(self):
        for flag in (0x1, 0x40, 0x2000):
            with self.subTest(flag=hex(flag)):
                path = self.make_zip(f"encrypted{flag:x}.zip", ["Game.nes"])
                self.patch_entry(path, "Game.nes", flags=flag)
                self.assert_archive_error(path, "archive.zip.encrypted", "cifrado")

    def test_zip_data_descriptor_flag_is_not_encryption(self):
        path = self.make_zip("descriptor.zip", ["Game.nes"])
        self.patch_entry(path, "Game.nes", flags=0x8)
        self.assertEqual(inner_names(path), ["Game.nes"])

    def test_zip_too_many_entries(self):
        path = self.make_zip("big.zip", [f"f{i}.bin" for i in range(5001)])
        self.assert_archive_error(path, "archive.zip.too_many", "demasiados")

    def test_zip_too_many_precedes_encrypted(self):
        path = self.make_zip("bigenc.zip", [f"f{i}.bin" for i in range(5001)])
        self.patch_entry(path, "f0.bin", flags=0x1)
        self.assert_archive_error(path, "archive.zip.too_many", "demasiados")

    def test_zip_name_too_large(self):
        path = self.make_zip("long.zip", ["a" * (MAX_ENTRY_NAME_BYTES + 1) + ".nes"])
        self.assert_archive_error(path, "archive.zip.too_large", "largos")

    def test_zip_name_cap_includes_filtered_entries(self):
        path = self.make_zip("longdir.zip", ["a" * (MAX_ENTRY_NAME_BYTES + 1) + "/"])
        self.assert_archive_error(path, "archive.zip.too_large", "largos")

    def test_zip_total_name_bytes_too_large(self):
        # Each name stays under the per-entry cap but their sum exceeds the total.
        entries = [
            f"{index:05d}" + "a" * 4090 + ".nes" for index in range(513)
        ]
        path = self.make_zip("manylong.zip", entries)
        self.assert_archive_error(path, "archive.zip.too_large", "largos")

    def test_zip_encrypted_precedes_too_large(self):
        path = self.make_zip(
            "enclong.zip", ["a" * (MAX_ENTRY_NAME_BYTES + 1) + ".nes"]
        )
        self.patch_entry(path, "a" * (MAX_ENTRY_NAME_BYTES + 1) + ".nes", flags=0x1)
        self.assert_archive_error(path, "archive.zip.encrypted", "cifrado")

    def test_zip_declared_directory_too_large_is_rejected(self):
        path = self.make_zip("hugedir.zip", ["Game.nes"])
        data = bytearray(path.read_bytes())
        eocd = data.rfind(b"PK\x05\x06")
        struct.pack_into("<I", data, eocd + 12, MAX_ZIP_DIRECTORY_BYTES + 1)
        path.write_bytes(data)
        self.assert_archive_error(path, "archive.zip.too_large", "largos")

    def test_not_an_archive(self):
        path = self.dir / "notes.txt"
        path.write_text("hola", encoding="utf-8")
        self.assert_archive_error(path, "archive.not_archive", "No es un archivo comprimido")

    def test_inner_names_kind_overrides_suffix(self):
        path = self.make_zip("data.part", ["Game.nes"])
        with self.assertRaises(ArchiveError) as caught:
            inner_names(path)
        self.assertEqual(caught.exception.code, "archive.not_archive")
        self.assertEqual(inner_names(path, "zip"), ["Game.nes"])
        with mock.patch("shutil.which", return_value=None):
            with self.assertRaisesRegex(ArchiveError, r"\.7z") as caught:
                inner_names(Path("x.anything"), "7z")
        self.assertEqual(caught.exception.code, "archive.7z.unavailable")

    def test_base_names_normalizes_and_filters(self):
        self.assertEqual(
            base_names(
                [
                    "dir\\Game.nes",
                    "x/Game.nes",
                    "Game.nes\0ignored",
                    "Game.nes",
                    "._hidden.nes",
                    "__MACOSX/._Game.nes",
                    ".DS_Store",
                    "Thumbs.db",
                    "desktop.ini",
                    "folder/",
                    "A.nes",
                    "a.nes",
                ]
            ),
            ["Game.nes", "A.nes", "a.nes"],
        )

    def test_archive_error_lookup(self):
        self.assertEqual(
            archive_error("zip", "corrupt"),
            ("archive.zip.corrupt", "El .zip está corrupto."),
        )
        self.assertEqual(
            archive_error("zip", "encrypted"),
            ("archive.zip.encrypted", "El .zip está cifrado."),
        )
        self.assertEqual(
            archive_error("zip", "empty"),
            ("archive.zip.empty", "El .zip está vacío."),
        )
        self.assertEqual(
            archive_error("zip", "too_many"),
            ("archive.zip.too_many", "El .zip tiene demasiados archivos."),
        )
        self.assertEqual(
            archive_error("zip", "too_large"),
            ("archive.zip.too_large", "El .zip tiene nombres demasiado largos."),
        )
        self.assertEqual(
            archive_error("7z", "corrupt_or_encrypted"),
            ("archive.7z.corrupt_or_encrypted", "El .7z está corrupto o cifrado."),
        )
        self.assertEqual(
            archive_error("7z", "encrypted"),
            ("archive.7z.encrypted", "El .7z está cifrado."),
        )
        self.assertEqual(
            archive_error("7z", "empty"),
            ("archive.7z.empty", "El .7z está vacío."),
        )
        self.assertEqual(
            archive_error("7z", "too_many"),
            ("archive.7z.too_many", "El .7z tiene demasiados archivos."),
        )
        self.assertEqual(
            archive_error("7z", "too_large"),
            ("archive.7z.too_large", "El .7z tiene nombres demasiado largos."),
        )
        self.assertEqual(
            archive_error("7z", "unavailable"),
            (
                "archive.7z.unavailable",
                "No se puede inspeccionar .7z en esta consola.",
            ),
        )
        self.assertEqual(message_for("zip", "empty"), "El .zip está vacío.")


class SevenZipListingTests(unittest.TestCase):
    def listing_process(self, text, returncode=0):
        return _FakeProcess(_FakeStdout(text.encode("utf-8")), returncode)

    def run_listing(self, process):
        with mock.patch("shutil.which", return_value="/usr/bin/7zr"):
            with mock.patch(
                "knulli_webdrop.archives.subprocess.Popen", return_value=process
            ):
                return inner_names(Path("x.7z"))

    def assert_listing_error(self, process, code, fragment=None):
        with mock.patch("shutil.which", return_value="/usr/bin/7zr"):
            with mock.patch(
                "knulli_webdrop.archives.subprocess.Popen", return_value=process
            ):
                with self.assertRaises(ArchiveError) as caught:
                    inner_names(Path("x.7z"))
        self.assertEqual(caught.exception.code, code)
        if fragment is not None:
            self.assertIn(fragment, str(caught.exception))
        return caught.exception

    def test_parse_7z_list(self):
        self.assertEqual(
            parse_7z_list(SEVEN_ZIP_LISTING), ["Gem Smashers.gba", "docs/readme.txt"]
        )

    def test_parse_7z_list_empty(self):
        self.assertEqual(parse_7z_list(EMPTY_LISTING), [])

    def test_parse_7z_list_attributes_d(self):
        self.assertEqual(parse_7z_list(ATTRIBUTES_LISTING), ["Game.gb"])

    def test_7z_missing_binary_is_reported(self):
        with mock.patch("shutil.which", return_value=None):
            with self.assertRaisesRegex(ArchiveError, r"\.7z") as caught:
                inner_names(Path("x.7z"))
        self.assertEqual(caught.exception.code, "archive.7z.unavailable")

    def test_7z_run_does_not_read_stdin(self):
        process = self.listing_process(SEVEN_ZIP_LISTING)
        with mock.patch("shutil.which", return_value="/usr/bin/7zr"):
            with mock.patch(
                "knulli_webdrop.archives.subprocess.Popen", return_value=process
            ) as popen:
                self.assertEqual(
                    inner_names(Path("x.7z")), ["Gem Smashers.gba", "readme.txt"]
                )
        args, kwargs = popen.call_args
        self.assertEqual(args[0][0], "/usr/bin/7zr")
        self.assertEqual(args[0][1:4], ["l", "-slt", "-sccUTF-8"])
        self.assertIs(kwargs["stdin"], subprocess.DEVNULL)
        self.assertIs(kwargs["stderr"], subprocess.DEVNULL)
        self.assertIs(kwargs["stdout"], subprocess.PIPE)
        self.assertEqual(kwargs["cwd"], "/usr/bin")
        self.assertTrue(process.waited)

    def test_7z_nonzero_exit_is_corrupt_or_encrypted(self):
        process = self.listing_process(SEVEN_ZIP_LISTING, returncode=2)
        self.assert_listing_error(
            process, "archive.7z.corrupt_or_encrypted", "corrupto o cifrado"
        )

    def test_7z_encrypted_entry(self):
        listing = SEVEN_ZIP_LISTING.replace(
            "Folder = -\nAttributes = A", "Folder = -\nAttributes = A\nEncrypted = +"
        )
        process = self.listing_process(listing)
        self.assert_listing_error(process, "archive.7z.encrypted", "cifrado")

    def test_7z_encrypted_archive_header(self):
        listing = SEVEN_ZIP_LISTING.replace(
            "Type = 7z\n", "Type = 7z\nEncrypted = +\n"
        )
        process = self.listing_process(listing)
        self.assert_listing_error(process, "archive.7z.encrypted", "cifrado")

    def test_7z_empty(self):
        process = self.listing_process(EMPTY_LISTING)
        self.assert_listing_error(process, "archive.7z.empty", "vacío")

    def test_7z_too_many_entries_counts_folders(self):
        lines = [SEVEN_ZIP_LISTING.split("----------")[0], "----------"]
        for index in range(MAX_ARCHIVE_ENTRIES + 1):
            lines.append(f"Path = f{index}.gb")
            lines.append("Folder = -")
            lines.append("")
        lines.append("----------")
        process = self.listing_process("\n".join(lines))
        self.assert_listing_error(process, "archive.7z.too_many", "demasiados")

    def test_7z_name_too_large(self):
        long_name = "a" * (MAX_ENTRY_NAME_BYTES + 1) + ".gb"
        listing = f"----------\nPath = {long_name}\nFolder = -\n\n----------\n"
        process = self.listing_process(listing)
        self.assert_listing_error(process, "archive.7z.too_large", "largos")

    def test_7z_total_name_bytes_too_large(self):
        listing = (
            "----------\n"
            "Path = " + "a" * 15 + ".gb\nFolder = -\n\n"
            "Path = " + "b" * 15 + ".gb\nFolder = -\n\n"
            "----------\n"
        )
        process = self.listing_process(listing)
        with mock.patch("knulli_webdrop.archives.MAX_TOTAL_NAME_BYTES", 20):
            self.assert_listing_error(process, "archive.7z.too_large", "largos")

    def test_7z_output_cap_kills_and_reaps(self):
        process = _FakeProcess(_FakeStdout(b"x" * 100))
        with mock.patch("knulli_webdrop.archives.MAX_7Z_LISTING_BYTES", 64):
            self.assert_listing_error(process, "archive.7z.too_many", "demasiados")
        self.assertTrue(process.killed)
        self.assertTrue(process.waited)

    def test_7z_timeout_kills_and_reaps(self):
        read_fd, write_fd = os.pipe()
        self.addCleanup(os.close, read_fd)
        self.addCleanup(os.close, write_fd)

        class PipeStdout:
            def fileno(self):
                return read_fd

            def read(self, size=-1):
                return b""

        process = _FakeProcess(PipeStdout())
        with mock.patch("knulli_webdrop.archives.SEVEN_ZIP_TIMEOUT", 0.05):
            self.assert_listing_error(
                process, "archive.7z.corrupt_or_encrypted", "corrupto o cifrado"
            )
        self.assertTrue(process.killed)
        self.assertTrue(process.waited)

    @unittest.skipUnless(shutil.which("7zr"), "7zr is not installed")
    def test_7z_integration(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "Game.gb").write_bytes(b"\0" * 1024)
            subprocess.run(
                ["7zr", "a", "game.7z", "Game.gb"],
                cwd=directory,
                check=True,
                capture_output=True,
            )
            self.assertEqual(inner_names(directory / "game.7z"), ["Game.gb"])


if __name__ == "__main__":
    unittest.main()
