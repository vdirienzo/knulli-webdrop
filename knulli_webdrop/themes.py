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

# Exact values from themes-visual.md §3.2, in THEME_NAMES order.
_WEB_VALUES = {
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

# Exact values from themes-visual.md §3.3, in THEME_NAMES order.
_SDL_VALUES = {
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
