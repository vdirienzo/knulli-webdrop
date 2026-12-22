"""Pure-stdlib QR code encoder (byte mode, versions 1-10, ECC L/M) and PNG renderer."""

import struct
import zlib

# Error correction level format bits (ISO/IEC 18004 Table 12).
_ECC_FORMAT_BITS = {"L": 0b01, "M": 0b00}

# (ec codewords per block, data codeword counts per block) for versions 1..10.
_ECC_TABLE = {
    "L": (
        (7, (19,)),
        (10, (34,)),
        (15, (55,)),
        (20, (80,)),
        (26, (108,)),
        (18, (68, 68)),
        (20, (78, 78)),
        (24, (97, 97)),
        (30, (116, 116)),
        (18, (68, 68, 69, 69)),
    ),
    "M": (
        (10, (16,)),
        (16, (28,)),
        (26, (44,)),
        (18, (32, 32)),
        (24, (43, 43)),
        (16, (27, 27, 27, 27)),
        (18, (31, 31, 31, 31)),
        (22, (38, 38, 39, 39)),
        (22, (36, 36, 36, 37, 37)),
        (26, (43, 43, 43, 43, 44)),
    ),
}

# Alignment pattern center coordinates for versions 1..10 (v1 has none).
_ALIGNMENT_POSITIONS = (
    (),
    (6, 18),
    (6, 22),
    (6, 26),
    (6, 30),
    (6, 34),
    (6, 22, 38),
    (6, 24, 42),
    (6, 26, 46),
    (6, 28, 50),
)

# GF(256) tables with primitive polynomial x^8 + x^4 + x^3 + x^2 + 1 (0x11D).
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_value = 1
for _i in range(255):
    _GF_EXP[_i] = _value
    _GF_LOG[_value] = _i
    _value <<= 1
    if _value & 0x100:
        _value ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a, b):
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator(degree):
    poly = [1]
    for i in range(degree):
        factor = _GF_EXP[i]
        new = [0] * (len(poly) + 1)
        for j, coef in enumerate(poly):
            new[j] ^= coef
            new[j + 1] ^= _gf_mul(coef, factor)
        poly = new
    return poly


def _rs_remainder(data, generator):
    degree = len(generator) - 1
    rem = [0] * degree
    for byte in data:
        factor = byte ^ rem[0]
        rem = rem[1:] + [0]
        if factor:
            for i in range(degree):
                rem[i] ^= _gf_mul(generator[i + 1], factor)
    return rem


def _data_capacity(version, total_data_codewords):
    count_bits = 16 if version >= 10 else 8
    return (total_data_codewords * 8 - 4 - count_bits) // 8


def _choose_version(length, ecc):
    for version in range(1, 11):
        _ec_len, blocks = _ECC_TABLE[ecc][version - 1]
        total_data = sum(blocks)
        if length <= _data_capacity(version, total_data):
            return version
    raise ValueError("input too long for a version 1-10 QR code at level %s" % ecc)


def _encode_data_codewords(data, version, ecc):
    ec_len, blocks = _ECC_TABLE[ecc][version - 1]
    total_data = sum(blocks)
    if len(data) > _data_capacity(version, total_data):
        raise ValueError("input too long for this QR version")

    count_bits = 16 if version >= 10 else 8
    bits = []

    def append_bits(value, length):
        for shift in range(length - 1, -1, -1):
            bits.append((value >> shift) & 1)

    append_bits(0b0100, 4)  # byte mode indicator
    append_bits(len(data), count_bits)
    for byte in data:
        append_bits(byte, 8)

    capacity_bits = total_data * 8
    terminator_len = min(4, capacity_bits - len(bits))
    bits.extend([0] * terminator_len)
    # Pad to a codeword boundary (matches the reference implementation's
    # behaviour of appending 8 zero bits when already aligned).
    bits.extend([0] * (8 - len(bits) % 8))
    codewords = []
    for i in range(0, len(bits), 8):
        value = 0
        for bit in bits[i : i + 8]:
            value = (value << 1) | bit
        codewords.append(value)
    pad_count = total_data - len(codewords)
    for i in range(pad_count):
        codewords.append(0xEC if i % 2 == 0 else 0x11)
    codewords = codewords[:total_data]
    assert len(codewords) == total_data

    data_blocks = []
    offset = 0
    for block_len in blocks:
        data_blocks.append(codewords[offset : offset + block_len])
        offset += block_len

    generator = _rs_generator(ec_len)
    ec_blocks = [_rs_remainder(block, generator) for block in data_blocks]

    result = []
    max_len = max(blocks)
    for i in range(max_len):
        for block in data_blocks:
            if i < len(block):
                result.append(block[i])
    for i in range(ec_len):
        for block in ec_blocks:
            result.append(block[i])
    return result


