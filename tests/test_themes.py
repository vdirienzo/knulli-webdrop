"""Tests for the shared colour theme registry and its CSS tokens."""

import dataclasses
import re
import unittest
from pathlib import Path

from knulli_webdrop import themes
from knulli_webdrop.themes import (
    DEFAULT_THEME,
    THEME_LABELS,
    THEME_NAMES,
    THEMES,
    Theme,
    get_theme,
)

CSS_PATH = Path(__file__).resolve().parent.parent / "knulli_webdrop" / "web" / "themes.css"

WEB_TOKEN_NAMES = (
    "--bg",
    "--bg-grid",
    "--bg-scan",
    "--surface",
    "--surface-raised",
    "--surface-deep",
    "--backdrop",
    "--line",
    "--line-strong",
    "--text",
    "--text-muted",
    "--text-faint",
    "--on-accent",
    "--accent",
    "--accent-2",
    "--accent-3",
    "--accent-4",
    "--accent-strong",
    "--focus-ring",
    "--selection",
    "--ok",
    "--warn",
    "--danger",
    "--info",
    "--ok-surface",
    "--warn-surface",
    "--danger-surface",
    "--info-surface",
)

# Exact values from themes-visual.md §3.2, in THEME_NAMES order.
WEB_ROWS = {
    "--bg": ("#05060F", "#000A05", "#0C0700", "#100620", "#0C160C", "#0E1822"),
    "--bg-grid": ("#0C142A", "#03160B", "#241502", "#281048", "#162A16", "#16283A"),
    "--bg-scan": ("#03040A", "#000503", "#080400", "#0A0316", "#070F07", "#0A121A"),
    "--surface": ("#0A1024", "#03170B", "#1B1003", "#1E0C3A", "#172A17", "#152433"),
    "--surface-raised": ("#121C3A", "#082612", "#2B1A05", "#2E1458", "#223D22", "#1E3346"),
    "--surface-deep": ("#060A18", "#010F08", "#120B01", "#160A2C", "#101F10", "#0A131C"),
    "--backdrop": (
        "rgba(3, 4, 10, 0.82)",
        "rgba(0, 5, 3, 0.82)",
        "rgba(8, 4, 0, 0.84)",
        "rgba(10, 3, 22, 0.82)",
        "rgba(7, 15, 7, 0.82)",
        "rgba(10, 18, 26, 0.82)",
    ),
    "--line": ("#20335E", "#0F4523", "#5A3708", "#55248C", "#375A37", "#2B4559"),
    "--line-strong": ("#4A6EB0", "#1F8A48", "#A26612", "#9646DC", "#5F8F5F", "#587F95"),
    "--text": ("#E8F8FF", "#CFFFD9", "#FFDCA0", "#FAECFF", "#E3F2B8", "#F2F6F3"),
    "--text-muted": ("#8FA9D2", "#74C98C", "#D8A050", "#C09CE8", "#A6BC72", "#A9BAC6"),
    "--text-faint": ("#607395", "#4C8B5F", "#966E35", "#876AAB", "#748952", "#758693"),
    "--on-accent": ("#05060F", "#00140A", "#1A0E00", "#120622", "#0C160C", "#0A131C"),
    "--accent": ("#00F5FF", "#00FF66", "#FFB000", "#00F0FF", "#B9D47A", "#22D3BE"),
    "--accent-2": ("#FF2BD6", "#C6FF5C", "#FF8A1F", "#FF4FB8", "#A3C46A", "#F5AE43"),
    "--accent-3": ("#A98BFF", "#4DE8C2", "#FFE38A", "#B07CFF", "#E3F2B8", "#FF8A3D"),
    "--accent-4": ("#C6FF3D", "#9CFF7A", "#FFE9A8", "#FFD166", "#D8F090", "#7FB2FF"),
    "--accent-strong": ("#59F8FF", "#59FF9C", "#FFCC59", "#59F5FF", "#D2E3A9", "#6FE2D5"),
    "--focus-ring": ("#FFFFFF", "#F2FFF5", "#FFF6E0", "#FFFFFF", "#F4FFCC", "#FFFFFF"),
    "--selection": ("#083547", "#033C1A", "#3F2A03", "#19305A", "#314527", "#174049"),
    "--ok": ("#39FF88", "#00E65C", "#FFE9A8", "#4DFFC8", "#D8F090", "#6EE7A8"),
    "--warn": ("#FFB020", "#F2E85C", "#FF9E2C", "#FFBE3C", "#F0D878", "#F5AE43"),
    "--danger": ("#FF3B6B", "#FF7A7A", "#FF6A55", "#FF6B8A", "#FF9C84", "#FF7B72"),
    "--info": ("#00F5FF", "#4DE8C2", "#FFE38A", "#00F0FF", "#D8F090", "#7FB2FF"),
    "--ok-surface": ("#123634", "#033818", "#3F331D", "#263351", "#364A2A", "#234346"),
    "--warn-surface": ("#312A23", "#293818", "#3F270A", "#42283A", "#3A4627", "#393A36"),
    "--danger-surface": ("#31172F", "#2B271D", "#3F1E10", "#421B47", "#3C3C28", "#3A323D"),
    "--info-surface": ("#083547", "#0F3828", "#3F3219", "#19305A", "#364A2A", "#263B54"),
}

