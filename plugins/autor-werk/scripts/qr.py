#!/usr/bin/env python3
"""QR-Code ohne fremde Pakete (Q529, #28).

Plugin-Skripte laufen im Kern als `python -E -s`, also ohne Pakete aus dem Benutzerordner; ein QR-Code aus einer
Bibliothek wäre dort oft nicht verfügbar. Dieses Modul zeichnet den Code deshalb selbst (Byte-Modus, Stufe M,
Version 1–10, höchstens 213 Byte) und schreibt ein PNG mit Bordmitteln (zlib, struct). Kein Netz, keine Datei im
Buch: das Bild liegt im Zwischenspeicher des Systems.
"""
import hashlib
import struct
import tempfile
import zlib
from pathlib import Path

MAX_BYTES = 213   # Nutzdaten der größten Version (10, Stufe M)
SCALE = 8         # Bildpunkte je Modul (bei 2,5 cm Breite rund 300 dpi)
BORDER = 4        # Ruhezone in Modulen (Norm)

# Je Version: (Datenwörter gesamt, EC-Wörter je Block, [(Blockzahl, Datenwörter je Block), …]) für Stufe M
BLOCKS = {
    1: (16, 10, [(1, 16)]),
    2: (28, 16, [(1, 28)]),
    3: (44, 26, [(1, 44)]),
    4: (64, 18, [(2, 32)]),
    5: (86, 24, [(2, 43)]),
    6: (108, 16, [(4, 27)]),
    7: (124, 18, [(4, 31)]),
    8: (154, 22, [(2, 38), (2, 39)]),
    9: (182, 22, [(3, 36), (2, 37)]),
    10: (216, 26, [(4, 43), (1, 44)]),
}
ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42],
         9: [6, 26, 46], 10: [6, 28, 50]}
