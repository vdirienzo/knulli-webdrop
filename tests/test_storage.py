"""Tests for knulli_webdrop.storage: safe disk names, staging and placement."""

import errno
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from knulli_webdrop.storage import (
    Storage,
    StorageError,
    find_existing,
    free_bytes,
    safe_name,
)


def _temp_dir(case: unittest.TestCase) -> Path:
    """A scratch directory that unittest removes when the test ends."""
    holder = tempfile.TemporaryDirectory(prefix="knulli-webdrop-")
    case.addCleanup(holder.cleanup)
    return Path(holder.name)


class SafeNameTests(unittest.TestCase):
    def test_safe_name_accepts_typical_rom_names(self):
        self.assertEqual(
            safe_name("Super Mario World (USA) [!].sfc"),
            "Super Mario World (USA) [!].sfc",
        )
        self.assertEqual(safe_name("cafe\u0301.gba"), "caf\u00e9.gba")

    def test_safe_name_rejects_separators_and_controls(self):
        for name in ["a/b", "a\\b", "a\0b", "a\nb", "..", ".hidden", "x.", "x "]:
            with self.subTest(name=name):
                with self.assertRaises(StorageError) as caught:
                    safe_name(name)
                self.assertEqual(caught.exception.status, 400)
                self.assertEqual(
                    caught.exception.message, "El nombre tiene caracteres no válidos."
                )
                self.assertEqual(caught.exception.code, "storage.invalid_chars")
                self.assertEqual(caught.exception.params, {})

    def test_safe_name_rejects_exfat_invalid_characters(self):
        for name in ['a:b', 'a?b', 'a*b', 'a"b', 'a<b', 'a>b', 'a|b']:
            with self.subTest(name=name):
                with self.assertRaises(StorageError) as caught:
                    safe_name(name)
                self.assertEqual(caught.exception.status, 400)
                self.assertEqual(
                    caught.exception.message, "El nombre tiene caracteres no válidos."
                )

    def test_safe_name_rejects_long_names(self):
        with self.assertRaises(StorageError) as caught:
            safe_name("a" * 201)
        self.assertEqual(caught.exception.status, 400)
        self.assertEqual(caught.exception.message, "El nombre es demasiado largo.")
        self.assertEqual(caught.exception.code, "storage.name_too_long")
        self.assertEqual(safe_name("a" * 200), "a" * 200)

    def test_safe_name_counts_bytes_not_characters(self):
        # "é" takes two bytes: 100 characters are 200 bytes, one more is too long.
        self.assertEqual(safe_name("\u00e9" * 100), "\u00e9" * 100)
        with self.assertRaises(StorageError) as caught:
            safe_name("\u00e9" * 101)
        self.assertEqual(caught.exception.status, 400)
        self.assertEqual(caught.exception.message, "El nombre es demasiado largo.")
        self.assertEqual(caught.exception.code, "storage.name_too_long")

    def test_safe_name_rejects_empty_name(self):
        with self.assertRaises(StorageError) as caught:
            safe_name("")
        self.assertEqual(caught.exception.status, 400)
        self.assertEqual(caught.exception.message, "El nombre está vacío.")
        self.assertEqual(caught.exception.code, "storage.empty_name")

    def test_safe_name_rejects_invalid_utf8(self):
        with self.assertRaises(StorageError) as caught:
            safe_name("game\ud800.sfc")
        self.assertEqual(caught.exception.status, 400)
        self.assertEqual(caught.exception.message, "El nombre no es UTF-8 válido.")
        self.assertEqual(caught.exception.code, "storage.invalid_utf8")


class StorageErrorTests(unittest.TestCase):
    def test_default_code_and_params(self):
        error = StorageError(500, "Fallo.", extra_value=1)
        self.assertEqual(error.status, 500)
        self.assertEqual(error.message, "Fallo.")
        self.assertEqual(error.code, "storage.error")
        self.assertEqual(error.params, {})
        self.assertEqual(error.extra, {"extra_value": 1})

    def test_code_and_params_are_keyword_only(self):
        error = StorageError(400, "Fallo.", code="storage.custom", params={"x": 1})
        self.assertEqual(error.code, "storage.custom")
        self.assertEqual(error.params, {"x": 1})


