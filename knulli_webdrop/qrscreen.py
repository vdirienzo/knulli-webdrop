"""Full-screen SDL2 QR screen for KNULLI WebDrop.

The Tools entry shows the address as a QR code on the console display; any
button or key closes the screen and returns to EmulationStation. When SDL2 or
the window is not available, the caller falls back to printing the address
and posting it to the EmulationStation message box.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import signal
import socket
import sys
import time
import urllib.request
from pathlib import Path

try:
    from . import qr
except ImportError:  # pragma: no cover - qr ships with the app
    qr = None  # type: ignore[assignment]

DEFAULT_STATE_DIR = "/userdata/system/tools/knulli-webdrop"
DEFAULT_PORT = 8080
DEFAULT_ES_API = "http://127.0.0.1:1234"

TITLE = "KNULLI WebDrop"
MISSING_TOKEN = "No se encontró el token de KNULLI WebDrop."
QR_ERROR = "No se pudo generar el código QR."
FOOTER_LINES = (
    "ESCANEA EL CODIGO CON TU MOVIL",
    "PULSA UN BOTON PARA VOLVER",
)

# Page palette.
BACKGROUND = (26, 27, 38)
CARD = (255, 255, 255)
QR_DARK = (0, 0, 0)
TITLE_COLOR = (122, 162, 247)
FOOTER_COLOR = (201, 209, 225)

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
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
}


def build_url(host: str, port: int, token: str) -> str:
    """Return the address a phone browser opens to start a session."""
    if ":" in host and not (host.startswith("[") and host.endswith("]")):
        host = f"[{host}]"
    return f"http://{host}:{port}/?token={token}"


def lan_ip() -> str:
    """Return the address other devices on the same network can reach."""
    sock = None
    try:
        # Connecting a UDP socket sends nothing: it only picks the route.
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass


def read_token(state_dir: Path) -> str:
    """Return the token the server wrote, or raise ValueError when unreadable."""
    try:
        token = (Path(state_dir) / "token").read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        raise ValueError(MISSING_TOKEN) from None
    if not token:
        raise ValueError(MISSING_TOKEN)
    return token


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
    cursor = x
    for char in text.upper():
        glyph = _FONT.get(char, _FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    _fill_rect(
                        buffer,
                        width,
                        height,
                        cursor + gx * scale,
                        y + gy * scale,
                        scale,
                        scale,
                        color,
                    )
        cursor += 6 * scale


def render_canvas(matrix, width: int = 640, height: int = 480) -> bytearray:
    """Draw the QR card, title and footer into a 24-bit RGB buffer."""
    width = max(1, int(width))
    height = max(1, int(height))
    buffer = bytearray(bytes(BACKGROUND) * (width * height))

    margin = max(2, height // 48)
    title_scale = max(1, min(4, width // 160, height // 120))
    title = TITLE.upper()
    title_x = max(0, (width - _text_width(title, title_scale)) // 2)
    title_y = margin
    _draw_text(buffer, width, height, title, title_x, title_y, title_scale, TITLE_COLOR)

    footer_scale = max(1, min(3, width // 240, height // 200))
    line_height = 7 * footer_scale
    line_gap = max(1, 2 * footer_scale)
    footer_block = len(FOOTER_LINES) * line_height + (len(FOOTER_LINES) - 1) * line_gap
    footer_top = height - margin - footer_block
    for index, line in enumerate(FOOTER_LINES):
        line_x = max(0, (width - _text_width(line, footer_scale)) // 2)
        line_y = footer_top + index * (line_height + line_gap)
        _draw_text(
            buffer, width, height, line, line_x, line_y, footer_scale, FOOTER_COLOR
        )

    rows = len(matrix)
    cols = max((len(row) for row in matrix), default=0)
    if rows and cols:
        gap = max(2, margin // 2)
        card_top_limit = title_y + 7 * title_scale + gap
        card_bottom_limit = footer_top - gap
        total_rows = rows + 2 * QUIET_ZONE
        total_cols = cols + 2 * QUIET_ZONE
        side_margin = max(2, width // 40)
        available_width = max(1, width - 2 * side_margin)
        available_height = max(1, card_bottom_limit - card_top_limit)
        module = max(
            1,
            min(available_width // total_cols, available_height // total_rows),
        )
        card_width = total_cols * module
        card_height = total_rows * module
        card_x = max(0, (width - card_width) // 2)
        card_y = card_top_limit + max(0, (available_height - card_height) // 2)
        _fill_rect(buffer, width, height, card_x, card_y, card_width, card_height, CARD)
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


def show(matrix, seconds: float | None = None) -> bool:
    """Show the QR code full screen until a button, key or timeout."""
    lib = None
    window = None
    source = None
    controllers: list = []
    joysticks: list = []
    opened: set[int] = set()
    old_handlers: dict = {}
    stop = {"flag": False}

    def request_stop(signum, frame):
        stop["flag"] = True

    try:
        canvas = render_canvas(matrix)
        width, height = 640, 480
        lib = _load_lib()
        flags = SDL_INIT_VIDEO | SDL_INIT_JOYSTICK | SDL_INIT_GAMECONTROLLER
        if lib.SDL_Init(flags) != 0:
            return False
        # Event state must be enabled and devices must be opened for button
        # events to reach the queue.
        lib.SDL_JoystickEventState(1)  # SDL_ENABLE
        lib.SDL_GameControllerEventState(1)  # SDL_ENABLE

        for window_flags in (
            SDL_WINDOW_FULLSCREEN_DESKTOP,
            SDL_WINDOW_FULLSCREEN,
            SDL_WINDOW_SHOWN,
        ):
            window = lib.SDL_CreateWindow(
                b"KNULLI WebDrop",
                SDL_WINDOWPOS_UNDEFINED,
                SDL_WINDOWPOS_UNDEFINED,
                width,
                height,
                window_flags,
            )
            if window:
                break
        if not window:
            return False

        marker = (ctypes.c_char * len(canvas)).from_buffer(canvas)
        source = lib.SDL_CreateRGBSurfaceFrom(
            ctypes.cast(marker, ctypes.c_void_p),
            width,
            height,
            24,
            width * 3,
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

        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                old_handlers[sig] = signal.getsignal(sig)
                signal.signal(sig, request_stop)
            except (ValueError, OSError):
                pass

        _open_devices(lib, controllers, joysticks, opened)
        wait_timeout = getattr(lib, "SDL_WaitEventTimeout", None)
        event = _SDL_Event()
        deadline = time.monotonic() + seconds if seconds is not None else None
        done = False
        while not done:
            if stop["flag"]:
                break
            timeout_ms = 100
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                timeout_ms = max(1, min(100, int(remaining * 1000)))
            if wait_timeout is not None:
                got = wait_timeout(ctypes.byref(event), timeout_ms)
            else:
                time.sleep(min(0.05, timeout_ms / 1000))
                got = lib.SDL_PollEvent(ctypes.byref(event))
            if not got:
                continue
            while got:
                event_type = event.type
                if event_type == SDL_QUIT:
                    done = True
                elif event_type == SDL_KEYDOWN:
                    if not event.key.repeat:
                        done = True
                elif event_type in (
                    SDL_JOYBUTTONDOWN,
                    SDL_CONTROLLERBUTTONDOWN,
                    SDL_MOUSEBUTTONDOWN,
                ):
                    done = True
                elif event_type == SDL_CONTROLLERDEVICEADDED:
                    _open_device(
                        lib,
                        event.cdevice.which,
                        controllers,
                        joysticks,
                        opened,
                        controller_event=True,
                    )
                elif event_type == SDL_JOYDEVICEADDED:
                    _open_device(
                        lib, event.cdevice.which, controllers, joysticks, opened
                    )
                if done:
                    break
                got = lib.SDL_PollEvent(ctypes.byref(event))
        return True
    except Exception:
        return False
    finally:
        for sig, handler in old_handlers.items():
            try:
                signal.signal(sig, handler)
            except (ValueError, OSError):
                pass
        if lib is not None:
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
            if source:
                try:
                    lib.SDL_FreeSurface(source)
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Show the KNULLI WebDrop address as a QR code on the console screen."
    )
    parser.add_argument(
        "--state-dir",
        type=Path,
        default=DEFAULT_STATE_DIR,
        help="directory that holds the token file",
    )
    parser.add_argument(
        "--port", type=int, default=DEFAULT_PORT, help="port of the web app"
    )
    parser.add_argument(
        "--es-api",
        default=DEFAULT_ES_API,
        help="base URL of the EmulationStation HTTP API",
    )
    parser.add_argument(
        "--print-only",
        action="store_true",
        help="skip the QR screen and print and post the address",
    )
    parser.add_argument(
        "--png",
        type=Path,
        default=None,
        help="write the QR code as a PNG to this path and print the address",
    )
    parser.add_argument(
        "--seconds",
        type=float,
        default=None,
        help="close the QR screen after this many seconds",
    )
    args = parser.parse_args(argv)

    if not 1 <= args.port <= 65535:
        print("El puerto debe estar entre 1 y 65535.", flush=True)
        return 1

    try:
        token = read_token(Path(args.state_dir))
    except ValueError as exc:
        print(str(exc), flush=True)
        return 1

    url = build_url(lan_ip(), args.port, token)
    lines = [TITLE, url]
    text = "\n".join(lines)

    if args.png is not None:
        if qr is None:
            print(QR_ERROR, flush=True)
            return 1
        try:
            matrix = _encode_qr(url)
        except ValueError:
            print(QR_ERROR, flush=True)
            return 1
        try:
            args.png.write_bytes(qr.to_png(matrix))
        except (OSError, ValueError) as exc:
            print(f"No se pudo escribir el PNG: {exc}", flush=True)
            return 1
        print(text, flush=True)
        return 0

    if not args.print_only and qr is not None:
        try:
            matrix = _encode_qr(url)
        except ValueError:
            print(QR_ERROR, flush=True)
            return 1
        try:
            if show(matrix, args.seconds):
                return 0
        except Exception:
            pass

    print(text, flush=True)
    post_message(args.es_api, text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