SDL_KEYS = (
    "SD_BG",
    "SD_GRID",
    "SD_SCAN",
    "SD_PANEL",
    "SD_DEEP",
    "SD_LINE",
    "SD_LINE_HI",
    "SD_TEXT",
    "SD_MUTED",
    "SD_ACCENT",
    "SD_ACCENT2",
    "SD_PIN",
    "SD_OK",
    "SD_WARN",
    "SD_DANGER",
)

# Exact values from themes-visual.md §3.3, in THEME_NAMES order.
SDL_ROWS = {
    "SD_BG": ("#05060F", "#000A05", "#0C0700", "#100620", "#0C160C", "#0E1822"),
    "SD_GRID": ("#0C142A", "#03160B", "#241502", "#281048", "#162A16", "#16283A"),
    "SD_SCAN": ("#03040A", "#000503", "#080400", "#0A0316", "#070F07", "#0A121A"),
    "SD_PANEL": ("#0A1024", "#03170B", "#1B1003", "#1E0C3A", "#172A17", "#152433"),
    "SD_DEEP": ("#060A18", "#010B06", "#100901", "#140828", "#0E1B0E", "#0A131C"),
    "SD_LINE": ("#20335E", "#0F4523", "#5A3708", "#55248C", "#375A37", "#2B4559"),
    "SD_LINE_HI": ("#4A6EB0", "#1F8A48", "#A26612", "#9646DC", "#5F8F5F", "#587F95"),
    "SD_TEXT": ("#E8F8FF", "#CFFFD9", "#FFDCA0", "#FAECFF", "#E3F2B8", "#F2F6F3"),
    "SD_MUTED": ("#8FA9D2", "#74C98C", "#D8A050", "#C09CE8", "#A6BC72", "#A9BAC6"),
    "SD_ACCENT": ("#00F5FF", "#00FF66", "#FFB000", "#00F0FF", "#B9D47A", "#22D3BE"),
    "SD_ACCENT2": ("#FF2BD6", "#C6FF5C", "#FF8A1F", "#FF4FB8", "#D8F090", "#F5AE43"),
    "SD_PIN": ("#C6FF3D", "#C6FF5C", "#FFE9A8", "#FFD166", "#F0D878", "#F5AE43"),
    "SD_OK": ("#39FF88", "#00E65C", "#FFE9A8", "#4DFFC8", "#D8F090", "#6EE7A8"),
    "SD_WARN": ("#FFB020", "#F2E85C", "#FFE27A", "#FFBE3C", "#F0D878", "#F5AE43"),
    "SD_DANGER": ("#FF3B6B", "#FF7A7A", "#FF6A55", "#FF6B8A", "#FF9C84", "#FF7B72"),
}

EXPECTED_THEME_NAMES = ("cyberpunk", "matrix", "amber_crt", "synthwave", "game_boy", "knulli")
EXPECTED_THEME_LABELS = {
    "cyberpunk": "Cyberpunk",
    "matrix": "Matrix",
    "amber_crt": "Amber CRT",
    "synthwave": "Synthwave",
    "game_boy": "Game Boy",
    "knulli": "Knulli",
}

COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
BLOCK_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")
DECL_RE = re.compile(r"^\s*(--[a-z0-9-]+)\s*:\s*(.*?)\s*$")


def _hex_to_rgb(value):
    value = value.strip().lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


def _rgb(value):
    if isinstance(value, tuple):
        return value
    value = value.strip()
    if value.startswith("#"):
        return _hex_to_rgb(value)
    match = re.fullmatch(
        r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*([0-9.]+))?\s*\)", value
    )
    if not match:
        raise ValueError(f"unsupported colour value: {value!r}")
    return tuple(int(part) for part in match.groups()[:3])