class FindExistingTests(unittest.TestCase):
    def setUp(self):
        self.directory = _temp_dir(self)

    def test_find_existing_is_case_insensitive(self):
        (self.directory / "Game.SFC").write_bytes(b"rom")
        self.assertEqual(find_existing(self.directory, "game.sfc"), "Game.SFC")
        self.assertIsNone(find_existing(self.directory, "other.sfc"))

    def test_find_existing_without_directory_is_none(self):
        self.assertIsNone(find_existing(self.directory / "missing", "game.sfc"))

    def test_find_existing_matches_exfat_upcase(self):
        # exFAT folds names through a one-to-one up-case table, so a dotless i
        # and an I are the same file there, and so are "Straße" and "straße";
        # "STRASSE" is longer than "Straße", so it is a different file.
        (self.directory / "\u0131.png").write_bytes(b"rom")
        (self.directory / "Stra\u00dfe.sfc").write_bytes(b"rom")
        self.assertEqual(find_existing(self.directory, "I.png"), "\u0131.png")
        self.assertEqual(
            find_existing(self.directory, "stra\u00dfe.sfc"), "Stra\u00dfe.sfc"
        )
        self.assertIsNone(find_existing(self.directory, "STRASSE.SFC"))

    def test_find_existing_listing_failure_is_500(self):
        with mock.patch(
            "knulli_webdrop.storage.os.listdir", side_effect=PermissionError("denied")
        ):
            with self.assertRaises(StorageError) as caught:
                find_existing(self.directory, "Game.sfc")
        self.assertEqual(caught.exception.status, 500)
        self.assertEqual(caught.exception.message, "No se pudo leer la carpeta.")
        self.assertEqual(caught.exception.code, "storage.dir_unreadable")


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.root = _temp_dir(self)
        self.roms = self.root / "roms"
        self.staging = self.root / "state" / "staging"
        self.storage = Storage(self.roms, self.staging)

    def _staged(self, content=b"rom bytes") -> Path:
        """A finished upload waiting in staging."""
        temp = self.storage.new_temp()
        temp.write_bytes(content)
        return temp

    def test_new_temp_creates_staging_and_unique_names(self):
        temp = self.storage.new_temp()
        self.assertEqual(temp.parent, self.staging)
        self.assertTrue(temp.name.endswith(".part"))
        self.assertTrue(self.staging.is_dir())
        self.assertFalse(temp.exists())
        self.assertNotEqual(temp, self.storage.new_temp())

    def test_place_moves_temp_into_system_folder(self):
        temp = self._staged()
        final = self.storage.place(temp, "snes", "Game.sfc")
        self.assertEqual(final, self.roms / "snes" / "Game.sfc")
        self.assertEqual(final.read_bytes(), b"rom bytes")
        self.assertFalse(temp.exists())

    def test_place_conflict_is_case_insensitive(self):
        target_dir = self.roms / "snes"
        target_dir.mkdir(parents=True)
        (target_dir / "game.sfc").write_bytes(b"old")
        temp = self._staged(b"new")
        with self.assertRaises(StorageError) as caught:
            self.storage.place(temp, "snes", "Game.sfc")
        self.assertEqual(caught.exception.status, 409)
        self.assertEqual(caught.exception.extra, {"exists": True})
        self.assertEqual(caught.exception.code, "storage.exists_file")
        self.assertEqual((target_dir / "game.sfc").read_bytes(), b"old")
        self.assertTrue(temp.exists())

    def test_place_overwrite_replaces_existing(self):
        target_dir = self.roms / "snes"
        target_dir.mkdir(parents=True)
        (target_dir / "game.sfc").write_bytes(b"old")
        temp = self._staged(b"new")
        final = self.storage.place(temp, "snes", "Game.sfc", overwrite=True)
        self.assertEqual(final, target_dir / "Game.sfc")
        self.assertEqual(final.read_bytes(), b"new")
        self.assertEqual([entry.name for entry in target_dir.iterdir()], ["Game.sfc"])
        self.assertFalse(temp.exists())

    def test_place_overwrite_same_name_is_atomic(self):
        target_dir = self.roms / "snes"
        target_dir.mkdir(parents=True)
        (target_dir / "Game.sfc").write_bytes(b"old")
        temp = self._staged(b"new")
        final = self.storage.place(temp, "snes", "Game.sfc", overwrite=True)
        self.assertEqual(final, target_dir / "Game.sfc")
        self.assertEqual(final.read_bytes(), b"new")
        self.assertEqual([entry.name for entry in target_dir.iterdir()], ["Game.sfc"])
        self.assertFalse(temp.exists())

    def test_place_overwrite_keeps_existing_when_replace_fails(self):
        target_dir = self.roms / "snes"
        target_dir.mkdir(parents=True)
        (target_dir / "Game.sfc").write_bytes(b"old")
        temp = self._staged(b"new")
        # The final rename is the only os.replace call in place().
        with mock.patch(
            "knulli_webdrop.storage.os.replace", side_effect=OSError(errno.EIO, "boom")
        ):
            with self.assertRaises(StorageError) as caught:
                self.storage.place(temp, "snes", "Game.sfc", overwrite=True)
        self.assertEqual(caught.exception.status, 500)
        self.assertEqual((target_dir / "Game.sfc").read_bytes(), b"old")
        self.assertTrue(temp.exists())

    def test_place_overwrite_directory_conflict(self):
        target_dir = self.roms / "snes"
        folder = target_dir / "Game.sfc"
        folder.mkdir(parents=True)
        (folder / "keep.bin").write_bytes(b"keep")
        temp = self._staged(b"new")
        with self.assertRaises(StorageError) as caught:
            self.storage.place(temp, "snes", "Game.sfc", overwrite=True)
        self.assertEqual(caught.exception.status, 409)
        self.assertEqual(caught.exception.extra, {"exists": True})
        self.assertEqual(caught.exception.code, "storage.exists_dir")
        self.assertEqual((folder / "keep.bin").read_bytes(), b"keep")
        self.assertTrue(temp.exists())

    def test_place_rejects_invalid_name_before_writing(self):
        temp = self._staged()
        with self.assertRaises(StorageError) as caught:
            self.storage.place(temp, "snes", "../escape.sfc")
        self.assertEqual(caught.exception.status, 400)
        self.assertEqual(caught.exception.code, "storage.invalid_chars")
        self.assertFalse(self.roms.exists())
        self.assertTrue(temp.exists())

    def test_place_across_filesystems_is_500_and_keeps_existing(self):
        target_dir = self.roms / "snes"
        target_dir.mkdir(parents=True)
        (target_dir / "Game.sfc").write_bytes(b"old")
        temp = self._staged(b"new")
        cross_device = OSError(errno.EXDEV, "cross-device")
        with mock.patch("knulli_webdrop.storage.os.replace", side_effect=cross_device):
            with self.assertRaises(StorageError) as caught:
                self.storage.place(temp, "snes", "Game.sfc", overwrite=True)
        self.assertEqual(caught.exception.status, 500)
        self.assertEqual(
            caught.exception.message,
            "No se pudo guardar el archivo: la carpeta temporal está en otro disco.",
        )
        self.assertEqual(caught.exception.code, "storage.cross_device")
        self.assertEqual((target_dir / "Game.sfc").read_bytes(), b"old")
        self.assertTrue(temp.exists())

    def test_place_write_error_is_500(self):
        temp = self._staged()
        with mock.patch(
            "knulli_webdrop.storage.os.replace", side_effect=OSError(errno.EIO, "boom")
        ):
            with self.assertRaises(StorageError) as caught:
                self.storage.place(temp, "snes", "Game.sfc")
        self.assertEqual(caught.exception.status, 500)
        self.assertEqual(caught.exception.message, "No se pudo guardar el archivo.")
        self.assertEqual(caught.exception.code, "storage.save_failed")
        self.assertTrue(temp.exists())

    def test_move_between_systems(self):
        source_dir = self.roms / "snes"
        source_dir.mkdir(parents=True)
        (source_dir / "Game.sfc").write_bytes(b"rom")
        final = self.storage.move("Game.sfc", "snes", "megadrive")
        self.assertEqual(final, self.roms / "megadrive" / "Game.sfc")
        self.assertEqual(final.read_bytes(), b"rom")
        self.assertFalse((source_dir / "Game.sfc").exists())

    def test_move_missing_source_is_404(self):
        (self.roms / "snes").mkdir(parents=True)
        with self.assertRaises(StorageError) as caught:
            self.storage.move("Game.sfc", "snes", "megadrive")
        self.assertEqual(caught.exception.status, 404)
        self.assertEqual(caught.exception.code, "storage.not_in_source")
        self.assertFalse((self.roms / "megadrive").exists())

    def test_move_conflict_is_409_and_keeps_source(self):
        source_dir = self.roms / "snes"
        source_dir.mkdir(parents=True)
        (source_dir / "Game.sfc").write_bytes(b"rom")
        target_dir = self.roms / "megadrive"
        target_dir.mkdir(parents=True)
        (target_dir / "game.sfc").write_bytes(b"other")
        with self.assertRaises(StorageError) as caught:
            self.storage.move("Game.sfc", "snes", "megadrive")
        self.assertEqual(caught.exception.status, 409)
        self.assertEqual(caught.exception.extra, {"exists": True})
        self.assertEqual(caught.exception.code, "storage.exists_dest")
        self.assertEqual((source_dir / "Game.sfc").read_bytes(), b"rom")
        self.assertEqual((target_dir / "game.sfc").read_bytes(), b"other")

    def test_move_write_error_is_500(self):
        source_dir = self.roms / "snes"
        source_dir.mkdir(parents=True)
        (source_dir / "Game.sfc").write_bytes(b"rom")
        with mock.patch(
            "knulli_webdrop.storage.os.replace", side_effect=OSError(errno.EIO, "boom")
        ):
            with self.assertRaises(StorageError) as caught:
                self.storage.move("Game.sfc", "snes", "megadrive")
        self.assertEqual(caught.exception.status, 500)
        self.assertEqual(caught.exception.message, "No se pudo mover el archivo.")
        self.assertEqual(caught.exception.code, "storage.move_failed")
        self.assertEqual((source_dir / "Game.sfc").read_bytes(), b"rom")

    def test_cleanup_staging_removes_leftovers(self):
        self._staged(b"one")
        self._staged(b"two")
        self.assertEqual(self.storage.cleanup_staging(), 2)
        self.assertEqual(list(self.staging.iterdir()), [])

    def test_cleanup_staging_without_directory_is_zero(self):
        self.assertEqual(self.storage.cleanup_staging(), 0)
        self.assertFalse(self.staging.exists())

    def test_free_bytes_is_positive(self):
        self.assertGreater(free_bytes(self.root), 0)

    def test_free_bytes_falls_back_to_existing_ancestor(self):
        missing = self.root / "missing" / "nested" / "state"
        self.assertFalse(missing.exists())
        self.assertEqual(free_bytes(missing), free_bytes(self.root))
        self.assertGreater(free_bytes(missing), 0)

    def test_free_bytes_propagates_other_os_errors(self):
        missing = self.root / "missing"
        with mock.patch(
            "knulli_webdrop.storage.os.statvfs",
            side_effect=PermissionError("denied"),
        ):
            with self.assertRaises(PermissionError):
                free_bytes(missing)


if __name__ == "__main__":
    unittest.main()
