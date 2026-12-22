"""Tests for the system table loaded from es_systems.cfg."""

import tempfile
import unittest
from pathlib import Path

from knulli_webdrop.systems import load_system_table

FIXTURE = Path(__file__).parent / "fixtures" / "es_systems.cfg"
ROMS = Path("/userdata/roms")


class SystemTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = load_system_table([FIXTURE], ROMS)

    def test_keeps_only_systems_with_extensions_under_roms_root(self):
        table = self.table
        self.assertEqual(len(table.systems), 49)
        self.assertIn("snes", table.systems)
        self.assertNotIn("amiga", table.systems)
        self.assertNotIn("imageviewer", table.systems)

    def test_owners_are_sorted_system_ids(self):
        table = self.table
        self.assertEqual(table.owners("sfc"), ("satellaview", "snes", "snes-msu1", "sufami"))
        self.assertEqual(
            table.owners("bin"),
            ("adam", "atari800", "colecovision", "megadrive", "pcengine", "sega32x"),
        )
        self.assertEqual(table.owners("gen"), ("megadrive",))

    def test_owners_is_case_insensitive_and_strips_dot(self):
        table = self.table
        self.assertEqual(table.owners("SFC"), table.owners("sfc"))
        self.assertEqual(table.owners(".sfc"), table.owners("sfc"))
        self.assertEqual(table.owners("txt"), ())

    def test_accepts(self):
        table = self.table
        self.assertTrue(table.accepts("snes", "zip"))
        self.assertFalse(table.accepts("psx", "zip"))
        self.assertFalse(table.accepts("nope", "zip"))
        self.assertTrue(table.accepts("megadrive", ".BIN"))

    def test_ids_sorted_by_display_name(self):
        table = self.table
        self.assertEqual(table.ids()[0], "archimedes")
        self.assertEqual(table.ids()[-1], "zx81")
        self.assertEqual(table.get("snes").name, "Super Nintendo Entertainment System")

    def test_later_file_overrides_extensions(self):
        with tempfile.TemporaryDirectory() as tmp:
            override = Path(tmp) / "override.cfg"
            override.write_text(
                "<systemList><system><name>c64</name>"
                "<extension>.d64 .tap</extension></system></systemList>",
                encoding="utf-8",
            )
            table = load_system_table([FIXTURE, override], ROMS)
        self.assertTrue(table.accepts("c64", "tap"))
        self.assertFalse(table.accepts("c64", "t64"))
        self.assertEqual(table.get("c64").extensions, ("d64", "tap"))
        self.assertEqual(table.get("c64").name, "Commodore 64")
        self.assertEqual(table.owners("t64"), ("c20", "pet"))

    def test_invalid_xml_names_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            broken = Path(tmp) / "broken.cfg"
            broken.write_text("<systemList>", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "broken.cfg"):
                load_system_table([broken], ROMS)

    def test_no_systems_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            elsewhere = Path(tmp) / "elsewhere.cfg"
            elsewhere.write_text(
                "<systemList><system><name>x</name><extension>.x</extension>"
                "<path>/elsewhere/x</path></system></systemList>",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "no systems"):
                load_system_table([elsewhere], ROMS)


if __name__ == "__main__":
    unittest.main()