def _luminance(rgb):
    def channel(value):
        value = value / 255
        if value <= 0.04045:
            return value / 12.92
        return ((value + 0.055) / 1.055) ** 2.4

    red, green, blue = (channel(part) for part in rgb)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast(foreground, background):
    light, dark = sorted((_luminance(_rgb(foreground)), _luminance(_rgb(background))), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def _parse_css(text):
    without_comments = COMMENT_RE.sub("", text)
    blocks = []
    for match in BLOCK_RE.finditer(without_comments):
        selector = re.sub(r"\s+", " ", match.group(1).strip())
        declarations = {}
        for raw in match.group(2).split(";"):
            raw = raw.strip()
            if not raw:
                continue
            decl = DECL_RE.match(raw)
            if not decl:
                raise AssertionError(f"unexpected CSS declaration: {raw!r}")
            name, value = decl.groups()
            if name in declarations:
                raise AssertionError(f"duplicate CSS token: {name}")
            declarations[name] = value
        blocks.append((selector, declarations))
    outside = BLOCK_RE.sub("", without_comments)
    return blocks, outside


class ThemeRegistryTests(unittest.TestCase):
    def test_default_and_order(self):
        self.assertEqual(DEFAULT_THEME, "cyberpunk")
        self.assertEqual(THEME_NAMES, EXPECTED_THEME_NAMES)
        self.assertEqual(tuple(THEMES), EXPECTED_THEME_NAMES)
        self.assertEqual(THEME_LABELS, EXPECTED_THEME_LABELS)

    def test_theme_objects_and_token_sets(self):
        self.assertTrue(dataclasses.is_dataclass(Theme))
        self.assertEqual(
            {field.name for field in dataclasses.fields(Theme)},
            {"id", "label", "web", "sdl"},
        )
        for theme_id in THEME_NAMES:
            with self.subTest(theme=theme_id):
                theme = THEMES[theme_id]
                self.assertIsInstance(theme, Theme)
                self.assertEqual(theme.id, theme_id)
                self.assertEqual(theme.label, THEME_LABELS[theme_id])
                self.assertEqual(tuple(theme.web), WEB_TOKEN_NAMES)
                self.assertEqual(tuple(theme.sdl), SDL_KEYS)
                for value in theme.web.values():
                    self.assertIsInstance(value, str)
                for rgb in theme.sdl.values():
                    self.assertIsInstance(rgb, tuple)
                    self.assertEqual(len(rgb), 3)
                    self.assertTrue(all(isinstance(part, int) and 0 <= part <= 255 for part in rgb))

    def test_web_tokens_match_exact_design_values(self):
        for index, theme_id in enumerate(THEME_NAMES):
            with self.subTest(theme=theme_id):
                theme = THEMES[theme_id]
                expected = {token: WEB_ROWS[token][index] for token in WEB_TOKEN_NAMES}
                self.assertEqual(theme.web, expected)

    def test_sdl_palette_matches_exact_design_values(self):
        for index, theme_id in enumerate(THEME_NAMES):
            with self.subTest(theme=theme_id):
                theme = THEMES[theme_id]
                expected = {key: _hex_to_rgb(SDL_ROWS[key][index]) for key in SDL_KEYS}
                self.assertEqual(theme.sdl, expected)

    def test_sdl_tokens_shared_with_web_tokens(self):
        shared = {
            "SD_BG": "--bg",
            "SD_GRID": "--bg-grid",
            "SD_SCAN": "--bg-scan",
            "SD_PANEL": "--surface",
            "SD_LINE": "--line",
            "SD_LINE_HI": "--line-strong",
            "SD_TEXT": "--text",
            "SD_MUTED": "--text-muted",
            "SD_ACCENT": "--accent",
            "SD_OK": "--ok",
            "SD_DANGER": "--danger",
        }
        for theme_id in THEME_NAMES:
            with self.subTest(theme=theme_id):
                theme = THEMES[theme_id]
                for sdl_key, web_token in shared.items():
                    self.assertEqual(theme.sdl[sdl_key], _hex_to_rgb(theme.web[web_token]))

    def test_get_theme_returns_registered_theme_or_default(self):
        for theme_id in THEME_NAMES:
            self.assertIs(get_theme(theme_id), THEMES[theme_id])
        self.assertIs(get_theme(None), THEMES[DEFAULT_THEME])
        self.assertIs(get_theme("does_not_exist"), THEMES[DEFAULT_THEME])
        self.assertIs(get_theme(""), THEMES[DEFAULT_THEME])
        self.assertIs(get_theme("MATRIX"), THEMES[DEFAULT_THEME])

    def test_qr_constants_are_fixed_and_not_theme_values(self):
        self.assertEqual(themes.QR_LIGHT, (255, 255, 255))
        self.assertEqual(themes.QR_DARK, (0, 0, 0))
        for theme_id in THEME_NAMES:
            theme = THEMES[theme_id]
            self.assertNotIn("QR_LIGHT", theme.sdl)
            self.assertNotIn("QR_DARK", theme.sdl)
            self.assertNotIn(themes.QR_LIGHT, theme.sdl.values())
            self.assertNotIn(themes.QR_DARK, theme.sdl.values())


class ThemeCssTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css = CSS_PATH.read_text(encoding="utf-8")
        cls.blocks, cls.outside = _parse_css(cls.css)

    def test_blocks_are_theme_blocks_only(self):
        selectors = [selector for selector, _ in self.blocks]
        expected = [':root, [data-theme="cyberpunk"]'] + [
            f'[data-theme="{theme_id}"]' for theme_id in EXPECTED_THEME_NAMES[1:]
        ]
        self.assertEqual(selectors, expected)
        self.assertEqual(self.outside.strip(), "")
        self.assertIsNone(re.search(r"#[0-9A-Fa-f]{3,8}\b", self.outside))
        self.assertNotIn("@import", self.css)
        self.assertNotIn("url(", self.css)

    def test_css_tokens_match_python_registry(self):
        for (selector, declarations), theme_id in zip(self.blocks, THEME_NAMES):
            with self.subTest(selector=selector):
                self.assertEqual(tuple(declarations), WEB_TOKEN_NAMES)
                self.assertEqual(declarations, THEMES[theme_id].web)

    def test_root_block_defines_default_cyberpunk_tokens(self):
        selector, declarations = self.blocks[0]
        self.assertIn(":root", selector)
        self.assertEqual(declarations, THEMES[DEFAULT_THEME].web)


class ThemeContrastTests(unittest.TestCase):
    def _ratio(self, theme, foreground, background):
        return _contrast(theme.web[foreground], theme.web[background])

    def test_text_and_boundary_contrast_on_all_surfaces(self):
        surfaces = ("--bg", "--surface", "--surface-raised")
        minimums = {
            "--text": 4.5,
            "--text-muted": 4.5,
            "--text-faint": 3.0,
            "--line-strong": 3.0,
            "--focus-ring": 3.0,
        }
        for theme_id in THEME_NAMES:
            theme = THEMES[theme_id]
            for token, minimum in minimums.items():
                for surface in surfaces:
                    with self.subTest(theme=theme_id, token=token, surface=surface):
                        ratio = self._ratio(theme, token, surface)
                        self.assertGreaterEqual(ratio, minimum)

    def test_on_accent_ink_contrast_on_all_fills(self):
        fills = ("--accent", "--accent-2", "--accent-3", "--accent-4", "--accent-strong", "--ok", "--warn", "--danger", "--info")
        for theme_id in THEME_NAMES:
            theme = THEMES[theme_id]
            for fill in fills:
                with self.subTest(theme=theme_id, fill=fill):
                    ratio = self._ratio(theme, "--on-accent", fill)
                    self.assertGreaterEqual(ratio, 4.5)

    def test_state_text_on_own_surface_and_muted_on_state_surfaces(self):
        state_pairs = (
            ("--ok", "--ok-surface"),
            ("--warn", "--warn-surface"),
            ("--danger", "--danger-surface"),
            ("--info", "--info-surface"),
        )
        for theme_id in THEME_NAMES:
            theme = THEMES[theme_id]
            for foreground, surface in state_pairs:
                with self.subTest(theme=theme_id, foreground=foreground, surface=surface):
                    self.assertGreaterEqual(self._ratio(theme, foreground, surface), 4.5)
            for _, surface in state_pairs:
                with self.subTest(theme=theme_id, token="--text-muted", surface=surface):
                    self.assertGreaterEqual(self._ratio(theme, "--text-muted", surface), 4.5)

    def test_selection_keeps_text_and_accent_contrast(self):
        for theme_id in THEME_NAMES:
            theme = THEMES[theme_id]
            with self.subTest(theme=theme_id):
                self.assertGreaterEqual(self._ratio(theme, "--text", "--selection"), 4.5)
                self.assertGreaterEqual(self._ratio(theme, "--accent", "--selection"), 4.5)

    def test_sdl_screen_contrast_and_qr_card_polarity(self):
        for theme_id in THEME_NAMES:
            sdl = THEMES[theme_id].sdl
            with self.subTest(theme=theme_id):
                self.assertGreaterEqual(_contrast(sdl["SD_TEXT"], sdl["SD_BG"]), 4.5)
                self.assertGreaterEqual(_contrast(sdl["SD_MUTED"], sdl["SD_BG"]), 4.5)
                self.assertGreaterEqual(_contrast(sdl["SD_ACCENT2"], sdl["SD_DEEP"]), 4.5)
                self.assertGreaterEqual(_contrast(sdl["SD_ACCENT"], sdl["SD_DEEP"]), 4.5)
                self.assertGreaterEqual(_contrast(sdl["SD_PIN"], sdl["SD_DEEP"]), 4.5)
                self.assertGreaterEqual(_contrast(sdl["SD_LINE_HI"], sdl["SD_BG"]), 3.0)
                self.assertGreaterEqual(_contrast(sdl["SD_LINE_HI"], sdl["SD_DEEP"]), 3.0)
                self.assertGreaterEqual(
                    _contrast(themes.QR_DARK, themes.QR_LIGHT), 21.0
                )


if __name__ == "__main__":
    unittest.main()