def _draw_finder(modules, function, size, top, left):
    for dr in range(-1, 8):
        for dc in range(-1, 8):
            r, c = top + dr, left + dc
            if 0 <= r < size and 0 <= c < size:
                dark = (
                    0 <= dr <= 6
                    and 0 <= dc <= 6
                    and (
                        dr in (0, 6)
                        or dc in (0, 6)
                        or (2 <= dr <= 4 and 2 <= dc <= 4)
                    )
                )
                modules[r][c] = 1 if dark else 0
                function[r][c] = True


def _draw_alignment(modules, function, center_row, center_col):
    for dr in range(-2, 3):
        for dc in range(-2, 3):
            dark = max(abs(dr), abs(dc)) != 1
            modules[center_row + dr][center_col + dc] = 1 if dark else 0
            function[center_row + dr][center_col + dc] = True


def _format_bits(ecc, mask):
    data = (_ECC_FORMAT_BITS[ecc] << 3) | mask
    rem = data
    for _ in range(10):
        rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    return ((data << 10) | rem) ^ 0x5412


def _format_positions(size):
    positions = []
    for i in range(6):
        positions.append((i, 8, i))
    positions.append((7, 8, 6))
    positions.append((8, 8, 7))
    positions.append((8, 7, 8))
    for i in range(9, 15):
        positions.append((8, 14 - i, i))
    # Second copy split between top-right and bottom-left.
    for i in range(8):
        positions.append((8, size - 1 - i, i))
    for i in range(8, 15):
        positions.append((size - 15 + i, 8, i))
    return positions


def _draw_format(modules, function, size, ecc, mask):
    bits = _format_bits(ecc, mask)
    for row, col, index in _format_positions(size):
        modules[row][col] = (bits >> index) & 1
        function[row][col] = True


def _version_bits(version):
    rem = version
    for _ in range(12):
        rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
    return (version << 12) | rem


def _draw_version(modules, function, size, version):
    bits = _version_bits(version)
    for i in range(18):
        bit = (bits >> i) & 1
        r1, c1 = i // 3, size - 11 + i % 3
        r2, c2 = size - 11 + i % 3, i // 3
        modules[r1][c1] = bit
        function[r1][c1] = True
        modules[r2][c2] = bit
        function[r2][c2] = True


