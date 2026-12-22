"""Tests for classification by file name and advisory inner-name preview."""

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
        self.assertEqual(decision.reason_code, "classify.single_owner")
        self.assertEqual(
            decision.reason_params,
            {"system": "Nintendo Entertainment System", "ext": "nes"},
        )
        self.assertEqual(decision.warnings_meta, ())
        self.assertIsNone(decision.error_code)

    def test_extension_is_case_insensitive(self):
        self.assertEqual(self.classifier.classify_name("GAME.NES").system, "nes")

    def test_no_extension_is_unknown(self):
        for name in ("README", ".hidden", "Game."):
            decision = self.classifier.classify_name(name)
            self.assertEqual((decision.system, decision.confidence), (None, "unknown"), name)
            self.assertEqual(decision.reason_code, "classify.no_extension")
            self.assertEqual(decision.reason_params, {})

    def test_unknown_extension(self):
        decision = self.classifier.classify_name("notes.txt")
        self.assertEqual((decision.system, decision.confidence), (None, "unknown"))
        self.assertIn(".txt", decision.reason)
        self.assertEqual(decision.reason_code, "classify.unknown_extension")
        self.assertEqual(decision.reason_params, {"ext": "txt"})

    def test_shared_extension_with_default_is_probable(self):
        decision = self.classifier.classify_name("Game.sfc")
        self.assertEqual((decision.system, decision.confidence), ("snes", "probable"))
        self.assertEqual(decision.candidates, ("satellaview", "snes", "snes-msu1", "sufami"))
        self.assertEqual(decision.reason_code, "classify.default_shared")
        self.assertEqual(
            decision.reason_params,
            {"ext": "sfc", "system": "Super Nintendo Entertainment System"},
        )

    def test_shared_extension_without_default_is_ambiguous(self):
        decision = self.classifier.classify_name("Game.bin")
        self.assertEqual((decision.system, decision.confidence), (None, "ambiguous"))
        self.assertEqual(
            decision.candidates,
            ("adam", "atari800", "colecovision", "megadrive", "pcengine", "sega32x"),
        )
        self.assertEqual(decision.reason_code, "classify.ambiguous_shared")
        self.assertEqual(decision.reason_params, {"ext": "bin", "count": 6})

    def test_md_is_never_megadrive_by_name(self):
        decision = self.classifier.classify_name("notes.md")
        self.assertEqual((decision.system, decision.confidence), (None, "unknown"))
        self.assertEqual(decision.reason_code, "classify.md_not_megadrive")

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
            {
                "system",
                "confidence",
                "reason",
                "candidates",
                "warnings",
                "inspect",
                "reason_code",
                "reason_params",
                "warnings_meta",
                "error_code",
            },
        )
        self.assertIsInstance(payload["candidates"], list)
        self.assertIsInstance(payload["warnings"], list)
        self.assertEqual(payload["reason_code"], "classify.default_shared")
        self.assertEqual(
            payload["reason_params"],
            {"ext": "sfc", "system": "Super Nintendo Entertainment System"},
        )
        self.assertEqual(payload["warnings_meta"], [])
        self.assertIsNone(payload["error_code"])


class PreviewClassificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.classifier = Classifier(load_system_table([FIXTURE], ROMS))

    def test_single_nes_is_certain(self):
        decision = self.classifier.classify_inner_names("Game.zip", ["Game.nes"])
        self.assertEqual((decision.system, decision.confidence), ("nes", "certain"))
        self.assertEqual(decision.candidates, ("nes",))
        self.assertEqual(decision.reason_code, "classify.inner_single")
        self.assertEqual(
            decision.reason_params,
            {"joined": [".nes"], "system": "Nintendo Entertainment System"},
        )
        self.assertEqual(decision.warnings, ())
        self.assertIsNone(decision.error_code)

    def test_single_sms_is_certain(self):
        table = SystemTable(
            [System("mastersystem", "Sega Master System", ("sms", "zip"))]
        )
        decision = Classifier(table).classify_inner_names("Game.zip", ["Game.sms"])
        self.assertEqual(
            (decision.system, decision.confidence), ("mastersystem", "certain")
        )
        self.assertEqual(decision.reason_code, "classify.inner_single")

    def test_sfc_is_probable(self):
        decision = self.classifier.classify_inner_names("Game.zip", ["Game.sfc"])
        self.assertEqual((decision.system, decision.confidence), ("snes", "probable"))
        self.assertEqual(decision.candidates, ("satellaview", "snes", "snes-msu1", "sufami"))
        self.assertEqual(decision.reason_code, "classify.inner_default")
        self.assertEqual(
            decision.reason_params,
            {"ext": "sfc", "system": "Super Nintendo Entertainment System"},
        )

    def test_header_dependent_extensions_stay_ambiguous(self):
        cases = {
            "bin": 6,
            "dsk": 8,
            "iso": 7,
            "rom": 8,
        }
        for ext, count in cases.items():
            with self.subTest(ext=ext):
                decision = self.classifier.classify_inner_names(
                    "Game.zip", [f"Game.{ext}"]
                )
                self.assertEqual(
                    (decision.system, decision.confidence), (None, "ambiguous")
                )
                self.assertEqual(len(decision.candidates), count)
                self.assertEqual(decision.reason_code, "classify.inner_ambiguous")

    def test_cue_and_bin_stay_ambiguous_without_headers(self):
        decision = self.classifier.classify_inner_names(
            "Game.zip", ["Game.cue", "Game.bin"]
        )
        self.assertEqual((decision.system, decision.confidence), (None, "ambiguous"))
        self.assertEqual(len(decision.candidates), 8)
        self.assertIn("saturn", decision.candidates)
        self.assertEqual(decision.reason_params["joined"], [".cue"])

    def test_mixed_systems_is_unknown(self):
        decision = self.classifier.classify_inner_names(
            "Game.zip", ["Game.nes", "Game.sfc"]
        )
        self.assertEqual((decision.system, decision.confidence), (None, "unknown"))
        self.assertEqual(decision.candidates, ())
        self.assertEqual(decision.reason_code, "classify.inner_mismatch")
        self.assertEqual(decision.reason_params, {"joined": [".nes", ".sfc"]})

    def test_no_recognizable_rom_is_unknown(self):
        decision = self.classifier.classify_inner_names("Game.zip", ["README"])
        self.assertEqual((decision.system, decision.confidence), (None, "unknown"))
        self.assertEqual(decision.candidates, ())
        self.assertEqual(decision.reason_code, "classify.no_inner_roms")

    def test_text_only_is_unknown(self):
        decision = self.classifier.classify_inner_names("Game.zip", ["notes.txt"])
        self.assertEqual((decision.system, decision.confidence), (None, "unknown"))
        self.assertEqual(decision.candidates, ())
        self.assertEqual(decision.reason_code, "classify.inner_mismatch")

    def test_empty_entries_is_confirmed_empty(self):
        decision = self.classifier.classify_inner_names("Game.zip", [])
        self.assertEqual((decision.system, decision.confidence), (None, "unknown"))
        self.assertEqual(decision.candidates, ())
        self.assertEqual(decision.warnings, ())
        self.assertEqual(decision.reason, "El .zip está vacío.")
        self.assertEqual(decision.reason_code, "archive.zip.empty")
        self.assertEqual(decision.error_code, "archive.zip.empty")

    def test_metadata_only_entries_is_confirmed_empty(self):
        decision = self.classifier.classify_inner_names(
            "Game.zip", ["dir/", "__MACOSX/._Game.nes", ".DS_Store", "Thumbs.db"]
        )
        self.assertEqual(decision.error_code, "archive.zip.empty")

    def test_entries_are_normalized_again(self):
        decision = self.classifier.classify_inner_names(
            "Game.zip",
            [
                "dir/Game.nes",
                "Game.nes",
                "__MACOSX/._Game.nes",
                ".DS_Store",
                "Game.nes\0ignored",
            ],
        )
        self.assertEqual((decision.system, decision.confidence), ("nes", "certain"))

    def test_container_warning_matches_upload_rule(self):
        decision = self.classifier.classify_inner_names("Game.zip", ["Game.pbp"])
        self.assertEqual((decision.system, decision.confidence), ("psx", "probable"))
        self.assertEqual(
            decision.warnings,
            ("PlayStation no acepta .zip: extrae el archivo y sube su contenido.",),
        )
        self.assertEqual(
            decision.warnings_meta,
            (
                (
                    "classify.warning.container_extract",
                    {"system": "PlayStation", "ext": "zip"},
                ),
            ),
        )

    def test_7z_is_not_previewed_from_entries(self):
        decision = self.classifier.classify_inner_names("Game.7z", ["Game.nes"])
        self.assertEqual(decision, self.classifier.classify_name("Game.7z"))
        self.assertIsNone(decision.error_code)

    def test_non_archive_returns_name_decision(self):
        decision = self.classifier.classify_inner_names("Game.nes", ["Game.sfc"])
        self.assertEqual(decision, self.classifier.classify_name("Game.nes"))

    def test_confirmed_browser_error_helper(self):
        decision = self.classifier.classify_inner_error("Game.zip", "encrypted")
        self.assertEqual((decision.system, decision.confidence), (None, "unknown"))
        self.assertEqual(decision.candidates, ())
        self.assertEqual(decision.warnings, ())
        self.assertEqual(decision.reason, "El .zip está cifrado.")
        self.assertEqual(decision.reason_code, "archive.zip.encrypted")
        self.assertEqual(decision.error_code, "archive.zip.encrypted")
        self.assertEqual(
            self.classifier.classify_inner_error("Game.nes", "corrupt"),
            self.classifier.classify_name("Game.nes"),
        )

    def test_joined_extensions_are_capped(self):
        extensions = tuple(f"e{index}" for index in range(10)) + ("zip",)
        table = SystemTable([System("multi", "Multi System", extensions)])
        classifier = Classifier(table)
        decision = classifier.classify_inner_names(
            "Game.zip", [f"Game.e{index}" for index in range(10)]
        )
        self.assertEqual((decision.system, decision.confidence), ("multi", "certain"))
        self.assertIn("…", decision.reason)
        self.assertNotIn(".e8", decision.reason)
        self.assertNotIn(".e9", decision.reason)
        self.assertEqual(
            decision.reason_params["joined"],
            [".e0", ".e1", ".e2", ".e3", ".e4", ".e5", ".e6", ".e7", "…"],
        )


if __name__ == "__main__":
    unittest.main()
