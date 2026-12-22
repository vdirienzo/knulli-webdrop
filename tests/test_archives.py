"""Tests for listing the contents of archives without extracting them."""

import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from knulli_webdrop.archives import ArchiveError, inner_names, parse_7z_list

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
        with self.assertRaisesRegex(ArchiveError, "vacío"):
            inner_names(self.make_zip("empty.zip", []))

    def test_zip_corrupt(self):
        path = self.dir / "x.zip"
        path.write_bytes(b"not a zip")
        with self.assertRaisesRegex(ArchiveError, "corrupto"):
            inner_names(path)

    def test_zip_too_many_entries(self):
        path = self.make_zip("big.zip", [f"f{i}.bin" for i in range(5001)])
        with self.assertRaisesRegex(ArchiveError, "demasiados"):
            inner_names(path)

    def test_not_an_archive(self):
        path = self.dir / "notes.txt"
        path.write_text("hola", encoding="utf-8")
        with self.assertRaisesRegex(ArchiveError, "No es un archivo comprimido"):
            inner_names(path)

    def test_inner_names_kind_overrides_suffix(self):
        path = self.make_zip("data.part", ["Game.nes"])
        with self.assertRaises(ArchiveError):
            inner_names(path)
        self.assertEqual(inner_names(path, "zip"), ["Game.nes"])
        with mock.patch("shutil.which", return_value=None):
            with self.assertRaisesRegex(ArchiveError, r"\.7z"):
                inner_names(Path("x.anything"), "7z")


class SevenZipListingTests(unittest.TestCase):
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
            with self.assertRaisesRegex(ArchiveError, r"\.7z"):
                inner_names(Path("x.7z"))

    def test_7z_run_does_not_read_stdin(self):
        done = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=SEVEN_ZIP_LISTING.encode("utf-8"), stderr=b""
        )
        with mock.patch("shutil.which", return_value="/usr/bin/7zr"):
            with mock.patch(
                "knulli_webdrop.archives.subprocess.run", return_value=done
            ) as run:
                self.assertEqual(inner_names(Path("x.7z")), ["Gem Smashers.gba", "readme.txt"])
        self.assertIs(run.call_args.kwargs["stdin"], subprocess.DEVNULL)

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