def _mask_condition(mask, r, c):
    if mask == 0:
        return (r + c) % 2 == 0
    if mask == 1:
        return r % 2 == 0
    if mask == 2:
        return c % 3 == 0
    if mask == 3:
        return (r + c) % 3 == 0
    if mask == 4:
        return (r // 2 + c // 3) % 2 == 0
    if mask == 5:
        return (r * c) % 2 + (r * c) % 3 == 0
    if mask == 6:
        return ((r * c) % 2 + (r * c) % 3) % 2 == 0
    return ((r + c) % 2 + (r * c) % 3) % 2 == 0


def _penalty(modules):
    size = len(modules)
    score = 0

    # Rule 1: runs of five or more same-colored modules in rows/columns.
    for lines in (modules, [list(col) for col in zip(*modules)]):
        for line in lines:
            run_color = line[0]
            run_len = 1
            for cell in line[1:]:
                if cell == run_color:
                    run_len += 1
                else:
                    if run_len >= 5:
                        score += 3 + (run_len - 5)
                    run_color = cell
                    run_len = 1
            if run_len >= 5:
                score += 3 + (run_len - 5)

    # Rule 2: 2x2 blocks of the same color.
    for r in range(size - 1):
        row = modules[r]
        next_row = modules[r + 1]
        for c in range(size - 1):
            if row[c] == row[c + 1] == next_row[c] == next_row[c + 1]:
                score += 3

    # Rule 3: finder-like 1:1:3:1:1 pattern with four light modules beside it.
    pattern = bytearray((1, 0, 1, 1, 1, 0, 1))
    for lines in (modules, [list(col) for col in zip(*modules)]):
        for line in lines:
            seq = bytearray(int(cell) for cell in line)
            idx = seq.find(pattern)
            while idx != -1:
                offset = idx + 7
                if (
                    idx in (0, size - 7)
                    or not any(seq[max(idx - 4, 0) : idx])
                    or not any(seq[offset : min(offset + 4, size)])
                ):
                    score += 40
                else:
                    offset = idx + 4
                idx = seq.find(pattern, offset)

    # Rule 4: deviation of dark-module proportion from 50%.
    dark = sum(sum(row) for row in modules)
    percent = float(dark) / (size * size)
    score += 10 * int(abs(percent * 100 - 50) / 5)
    return score


def _build_matrix(data_codewords, version, ecc):
    size = 21 + 4 * (version - 1)
    modules = [[0] * size for _ in range(size)]
    function = [[False] * size for _ in range(size)]

    _draw_finder(modules, function, size, 0, 0)
    _draw_finder(modules, function, size, 0, size - 7)
    _draw_finder(modules, function, size, size - 7, 0)

    for i in range(8, size - 8):
        value = 1 if i % 2 == 0 else 0
        modules[6][i] = value
        function[6][i] = True
        modules[i][6] = value
        function[i][6] = True

    positions = _ALIGNMENT_POSITIONS[version - 1]
    for center_row in positions:
        for center_col in positions:
            if (
                (center_row == 6 and center_col == 6)
                or (center_row == 6 and center_col == size - 7)
                or (center_row == size - 7 and center_col == 6)
            ):
                continue
            _draw_alignment(modules, function, center_row, center_col)

    # Reserve format, version and dark-module areas without drawing values
    # during mask evaluation (matches the reference evaluation matrix).
    for row, col, _index in _format_positions(size):
        modules[row][col] = 0
        function[row][col] = True
    if version >= 7:
        for i in range(18):
            r1, c1 = i // 3, size - 11 + i % 3
            r2, c2 = size - 11 + i % 3, i // 3
            modules[r1][c1] = 0
            function[r1][c1] = True
            modules[r2][c2] = 0
            function[r2][c2] = True
    modules[size - 8][8] = 0
    function[size - 8][8] = True

    # Place data bits in the standard two-column zigzag.
    bits = []
    for byte in data_codewords:
        for shift in range(7, -1, -1):
            bits.append((byte >> shift) & 1)
    bit_index = 0
    upward = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        for i in range(size):
            row = size - 1 - i if upward else i
            for c in (col, col - 1):
                if not function[row][c]:
                    if bit_index < len(bits):
                        modules[row][c] = bits[bit_index]
                        bit_index += 1
                    else:
                        modules[row][c] = 0
        upward = not upward
        col -= 2

    best_mask = 0
    best_matrix = None
    best_score = None
    for mask in range(8):
        candidate = [row[:] for row in modules]
        for r in range(size):
            for c in range(size):
                if not function[r][c] and _mask_condition(mask, r, c):
                    candidate[r][c] ^= 1
        score = _penalty(candidate)
        if best_score is None or score < best_score:
            best_score = score
            best_mask = mask
            best_matrix = candidate
    _draw_format(best_matrix, function, size, ecc, best_mask)
    best_matrix[size - 8][8] = 1
    if version >= 7:
        _draw_version(best_matrix, function, size, version)
    return best_matrix


def encode(text: str, ecc: str = "M") -> list[list[bool]]:
    """Encode *text* as a QR code and return rows of booleans (True = dark)."""
    if not isinstance(ecc, str):
        raise ValueError("unsupported error correction level")
    level = ecc.upper()
    if level not in _ECC_TABLE:
        raise ValueError("unsupported error correction level: %r" % ecc)
    data = text.encode("utf-8")
    version = _choose_version(len(data), level)
    codewords = _encode_data_codewords(data, version, level)
    matrix = _build_matrix(codewords, version, level)
    return [[bool(cell) for cell in row] for row in matrix]


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    length = struct.pack(">I", len(data))
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return length + chunk_type + data + struct.pack(">I", crc)


def to_png(matrix: list[list[bool]], scale: int = 8, border: int = 4) -> bytes:
    """Render *matrix* as an 8-bit grayscale PNG with a white quiet zone."""
    if not isinstance(scale, int) or isinstance(scale, bool) or scale < 1:
        raise ValueError("scale must be a positive integer")
    if not isinstance(border, int) or isinstance(border, bool) or border < 1:
        raise ValueError("border must be a positive integer")
    if not matrix:
        raise ValueError("matrix must not be empty")

    rows = len(matrix)
    cols = len(matrix[0])
    width = (cols + 2 * border) * scale
    height = (rows + 2 * border) * scale
    white = b"\xff"
    black = b"\x00"
    white_scanline = b"\x00" + white * width
    raw = bytearray()
    for _ in range(border * scale):
        raw += white_scanline
    margin = white * (border * scale)
    for row in matrix:
        line = bytearray(b"\x00")
        line += margin
        for cell in row:
            line += (black if cell else white) * scale
        line += margin
        scanline = bytes(line)
        for _ in range(scale):
            raw += scanline
    for _ in range(border * scale):
        raw += white_scanline

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    idat = zlib.compress(bytes(raw))
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )
