"""Full-screen SDL2 QR screen for KNULLI WebDrop.

Renders a pure black-on-white QR card with a fixed 4-module quiet zone,
surrounded by the active theme palette, localized footer and optional PIN
plate.  The SDL2 binding is ctypes-only and no external packages are used.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import ipaddress
import socket
import urllib.request

from . import i18n, themes

try:
    from . import qr
except ImportError:  # pragma: no cover - qr ships with the app
    qr = None  # type: ignore[assignment]

TITLE = "KNULLI WebDrop"
DEFAULT_PORT = 8080
DEFAULT_ES_API = "http://127.0.0.1:1234"

CARD = themes.QR_LIGHT
QR_LIGHT = themes.QR_LIGHT
QR_DARK = themes.QR_DARK
QUIET_ZONE = 4

# 5x7 bitmap font: uppercase ASCII, digits, space and basic punctuation.
_FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00010", "00100", "01000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "10000", "11110", "00001", "00001", "11110"),
    "6": ("01110", "10000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00001", "01110"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ";": ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00001", "00010", "00100", "00000", "00100"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "_": ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "=": ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    "[": ("11110", "10000", "10000", "10000", "10000", "10000", "11110"),
    "]": ("01111", "00001", "00001", "00001", "00001", "00001", "01111"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
}

# Composed Latin glyphs: 3 head rows (accent A, accent B, blank) plus the
# 7 base rows.  Their base rows line up with the ASCII baseline; the head
# extends three glyph rows above it.  Ç adds one tail row below the baseline.
_ACCENT_HEAD = ("00110", "01100", "00000")
_GRAVE_HEAD = ("01100", "00110", "00000")
_CIRCUMFLEX_HEAD = ("00100", "01010", "00000")
_DIAERESIS_HEAD = ("00000", "01010", "00000")
_TILDE_HEAD = ("01101", "10010", "00000")
for _char, _base in (
    ("Á", "A"),
    ("É", "E"),
    ("Í", "I"),
    ("Ó", "O"),
    ("Ú", "U"),
):
    _FONT[_char] = _ACCENT_HEAD + _FONT[_base]
for _char, _base in (
    ("À", "A"),
    ("È", "E"),
    ("Ì", "I"),
    ("Ò", "O"),
    ("Ù", "U"),
):
    _FONT[_char] = _GRAVE_HEAD + _FONT[_base]
for _char, _base in (
    ("Â", "A"),
    ("Ê", "E"),
    ("Î", "I"),
    ("Ô", "O"),
    ("Û", "U"),
):
    _FONT[_char] = _CIRCUMFLEX_HEAD + _FONT[_base]
for _char, _base in (
    ("Ä", "A"),
    ("Ë", "E"),
    ("Ï", "I"),
    ("Ö", "O"),
    ("Ü", "U"),
):
    _FONT[_char] = _DIAERESIS_HEAD + _FONT[_base]
for _char, _base in (
    ("Ã", "A"),
    ("Ñ", "N"),
    ("Õ", "O"),
):
    _FONT[_char] = _TILDE_HEAD + _FONT[_base]
_FONT["Ç"] = _FONT["C"] + ("00110",)
_GLYPH_HEAD = {"Ç": 0}
_FONT["¿"] = ("00100", "00000", "00100", "01000", "10000", "10001", "01110")
_FONT["¡"] = ("00100", "00000", "00100", "00100", "00100", "00100", "00100")
FONT = _FONT


def build_url(host: str, port: int, pin: str | None = None) -> str:
    """Return the address a phone browser opens; PIN is optional."""
    if ":" in host and not (host.startswith("[") and host.endswith("]")):
        host = f"[{host}]"
    url = f"http://{host}:{port}/"
    if pin:
        url += f"?pin={pin}"
    return url


def lan_ip() -> str | None:
    """Return a usable non-loopback IPv4 address, or None when unavailable."""
    address = None
    sock = None
    try:
        # Connecting a UDP socket sends nothing: it only picks the route.
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        address = sock.getsockname()[0]
    except (OSError, IndexError, TypeError, ValueError):
        address = None
    finally:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
    if not isinstance(address, str) or not address:
        return None
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return None
    if parsed.is_loopback or parsed.is_unspecified:
        return None
    return address


def missing_glyphs(text: str) -> list[str]:
    """Return the characters of ``text`` missing from the bitmap font."""
    missing: list[str] = []
    seen: set[str] = set()
    for char in str(text).upper():
        if char in ("\n", "\r"):
            continue
        if char not in _FONT and char not in seen:
            seen.add(char)
            missing.append(char)
    return missing


def post_message(es_api: str, text: str) -> bool:
    """Send the text to the EmulationStation message box; never raises."""
    try:
        request = urllib.request.Request(
            f"{es_api.rstrip('/')}/messagebox",
            data=text.encode("utf-8"),
            headers={"Content-Type": "text/plain"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=3) as response:
            response.read()
        return True
    except Exception:
        return False


def _fill_rect(buffer, width, height, x, y, w, h, color):
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(width, x + w)
    y1 = min(height, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    row = bytes(color) * (x1 - x0)
    stride = width * 3
    for py in range(y0, y1):
        start = py * stride + x0 * 3
        buffer[start : start + len(row)] = row


def _text_width(text: str, scale: int) -> int:
    if not text:
        return 0
    return (len(text) * 6 - 1) * scale


def _draw_text(buffer, width, height, text, x, y, scale, color):
    upper = text.upper()
    for char in upper:
        if char not in _FONT:
            raise ValueError(f"missing glyph: {char!r}")
    cursor = x
    for char in upper:
        glyph = _FONT[char]
        head = _GLYPH_HEAD.get(char, len(glyph) - 7)
        for gy, row in enumerate(glyph):
            draw_y = y + (gy - head) * scale
            for gx, bit in enumerate(row):
                if bit == "1":
                    _fill_rect(
                        buffer,
                        width,
                        height,
                        cursor + gx * scale,
                        draw_y,
                        scale,
                        scale,
                        color,
                    )
        cursor += 6 * scale


def _mix(a, b, amount):
    return tuple(int(a[index] * (1.0 - amount) + b[index] * amount) for index in range(3))


def _fill_chamfer(
    buffer, width, height, x, y, w, h, cut, border_color, fill_color
):
    """Draw a chamfered rectangle with a 1 px border and optional fill."""
    if w <= 0 or h <= 0:
        return
    cut = max(0, min(cut, w // 2, h // 2))
    for i in range(h):
        inset = cut - min(i, h - 1 - i) if cut > 0 else 0
        inset = max(0, inset)
        _fill_rect(
            buffer, width, height, x + inset, y + i, w - 2 * inset, 1, border_color
        )
    if fill_color is None or w < 3 or h < 3:
        return
    for i in range(1, h - 1):
        inset = cut - 1 - min(i - 1, h - 2 - i)
        inset = max(0, inset)
        _fill_rect(
            buffer,
            width,
            height,
            x + 1 + inset,
            y + i,
            w - 2 - 2 * inset,
            1,
            fill_color,
        )


def _scaled(value, scale):
    return int(round(value * scale))


def _thickness(value, scale):
    return max(1, int(round(value * scale)))


def _draw_background(buffer, width, height, scale, sdl):
    _fill_rect(buffer, width, height, 0, 0, width, height, sdl["SD_BG"])
    grid_step = max(2, _scaled(40, scale))
    grid_thick = _thickness(1, scale)
    for gx in range(0, width, grid_step):
        _fill_rect(buffer, width, height, gx, 0, grid_thick, height, sdl["SD_GRID"])
    for gy in range(0, height, grid_step):
        _fill_rect(buffer, width, height, 0, gy, width, grid_thick, sdl["SD_GRID"])
    scan_start = _scaled(2, scale)
    scan_step = max(1, _scaled(4, scale))
    scan_thick = _thickness(1, scale)
    for sy in range(scan_start, height, scan_step):
        _fill_rect(
            buffer, width, height, 0, sy, width, scan_thick, sdl["SD_SCAN"]
        )
    if width >= 64 and height >= 64:
        top_rows = max(1, _scaled(120, scale))
        bottom_rows = max(1, _scaled(140, scale))
        top_color = _mix(sdl["SD_BG"], sdl["SD_ACCENT2"], 0.07)
        bottom_color = _mix(sdl["SD_BG"], sdl["SD_ACCENT"], 0.06)
        for i in range(top_rows):
            span = (i * 3) // 2
            if span > 0:
                _fill_rect(buffer, width, height, width - span, i, span, 1, top_color)
        for i in range(bottom_rows):
            span = (i * 3) // 2
            if span > 0:
                _fill_rect(
                    buffer,
                    width,
                    height,
                    0,
                    height - bottom_rows + i,
                    span,
                    1,
                    bottom_color,
                )


def _draw_header(buffer, width, height, scale, theme, locale):
    sdl = theme.sdl
    accent = sdl["SD_ACCENT"]
    accent2 = sdl["SD_ACCENT2"]
    text_color = sdl["SD_TEXT"]
    deep = sdl["SD_DEEP"]
    line = sdl["SD_LINE"]
    bg = sdl["SD_BG"]

    # Slash mark: three slanted strokes, 20 px tall at 640x480.
    mark_width = _thickness(2, scale)
    mark_thick = _thickness(1, scale)
    for yy in range(8, 28):
        for x0, color in ((16, accent), (22, accent2), (28, accent)):
            xx = x0 + int((28 - yy) * 0.62)
            _fill_rect(
                buffer,
                width,
                height,
                _scaled(xx, scale),
                _scaled(yy, scale),
                mark_width,
                mark_thick,
                color,
            )

    # Wordmark: KNULLI // WEBDROP, scale 3 at 640x480, starting x=44, y=8.
    wordmark_scale = max(1, int(round(3 * scale)))
    wordmark_x = _scaled(44, scale)
    wordmark_y = _scaled(8, scale)
    cursor = wordmark_x
    for part, color in (
        ("KNULLI", text_color),
        (" // ", accent),
        ("WEBDROP", text_color),
    ):
        _draw_text(
            buffer,
            width,
            height,
            part,
            cursor,
            wordmark_y,
            wordmark_scale,
            color,
        )
        cursor += len(part) * 6 * wordmark_scale
    wordmark_right = wordmark_x + _text_width(
        "KNULLI // WEBDROP", wordmark_scale
    )

    # Right-aligned chips: theme chip at the right edge, language chip left.
    chip_scale = max(1, int(round(2 * scale)))
    chip_pad = max(1, _scaled(6, scale))
    chip_top = _scaled(8, scale)
    chip_bottom = _scaled(28, scale)
    chip_h = max(1, chip_bottom - chip_top)
    chip_cut = max(1, _scaled(4, scale))
    theme_label = theme.label.upper()
    language_label = locale.upper()

    def chip_width(label):
        return _text_width(label, chip_scale) + 2 * chip_pad

    theme_w = chip_width(theme_label)
    lang_w = chip_width(language_label)
    chip_right = _scaled(624, scale)
    gap = max(1, _scaled(6, scale))
    theme_x = chip_right - theme_w
    lang_x = theme_x - gap - lang_w
    clearance = max(1, _scaled(8, scale))
    draw_theme = len(theme_label) <= 11 and lang_x >= wordmark_right + clearance
    if not draw_theme:
        lang_x = chip_right - lang_w

    def draw_chip(cx, label, color):
        border = _mix(bg, color, 0.6)
        _fill_chamfer(
            buffer,
            width,
            height,
            cx,
            chip_top,
            chip_width(label),
            chip_h,
            chip_cut,
            border,
            deep,
        )
        _draw_text(
            buffer,
            width,
            height,
            label,
            cx + chip_pad,
            _scaled(11, scale),
            chip_scale,
            color,
        )

    if draw_theme:
        draw_chip(theme_x, theme_label, accent)
    draw_chip(lang_x, language_label, accent2)

    # Header rule y=36: 1 px SD_LINE with two accent segments at the left.
    rule_y = _scaled(36, scale)
    rule_thick = _thickness(1, scale)
    _fill_rect(buffer, width, height, 0, rule_y, width, rule_thick, line)
    _fill_rect(
        buffer,
        width,
        height,
        0,
        rule_y,
        max(1, _scaled(96, scale)),
        rule_thick,
        accent,
    )
    _fill_rect(
        buffer,
        width,
        height,
        _scaled(96, scale),
        rule_y,
        max(1, _scaled(8, scale)),
        rule_thick,
        accent2,
    )


def _draw_rule(buffer, width, height, scale, sdl, y, accent_color, accent_width):
    rule_y = _scaled(y, scale)
    rule_thick = _thickness(1, scale)
    _fill_rect(buffer, width, height, 0, rule_y, width, rule_thick, sdl["SD_LINE"])
    _fill_rect(
        buffer,
        width,
        height,
        0,
        rule_y,
        max(1, _scaled(accent_width, scale)),
        rule_thick,
        accent_color,
    )


def _group_pin(pin) -> str:
    text = str(pin)
    if len(text) == 6 and text.isdigit():
        return f"{text[:3]} {text[3:]}"
    return text


def _draw_pin_plate(buffer, width, height, scale, sdl, pin):
    pad = _scaled(16, scale)
    gap = _scaled(14, scale)
    label_scale = max(1, int(round(2 * scale)))
    digits_scale = max(2, int(round(4 * scale)))
    label = "PIN"
    digits = _group_pin(pin)
    label_width = _text_width(label, label_scale)
    digits_width = _text_width(digits, digits_scale)
    plate_w = pad + label_width + gap + digits_width + pad
    plate_h = max(1, _scaled(36, scale))
    plate_x = (width - plate_w) // 2
    plate_y = _scaled(380, scale)
    cut = max(1, _scaled(6, scale))
    _fill_chamfer(
        buffer,
        width,
        height,
        plate_x,
        plate_y,
        plate_w,
        plate_h,
        cut,
        sdl["SD_LINE_HI"],
        sdl["SD_DEEP"],
    )
    _fill_rect(
        buffer,
        width,
        height,
        plate_x + _scaled(6, scale),
        plate_y,
        max(1, _scaled(48, scale)),
        max(1, _scaled(2, scale)),
        sdl["SD_ACCENT"],
    )
    _draw_text(
        buffer,
        width,
        height,
        label,
        plate_x + pad,
        _scaled(391, scale),
        label_scale,
        sdl["SD_MUTED"],
    )
    _draw_text(
        buffer,
        width,
        height,
        digits,
        plate_x + pad + label_width + gap,
        _scaled(388, scale),
        digits_scale,
        sdl["SD_PIN"],
    )


def _draw_footer_lines(buffer, width, height, scale, sdl, lines, first_y):
    footer_scale = max(1, int(round(2 * scale)))
    pitch = 11 * footer_scale
    for index, line in enumerate(lines):
        line_y = _scaled(first_y, scale) + index * pitch
        line_x = max(0, (width - _text_width(line, footer_scale)) // 2)
        _draw_text(
            buffer,
            width,
            height,
            line,
            line_x,
            line_y,
            footer_scale,
            sdl["SD_MUTED"],
        )


def _footer_url_layout(url, width, height):
    """Return ``(text, scale, x, y, text_width)`` for the footer URL line.

    Scale 2 is preferred; long URLs fall back to scale 1 so the complete URL
    stays centered with side margins.  Text is uppercased by the bitmap font.
    """
    width = max(1, int(width))
    height = max(1, int(height))
    scale = min(width / 640.0, height / 480.0)
    text = str(url).upper()
    footer_scale = max(1, int(round(2 * scale)))
    margin = max(1, _scaled(10, scale))
    if footer_scale > 1 and _text_width(text, footer_scale) > width - 2 * margin:
        footer_scale = 1
    if footer_scale == 1 and _text_width(text, 1) > width - 2 * margin:
        margin = 1 if _text_width(text, 1) <= width - 2 else 0
    text_width = _text_width(text, footer_scale)
    x = max(0, (width - text_width) // 2)
    y = _scaled(434, scale)
    return text, footer_scale, x, y, text_width


def _wrap_text(text: str, max_width: int, scale: int) -> list[str]:
    lines: list[str] = []
    paragraphs = str(text).splitlines()
    if not paragraphs:
        return []
    for paragraph in paragraphs:
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = ""
        for word in words:
            candidate = word if not current else f"{current} {word}"
            if _text_width(candidate, scale) <= max_width:
                current = candidate
                continue
            if current:
                lines.append(current)
                current = ""
            while _text_width(word, scale) > max_width:
                take = len(word)
                while take > 1 and _text_width(word[:take], scale) > max_width:
                    take -= 1
                lines.append(word[:take])
                word = word[take:]
            current = word
        if current:
            lines.append(current)
    return lines


def render_canvas(
    matrix,
    *,
    theme_id: str = "cyberpunk",
    language: str = "es",
    pin: str | None = None,
    url: str | None = None,
    width: int = 640,
    height: int = 480,
) -> bytearray:
    """Draw the themed QR screen into a 24-bit RGB buffer.

    When ``url`` is provided it is rendered uppercased in footer line 1 at
    y=434, replacing the localized scan hint; footer line 2 still shows the
    localized back instruction at y=456.
    """
    width = max(1, int(width))
    height = max(1, int(height))
    scale = min(width / 640.0, height / 480.0)
    theme = themes.get_theme(theme_id)
    sdl = theme.sdl
    locale = i18n.normalize_locale(language) or i18n.DEFAULT_LOCALE
    buffer = bytearray(bytes(sdl["SD_BG"]) * (width * height))

    _draw_background(buffer, width, height, scale, sdl)
    _draw_header(buffer, width, height, scale, theme, locale)

    _draw_rule(buffer, width, height, scale, sdl, 424, sdl["SD_ACCENT2"], 64)
    if url is not None:
        text, url_scale, x, y, _ = _footer_url_layout(url, width, height)
        _draw_text(
            buffer,
            width,
            height,
            text,
            x,
            y,
            url_scale,
            sdl["SD_MUTED"],
        )
        back_line = i18n.translate(locale, "qr.footer.back")
        footer_scale = max(1, int(round(2 * scale)))
        back_x = max(0, (width - _text_width(back_line, footer_scale)) // 2)
        _draw_text(
            buffer,
            width,
            height,
            back_line,
            back_x,
            _scaled(456, scale),
            footer_scale,
            sdl["SD_MUTED"],
        )
    else:
        line1_key = "qr.footer.scan_or_pin" if pin else "qr.footer.scan"
        footer_lines = (
            i18n.translate(locale, line1_key),
            i18n.translate(locale, "qr.footer.back"),
        )
        _draw_footer_lines(buffer, width, height, scale, sdl, footer_lines, 434)

    if pin:
        _draw_pin_plate(buffer, width, height, scale, sdl, pin)

    rows = len(matrix) if matrix else 0
    cols = max((len(row) for row in matrix), default=0)
    if rows and cols:
        n = max(rows, cols)
        total = n + 2 * QUIET_ZONE
        band_top = _scaled(46, scale)
        band_bottom = _scaled(372 if pin else 416, scale)
        band = max(1, band_bottom - band_top)
        module = max(1, band // total)
        card = total * module
        card_x = (width - card) // 2
        card_y = band_top + (band - card) // 2
        _fill_rect(
            buffer, width, height, card_x, card_y, card, card, QR_LIGHT
        )
        qr_x = card_x + QUIET_ZONE * module
        qr_y = card_y + QUIET_ZONE * module
        for row_index, row in enumerate(matrix):
            for col_index, dark in enumerate(row):
                if dark:
                    _fill_rect(
                        buffer,
                        width,
                        height,
                        qr_x + col_index * module,
                        qr_y + row_index * module,
                        module,
                        module,
                        QR_DARK,
                    )
    return buffer


def render_message_canvas(
    title: str,
    body: str,
    *,
    theme_id: str = "cyberpunk",
    language: str = "es",
    width: int = 640,
    height: int = 480,
) -> bytearray:
    """Draw a localized state/error screen with a wrapped body and back line."""
    width = max(1, int(width))
    height = max(1, int(height))
    scale = min(width / 640.0, height / 480.0)
    theme = themes.get_theme(theme_id)
    sdl = theme.sdl
    locale = i18n.normalize_locale(language) or i18n.DEFAULT_LOCALE
    for text in (str(title), str(body)):
        missing = missing_glyphs(text)
        if missing:
            raise ValueError(f"missing glyph: {missing[0]!r}")
    buffer = bytearray(bytes(sdl["SD_BG"]) * (width * height))

    _draw_background(buffer, width, height, scale, sdl)
    _draw_header(buffer, width, height, scale, theme, locale)

    panel_x = _scaled(48, scale)
    panel_top = _scaled(56, scale)
    panel_bottom = _scaled(408, scale)
    panel_w = max(1, _scaled(544, scale))
    panel_h = max(1, panel_bottom - panel_top)
    cut = max(1, _scaled(12, scale))
    accent = sdl["SD_WARN"]
    _fill_chamfer(
        buffer,
        width,
        height,
        panel_x,
        panel_top,
        panel_w,
        panel_h,
        cut,
        sdl["SD_LINE_HI"],
        sdl["SD_PANEL"],
    )
    rail_w = max(1, _scaled(4, scale))
    _fill_rect(
        buffer,
        width,
        height,
        panel_x + 1,
        panel_top + cut,
        rail_w,
        max(1, panel_h - 2 * cut),
        accent,
    )
    _fill_rect(
        buffer,
        width,
        height,
        panel_x + _scaled(12, scale),
        panel_top,
        max(1, _scaled(48, scale)),
        max(1, _scaled(2, scale)),
        accent,
    )

    text_scale = max(1, int(round(2 * scale)))
    line_pitch = 11 * text_scale
    inner_pad_x = _scaled(24, scale)
    text_x = panel_x + inner_pad_x
    max_text_w = max(1, panel_w - 2 * inner_pad_x)
    pad_y = _scaled(24, scale)
    heading_lines = _wrap_text(title, max_text_w, text_scale)
    body_lines = _wrap_text(body, max_text_w, text_scale)
    text_bottom = panel_top + panel_h - pad_y

    y = panel_top + pad_y
    for line in heading_lines:
        if y + 7 * text_scale > text_bottom:
            break
        _draw_text(
            buffer, width, height, line, text_x, y, text_scale, accent
        )
        y += line_pitch
    y += _scaled(8, scale)
    for line in body_lines:
        if y + 7 * text_scale > text_bottom:
            break
        _draw_text(
            buffer, width, height, line, text_x, y, text_scale, sdl["SD_MUTED"]
        )
        y += line_pitch

    _draw_rule(buffer, width, height, scale, sdl, 424, sdl["SD_ACCENT2"], 64)
    _draw_footer_lines(
        buffer,
        width,
        height,
        scale,
        sdl,
        (i18n.translate(locale, "qr.footer.back"),),
        454,
    )
    return buffer


# --- SDL2 binding (ctypes, no external packages) ---------------------------

SDL_INIT_VIDEO = 0x00000020
SDL_INIT_JOYSTICK = 0x00000200
SDL_INIT_GAMECONTROLLER = 0x00002000

SDL_WINDOW_FULLSCREEN = 0x00000001
SDL_WINDOW_SHOWN = 0x00000004
SDL_WINDOW_FULLSCREEN_DESKTOP = 0x00001001
SDL_WINDOWPOS_UNDEFINED = 0x1FFF0000

SDL_QUIT = 0x100
SDL_KEYDOWN = 0x300
SDL_MOUSEBUTTONDOWN = 0x401
SDL_JOYBUTTONDOWN = 0x603
SDL_JOYDEVICEADDED = 0x605
SDL_CONTROLLERBUTTONDOWN = 0x651
SDL_CONTROLLERDEVICEADDED = 0x653


class _SDL_Keysym(ctypes.Structure):
    _fields_ = [
        ("scancode", ctypes.c_int),
        ("sym", ctypes.c_int),
        ("mod", ctypes.c_uint16),
        ("unused", ctypes.c_uint32),
    ]


class _SDL_KeyboardEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("timestamp", ctypes.c_uint32),
        ("windowID", ctypes.c_uint32),
        ("state", ctypes.c_uint8),
        ("repeat", ctypes.c_uint8),
        ("padding2", ctypes.c_uint8),
        ("padding3", ctypes.c_uint8),
        ("keysym", _SDL_Keysym),
    ]


class _SDL_DeviceEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("timestamp", ctypes.c_uint32),
        ("which", ctypes.c_int32),
    ]


class _SDL_Event(ctypes.Union):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("key", _SDL_KeyboardEvent),
        ("cdevice", _SDL_DeviceEvent),
        ("padding", ctypes.c_uint8 * 64),
    ]


_LIB = None


def _configure(lib) -> None:
    lib.SDL_Init.argtypes = [ctypes.c_uint32]
    lib.SDL_Init.restype = ctypes.c_int
    lib.SDL_Quit.argtypes = []
    lib.SDL_Quit.restype = None
    lib.SDL_CreateWindow.argtypes = [
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_uint32,
    ]
    lib.SDL_CreateWindow.restype = ctypes.c_void_p
    lib.SDL_DestroyWindow.argtypes = [ctypes.c_void_p]
    lib.SDL_DestroyWindow.restype = None
    lib.SDL_GetWindowSurface.argtypes = [ctypes.c_void_p]
    lib.SDL_GetWindowSurface.restype = ctypes.c_void_p
    lib.SDL_UpdateWindowSurface.argtypes = [ctypes.c_void_p]
    lib.SDL_UpdateWindowSurface.restype = ctypes.c_int
    lib.SDL_CreateRGBSurfaceFrom.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_uint32,
    ]
    lib.SDL_CreateRGBSurfaceFrom.restype = ctypes.c_void_p
    lib.SDL_FreeSurface.argtypes = [ctypes.c_void_p]
    lib.SDL_FreeSurface.restype = None
    lib.SDL_UpperBlitScaled.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
    ]
    lib.SDL_UpperBlitScaled.restype = ctypes.c_int

    lib.SDL_PollEvent.argtypes = [ctypes.POINTER(_SDL_Event)]
    lib.SDL_PollEvent.restype = ctypes.c_int
    wait = getattr(lib, "SDL_WaitEventTimeout", None)
    if wait is not None:
        wait.argtypes = [ctypes.POINTER(_SDL_Event), ctypes.c_int]
        wait.restype = ctypes.c_int

    lib.SDL_NumJoysticks.argtypes = []
    lib.SDL_NumJoysticks.restype = ctypes.c_int
    lib.SDL_IsGameController.argtypes = [ctypes.c_int]
    lib.SDL_IsGameController.restype = ctypes.c_int
    lib.SDL_GameControllerOpen.argtypes = [ctypes.c_int]
    lib.SDL_GameControllerOpen.restype = ctypes.c_void_p
    lib.SDL_GameControllerClose.argtypes = [ctypes.c_void_p]
    lib.SDL_GameControllerClose.restype = None
    lib.SDL_JoystickOpen.argtypes = [ctypes.c_int]
    lib.SDL_JoystickOpen.restype = ctypes.c_void_p
    lib.SDL_JoystickClose.argtypes = [ctypes.c_void_p]
    lib.SDL_JoystickClose.restype = None
    lib.SDL_JoystickEventState.argtypes = [ctypes.c_int]
    lib.SDL_JoystickEventState.restype = ctypes.c_int
    lib.SDL_GameControllerEventState.argtypes = [ctypes.c_int]
    lib.SDL_GameControllerEventState.restype = ctypes.c_int


def _load_lib():
    global _LIB
    if _LIB is not None:
        return _LIB
    candidates = []
    for name in ("SDL2", "SDL2-2.0"):
        found = ctypes.util.find_library(name)
        if found:
            candidates.append(found)
    candidates += ["libSDL2-2.0.so.0", "libSDL2.so.2", "libSDL2.so"]
    last_error: Exception | None = None
    lib = None
    for candidate in candidates:
        try:
            lib = ctypes.CDLL(candidate)
            break
        except OSError as exc:
            last_error = exc
    if lib is None:
        raise RuntimeError(f"libSDL2 not found ({last_error})")
    _configure(lib)
    _LIB = lib
    return lib


def _open_device(lib, index, controllers, joysticks, opened, controller_event=False):
    """Open one joystick/controller so its button events arrive."""
    if index in opened:
        return
    if controller_event or lib.SDL_IsGameController(index):
        handle = lib.SDL_GameControllerOpen(index)
        if handle:
            controllers.append(handle)
            opened.add(index)
        return
    handle = lib.SDL_JoystickOpen(index)
    if handle:
        joysticks.append(handle)
        opened.add(index)


def _open_devices(lib, controllers, joysticks, opened):
    for index in range(max(0, int(lib.SDL_NumJoysticks()))):
        _open_device(lib, index, controllers, joysticks, opened)


class Screen:
    """Owns the SDL2 window, devices and input state for the QR screen."""

    def __init__(self, theme_id: str = "cyberpunk", language: str = "es"):
        self.theme_id = theme_id
        self.language = language
        self.theme = themes.get_theme(theme_id)
        self.locale = i18n.normalize_locale(language) or i18n.DEFAULT_LOCALE
        self._lib = None
        self._window = None
        self._controllers = []
        self._joysticks = []
        self._opened: set[int] = set()
        self._event = _SDL_Event()

    def open(self) -> bool:
        if self._window:
            return True
        self.close()
        try:
            lib = _load_lib()
            self._lib = lib
            flags = SDL_INIT_VIDEO | SDL_INIT_JOYSTICK | SDL_INIT_GAMECONTROLLER
            if lib.SDL_Init(flags) != 0:
                self.close()
                return False
            # Event state must be enabled and devices must be opened for
            # button events to reach the queue.
            lib.SDL_JoystickEventState(1)  # SDL_ENABLE
            lib.SDL_GameControllerEventState(1)  # SDL_ENABLE
            window = None
            for window_flags in (
                SDL_WINDOW_FULLSCREEN_DESKTOP,
                SDL_WINDOW_FULLSCREEN,
                SDL_WINDOW_SHOWN,
            ):
                window = lib.SDL_CreateWindow(
                    TITLE.encode("utf-8"),
                    SDL_WINDOWPOS_UNDEFINED,
                    SDL_WINDOWPOS_UNDEFINED,
                    640,
                    480,
                    window_flags,
                )
                if window:
                    break
            if not window:
                self.close()
                return False
            self._window = window
            _open_devices(
                lib, self._controllers, self._joysticks, self._opened
            )
            return True
        except Exception:
            self.close()
            return False

    def present(self, canvas: bytearray) -> bool:
        lib = self._lib
        window = self._window
        if lib is None or not window:
            return False
        source = None
        try:
            data = canvas if isinstance(canvas, bytearray) else bytearray(canvas)
            required = 640 * 480 * 3
            if len(data) < required:
                data = data + bytearray(required - len(data))
            elif len(data) > required:
                data = data[:required]
            marker = (ctypes.c_char * required).from_buffer(data)
            source = lib.SDL_CreateRGBSurfaceFrom(
                ctypes.cast(marker, ctypes.c_void_p),
                640,
                480,
                24,
                640 * 3,
                0x0000FF,
                0x00FF00,
                0xFF0000,
                0,
            )
            if not source:
                return False
            window_surface = lib.SDL_GetWindowSurface(window)
            if not window_surface:
                return False
            if lib.SDL_UpperBlitScaled(source, None, window_surface, None) != 0:
                return False
            if lib.SDL_UpdateWindowSurface(window) != 0:
                return False
            return True
        except Exception:
            return False
        finally:
            if source and lib is not None:
                try:
                    lib.SDL_FreeSurface(source)
                except Exception:
                    pass

    def poll_exit(self) -> bool:
        lib = self._lib
        window = self._window
        if lib is None or not window:
            return False
        try:
            event = self._event
            while lib.SDL_PollEvent(ctypes.byref(event)):
                event_type = event.type
                if event_type == SDL_QUIT:
                    return True
                if event_type == SDL_KEYDOWN:
                    if not event.key.repeat:
                        return True
                elif event_type in (
                    SDL_JOYBUTTONDOWN,
                    SDL_CONTROLLERBUTTONDOWN,
                    SDL_MOUSEBUTTONDOWN,
                ):
                    return True
                elif event_type == SDL_CONTROLLERDEVICEADDED:
                    _open_device(
                        lib,
                        event.cdevice.which,
                        self._controllers,
                        self._joysticks,
                        self._opened,
                        controller_event=True,
                    )
                elif event_type == SDL_JOYDEVICEADDED:
                    _open_device(
                        lib,
                        event.cdevice.which,
                        self._controllers,
                        self._joysticks,
                        self._opened,
                    )
            return False
        except Exception:
            return True

    def close(self) -> None:
        lib = self._lib
        window = self._window
        controllers = self._controllers
        joysticks = self._joysticks
        self._lib = None
        self._window = None
        self._controllers = []
        self._joysticks = []
        self._opened = set()
        if lib is None:
            return
        for handle in controllers:
            try:
                lib.SDL_GameControllerClose(handle)
            except Exception:
                pass
        for handle in joysticks:
            try:
                lib.SDL_JoystickClose(handle)
            except Exception:
                pass
        if window:
            try:
                lib.SDL_DestroyWindow(window)
            except Exception:
                pass
        try:
            lib.SDL_Quit()
        except Exception:
            pass


def _encode_qr(url: str):
    """Encode the URL with ECC M, falling back to L when it does not fit."""
    try:
        return qr.encode(url, "M")
    except ValueError:
        return qr.encode(url, "L")
