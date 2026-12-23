"""Shared colour theme registry for the web UI and the SDL QR screen.

The web tokens in ``Theme.web`` mirror ``web/themes.css`` token for token
(checked by ``tests/test_themes.py``). The SDL palette in ``Theme.sdl`` is
used by the QR screen; ``QR_LIGHT`` and ``QR_DARK`` are fixed constants and
never vary with the theme.
"""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_THEME = "cyberpunk"

THEME_NAMES = (
    "cyberpunk",
    "matrix",
    "amber_crt",
    "synthwave",
    "game_boy",
    "knulli",
)

THEME_LABELS = {
    "cyberpunk": "Cyberpunk",
    "matrix": "Matrix",
    "amber_crt": "Amber CRT",
    "synthwave": "Synthwave",
    "game_boy": "Game Boy",
    "knulli": "Knulli",
}

WEB_TOKENS = (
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

QR_LIGHT = (255, 255, 255)
QR_DARK = (0, 0, 0)

# Palettes taken from roms-dashboard (themes.py) and mapped to the web tokens,
# with small accessibility lifts for line-strong/text-faint and derived state tokens.
_WEB_VALUES = {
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

# SDL palette derived from the same roms-dashboard palettes (fixed QR constants
# are separate and never themed).
_SDL_VALUES = {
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


@dataclass(frozen=True)
class Theme:
    id: str
    label: str
    web: dict[str, str]
    sdl: dict[str, tuple[int, int, int]]


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[index : index + 2], 16) for index in (0, 2, 4))


def _build_theme(index: int, theme_id: str) -> Theme:
    return Theme(
        id=theme_id,
        label=THEME_LABELS[theme_id],
        web={token: _WEB_VALUES[token][index] for token in WEB_TOKENS},
        sdl={key: _hex_to_rgb(_SDL_VALUES[key][index]) for key in SDL_KEYS},
    )


THEMES = {
    theme_id: _build_theme(index, theme_id)
    for index, theme_id in enumerate(THEME_NAMES)
}


def get_theme(theme_id: str | None) -> Theme:
    """Return the registered theme, falling back to the default for unknown ids."""
    if theme_id is None:
        return THEMES[DEFAULT_THEME]
    return THEMES.get(theme_id, THEMES[DEFAULT_THEME])
