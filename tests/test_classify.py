"""Tests for classification by file name."""

import unittest
from pathlib import Path

from knulli_webdrop.classify import Classifier
from knulli_webdrop.systems import System, SystemTable, load_system_table

FIXTURE = Path(__file__).parent / "fixtures" / "es_systems.cfg"
ROMS = Path("/userdata/roms")


class ClassifyNameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.classifier = Classifier(load_system_table([FIXTURE], ROMS))

    def test_single_owner_is_certain(self):
        decision = self.classifier.classify_name("Game.nes")
        self.assertEqual(decision.system, "nes")
        self.assertEqual(decision.confidence, "certain")
        self.assertEqual(decision.candidates, ("nes",))
        self.assertEqual(decision.warnings, ())

    def test_extension_is_case_insensitive(self):
        self.assertEqual(self.classifier.classify_name("GAME.NES").system, "nes")

    def test_no_extension_is_unknown(self):
        for name in ("README", ".hidden", "Game."):
            decision = self.classifier.classify_name(name)
            self.assertEqual((decision.system, decision.confidence), (None, "unknown"), name)

    def test_unknown_extension(self):
        decision = self.classifier.classify_name("notes.txt")
        self.assertEqual((decision.system, decision.confidence), (None, "unknown"))
        self.assertIn(".txt", decision.reason)

    def test_shared_extension_with_default_is_probable(self):
        decision = self.classifier.classify_name("Game.sfc")
        self.assertEqual((decision.system, decision.confidence), ("snes", "probable"))
        self.assertEqual(decision.candidates, ("satellaview", "snes", "snes-msu1", "sufami"))

    def test_shared_extension_without_default_is_ambiguous(self):
        decision = self.classifier.classify_name("Game.bin")
        self.assertEqual((decision.system, decision.confidence), (None, "ambiguous"))
        self.assertEqual(
            decision.candidates,
            ("adam", "atari800", "colecovision", "megadrive", "pcengine", "sega32x"),
        )

    def test_md_is_never_megadrive_by_name(self):
        decision = self.classifier.classify_name("notes.md")
        self.assertEqual((decision.system, decision.confidence), (None, "unknown"))

    def test_default_dropped_when_system_missing(self):
        table = SystemTable(
            [
                System("snes-msu1", "MSU1", ("sfc",)),
                System("sufami", "Sufami Turbo", ("sfc",)),
            ]
        )
        decision = Classifier(table).classify_name("Game.sfc")
        self.assertEqual((decision.system, decision.confidence), (None, "ambiguous"))

    def test_inspect_flag(self):
        self.assertIs(self.classifier.classify_name("Game.zip").to_json()["inspect"], True)
        self.assertIs(self.classifier.classify_name("Game.nes").to_json()["inspect"], False)

    def test_to_json_keys(self):
        payload = self.classifier.classify_name("Game.sfc").to_json()
        self.assertEqual(
            set(payload),
            {"system", "confidence", "reason", "candidates", "warnings", "inspect"},
        )
        self.assertIsInstance(payload["candidates"], list)
        self.assertIsInstance(payload["warnings"], list)


if __name__ == "__main__":
    unittest.main()
