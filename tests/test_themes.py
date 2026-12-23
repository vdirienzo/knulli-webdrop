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

# Exact values from themes.py (roms-dashboard palettes), in THEME_NAMES order.
WEB_ROWS = {
    '--bg': ('#05060F', '#000804', '#0C0700', '#100620', '#0F1C0F', '#121212'),
    '--bg-grid': ('#0C142A', '#03160B', '#241502', '#281048', '#1B301B', '#162224'),
    '--bg-scan': ('#03040A', '#000503', '#080400', '#0A0316', '#0A140A', '#0C1214'),
    '--surface': ('#0A1024', '#031209', '#1A0F02', '#1E0C3A', '#182C18', '#162224'),
    '--surface-raised': ('#121C3A', '#072010', '#2E1B04', '#301458', '#244024', '#36441C'),
    '--surface-deep': ('#060A18', '#010B05', '#100901', '#140828', '#122212', '#0E1618'),
    '--backdrop': ('rgba(5, 6, 15, 0.82)', 'rgba(0, 8, 4, 0.82)', 'rgba(12, 7, 0, 0.82)', 'rgba(16, 6, 32, 0.82)', 'rgba(15, 28, 15, 0.82)', 'rgba(18, 18, 18, 0.82)'),
    '--line': ('#20335E', '#104824', '#643C08', '#6028A0', '#3A623A', '#28383C'),
    '--line-strong': ('#506DA4', '#2B7B46', '#9C600E', '#9646DC', '#699469', '#4E97D1'),
    '--text': ('#E8F8FF', '#C8FFD6', '#FFD68C', '#FAECFF', '#E0F0B0', '#F4F7F7'),
    '--text-muted': ('#849EC8', '#68BE80', '#D6963C', '#BE96E6', '#9CB46E', '#9EB0B4'),
    '--text-faint': ('#5C7099', '#387C4A', '#926429', '#8360B2', '#7A9062', '#829195'),
    '--on-accent': ('#05060F', '#00140A', '#1A0E00', '#120622', '#0C160C', '#0A131C'),
    '--accent': ('#00F5FF', '#00FF66', '#FFB020', '#00F0FF', '#B8D078', '#4E97D1'),
    '--accent-2': ('#FF2BD6', '#78FFA0', '#FF8C14', '#FF3CAC', '#8CA858', '#CACA6E'),
    '--accent-3': ('#966EFF', '#3CDC78', '#E6780A', '#AA6EFF', '#708C46', '#7EAAD2'),
    '--accent-4': ('#C6FF3D', '#BEFF5A', '#FFD25A', '#FFBE3C', '#E0F0B0', '#AAB856'),
    '--accent-strong': ('#2EF7FF', '#2EFF82', '#FFBE48', '#2EF3FF', '#C5D890', '#6EAAD9'),
    '--focus-ring': ('#FFFFFF', '#F2FFF5', '#FFF6E0', '#FFFFFF', '#F4FFCC', '#FFFFFF'),
    '--selection': ('#083547', '#033C1A', '#3F2A03', '#19305A', '#314527', '#1C2731'),
    '--ok': ('#39FF88', '#00E650', '#FFE082', '#50FFC8', '#A8C468', '#8CCB7A'),
    '--warn': ('#FFB020', '#DCFF78', '#FFC440', '#FF8C3C', '#C8DC8C', '#D6B45A'),
    '--danger': ('#FF3B6B', '#FF6060', '#FF6040', '#FF5078', '#D37B6B', '#E06C75'),
    '--info': ('#00F5FF', '#00FF66', '#FFB020', '#00F0FF', '#B8D078', '#4E97D1'),
    '--ok-surface': ('#0D2E22', '#002C10', '#332A15', '#1A2E3B', '#27371D', '#263023'),
    '--warn-surface': ('#2D2112', '#233017', '#33250A', '#361B24', '#2D3B23', '#312C1E'),
    '--danger-surface': ('#2D0E1E', '#291613', '#33150A', '#36122E', '#2E2B1E', '#332022'),
    '--info-surface': ('#042C35', '#003014', '#332205', '#0D2B44', '#2A3920', '#1C2731'),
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

SDL_ROWS = {
    'SD_BG': ('#05060F', '#000804', '#0C0700', '#100620', '#0F1C0F', '#121212'),
    'SD_GRID': ('#0C142A', '#03160B', '#241502', '#281048', '#1B301B', '#162224'),
    'SD_SCAN': ('#03040A', '#000503', '#080400', '#0A0316', '#0A140A', '#0C1214'),
    'SD_PANEL': ('#0A1024', '#031209', '#1A0F02', '#1E0C3A', '#182C18', '#162224'),
    'SD_DEEP': ('#060A18', '#010B05', '#100901', '#140828', '#122212', '#0E1618'),
    'SD_LINE': ('#20335E', '#104824', '#643C08', '#6028A0', '#3A623A', '#28383C'),
    'SD_LINE_HI': ('#506DA4', '#2B7B46', '#9C600E', '#9646DC', '#699469', '#4E97D1'),
    'SD_TEXT': ('#E8F8FF', '#C8FFD6', '#FFD68C', '#FAECFF', '#E0F0B0', '#F4F7F7'),
    'SD_MUTED': ('#849EC8', '#68BE80', '#D6963C', '#BE96E6', '#9CB46E', '#9EB0B4'),
    'SD_ACCENT': ('#00F5FF', '#00FF66', '#FFB020', '#00F0FF', '#B8D078', '#4E97D1'),
    'SD_ACCENT2': ('#FF2BD6', '#78FFA0', '#FF8C14', '#FF3CAC', '#8CA858', '#CACA6E'),
    'SD_PIN': ('#C6FF3D', '#BEFF5A', '#FFD25A', '#FFBE3C', '#E0F0B0', '#AAB856'),
    'SD_OK': ('#39FF88', '#00E650', '#FFE082', '#50FFC8', '#A8C468', '#8CCB7A'),
    'SD_WARN': ('#FFB020', '#DCFF78', '#FFC440', '#FF8C3C', '#C8DC8C', '#D6B45A'),
    'SD_DANGER': ('#FF3B6B', '#FF6060', '#FF6040', '#FF5078', '#D37B6B', '#E06C75'),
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