LEVEL_M = 0b00    # Formatkennung der Fehlerkorrekturstufe M
MASKS = (
    lambda x, y: (x + y) % 2 == 0,
    lambda x, y: y % 2 == 0,
    lambda x, y: x % 3 == 0,
    lambda x, y: (x + y) % 3 == 0,
    lambda x, y: (x // 3 + y // 2) % 2 == 0,
    lambda x, y: x * y % 2 + x * y % 3 == 0,
    lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
    lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0,
)


# ---------- Rechnen in GF(2^8) und Reed-Solomon ----------

def _mul(x, y):
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def _divisor(count):
    """Koeffizienten des Generatorpolynoms für `count` EC-Wörter."""
    result = [0] * count
    result[-1] = 1
    root = 1
    for _ in range(count):
        for j in range(count):
            result[j] = _mul(result[j], root)
            if j + 1 < count:
                result[j] ^= result[j + 1]
        root = _mul(root, 2)
    return result


def _remainder(data, divisor):
    result = [0] * len(divisor)
    for byte in data:
        factor = byte ^ result.pop(0)
        result.append(0)
        for i, coef in enumerate(divisor):
            result[i] ^= _mul(coef, factor)
    return result


# ---------- Datenstrom ----------

def version_for(text):
    """Kleinste Version für den Text; None, wenn er zu lang ist."""
    size = len(text.encode('utf-8'))
    for version in sorted(BLOCKS):
        header = 4 + (8 if version < 10 else 16)
        if size * 8 + header <= BLOCKS[version][0] * 8:
            return version
    return None


def _codewords(data, version):
    total = BLOCKS[version][0]
    bits = []
    for value, length in ((0b0100, 4), (len(data), 8 if version < 10 else 16)):
        bits += [(value >> i) & 1 for i in range(length - 1, -1, -1)]
    for byte in data:
        bits += [(byte >> i) & 1 for i in range(7, -1, -1)]
    capacity = total * 8
    bits += [0] * min(4, capacity - len(bits))
    bits += [0] * ((-len(bits)) % 8)
    words = [int(''.join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0xEC
    while len(words) < total:
        words.append(pad)
        pad ^= 0xEC ^ 0x11
    return words


def _interleave(words, version):
    _, ec_count, groups = BLOCKS[version]
    divisor = _divisor(ec_count)
    blocks, pos = [], 0
    for count, size in groups:
        for _ in range(count):
            data = words[pos:pos + size]
            pos += size
            blocks.append((data, _remainder(data, divisor)))
    out = []
    for i in range(max(len(data) for data, _ in blocks)):
        out += [data[i] for data, _ in blocks if i < len(data)]
    for i in range(ec_count):
        out += [ec[i] for _, ec in blocks]
    return out


# ---------- Matrix ----------

def _function_patterns(version):
    size = version * 4 + 17
    modules = [[0] * size for _ in range(size)]
    fixed = [[False] * size for _ in range(size)]

    def put(x, y, dark):
        modules[y][x] = 1 if dark else 0
        fixed[y][x] = True

    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < size and 0 <= y < size:
                    put(x, y, max(abs(dx), abs(dy)) not in (2, 4))
    for i in range(8, size - 8):
        put(6, i, i % 2 == 0)
        put(i, 6, i % 2 == 0)
    centers = ALIGN[version]
    for cy in centers:
        for cx in centers:
            if len(centers) < 2 or (cx, cy) in ((6, 6), (6, centers[-1]), (centers[-1], 6)):
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    put(cx + dx, cy + dy, max(abs(dx), abs(dy)) != 1)
    _draw_format(modules, fixed, size, 0)   # nur reservieren; die Maske setzt die echten Bits später
    _draw_version(modules, fixed, size, version)
    return modules, fixed, size


def _format_bits(mask):
    data = LEVEL_M << 3 | mask
    rem = data
    for _ in range(10):
        rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    return (data << 10 | rem) ^ 0x5412


def _draw_format(modules, fixed, size, mask):
    bits = _format_bits(mask)

    def put(x, y, index):
        modules[y][x] = (bits >> index) & 1
        fixed[y][x] = True

    for i in range(6):
        put(8, i, i)
    put(8, 7, 6)
    put(8, 8, 7)
    put(7, 8, 8)
    for i in range(9, 15):
        put(14 - i, 8, i)
    for i in range(8):
        put(size - 1 - i, 8, i)
    for i in range(8, 15):
        put(8, size - 15 + i, i)
    modules[size - 8][8] = 1    # dunkles Modul
    fixed[size - 8][8] = True


def _draw_version(modules, fixed, size, version):
    if version < 7:
        return
    rem = version
    for _ in range(12):
        rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
    bits = version << 12 | rem
    for i in range(18):
        bit = (bits >> i) & 1
        a, b = size - 11 + i % 3, i // 3
        for x, y in ((a, b), (b, a)):
            modules[y][x] = bit
            fixed[y][x] = True


def _place(modules, fixed, size, words):
    bits = [(byte >> i) & 1 for byte in words for i in range(7, -1, -1)]
    index, right = 0, size - 1
    while right >= 1:
        if right == 6:
            right = 5
        for vert in range(size):
            for j in range(2):
                x = right - j
                upward = ((right + 1) & 2) == 0
                y = size - 1 - vert if upward else vert
                if not fixed[y][x] and index < len(bits):
                    modules[y][x] = bits[index]
                    index += 1
        right -= 2


def _masked(modules, fixed, size, mask):
    out = [row[:] for row in modules]
    for y in range(size):
        for x in range(size):
            if not fixed[y][x] and MASKS[mask](x, y):
                out[y][x] ^= 1
    return out


def _penalty(modules):
    size = len(modules)
    score = 0
    for lines in (modules, [list(col) for col in zip(*modules)]):
        for line in lines:
            run = 1
            for i in range(1, size):
                if line[i] == line[i - 1]:
                    run += 1
                else:
                    if run >= 5:
                        score += run - 2
                    run = 1
            if run >= 5:
                score += run - 2
    for y in range(size - 1):
        for x in range(size - 1):
            color = modules[y][x]
            if color == modules[y][x + 1] == modules[y + 1][x] == modules[y + 1][x + 1]:
                score += 3
    pattern = [1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0]
    for lines in (modules, [list(col) for col in zip(*modules)]):
        for line in lines:
            for i in range(size - 10):
                window = line[i:i + 11]
                if window == pattern or window == pattern[::-1]:
                    score += 40
    dark = sum(sum(row) for row in modules)
    total = size * size
    score += 10 * (abs(dark * 20 - total * 10) // total)
    return score


def encode(text, version=None, mask=None):
    """Matrix (Liste von Zeilen aus 0/1) zum Text; `version` und `mask` nur für Tests und Vergleiche."""
    data = text.encode('utf-8')
    version = version or version_for(text)
    if version is None or len(data) > MAX_BYTES:
        raise ValueError(f'Text zu lang für den QR-Code (höchstens {MAX_BYTES} Byte)')
    words = _interleave(_codewords(data, version), version)
    base, fixed, size = _function_patterns(version)
    _place(base, fixed, size, words)
    candidates = []
    for candidate in ([mask] if mask is not None else range(8)):
        modules = _masked(base, fixed, size, candidate)
        _draw_format(modules, [row[:] for row in fixed], size, candidate)
        candidates.append((_penalty(modules), candidate, modules))
    return min(candidates, key=lambda c: c[0])[2]


# ---------- PNG ----------

def _chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xFFFFFFFF)


def png_bytes(modules, scale=SCALE, border=BORDER):
    count = len(modules)
    width = (count + 2 * border) * scale
    raw = bytearray()
    for y in range(width):
        raw.append(0)                          # Filter „keiner“
        my = y // scale - border
        for x in range(width):
            mx = x // scale - border
            dark = 0 <= my < count and 0 <= mx < count and modules[my][mx]
            raw.append(0 if dark else 255)
    header = struct.pack('>IIBBBBB', width, width, 8, 0, 0, 0, 0)   # 8 Bit Graustufen
    return (b'\x89PNG\r\n\x1a\n' + _chunk(b'IHDR', header) + _chunk(b'IDAT', zlib.compress(bytes(raw), 9))
            + _chunk(b'IEND', b''))


def path(text, folder=None, scale=SCALE, border=BORDER):
    """PNG zum Text im Zwischenspeicher ablegen und den Pfad zurückgeben; zu langer Text ist ein Fehler."""
    target_dir = Path(folder) if folder else Path(tempfile.gettempdir()) / 'ghostwriter-autor-werk'
    target_dir.mkdir(parents=True, exist_ok=True)
    key = f'{text}|{scale}|{border}'.encode('utf-8')
    target = target_dir / f'qr-{hashlib.sha256(key).hexdigest()[:16]}.png'
    if not target.is_file() or target.stat().st_size == 0:
        target.write_bytes(png_bytes(encode(text), scale=scale, border=border))
    return target
