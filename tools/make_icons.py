"""アイコン(朝日+新聞の線)を純Pythonで描いて icons/ に保存する。python tools/make_icons.py"""
import struct, zlib, math
from pathlib import Path

def png(path, n):
    bg, sun, paper, ink = (15, 26, 36), (255, 138, 76), (255, 253, 248), (160, 175, 190)
    rows = []
    for y in range(n):
        row = bytearray([0])
        for x in range(n):
            u, v = x / n, y / n
            c = bg
            # 新聞(白い紙)
            if 0.18 < u < 0.82 and 0.16 < v < 0.62:
                c = paper
                if 0.26 < u < 0.74 and (0.24 < v < 0.31):
                    c = (29, 35, 42)
                for ly in (0.38, 0.45, 0.52):
                    if 0.26 < u < 0.74 and ly < v < ly + 0.03:
                        c = ink
            # 朝日(下の半円)
            d = math.hypot(u - 0.5, v - 0.86)
            if d < 0.24 and v < 0.86:
                c = sun
            elif 0.27 < d < 0.30 and v < 0.86 and not (0.16 < v < 0.62 and 0.18 < u < 0.82):
                c = sun
            if 0.84 < v < 0.87 and 0.12 < u < 0.88:
                c = sun
            row += bytes(c)
        rows.append(bytes(row))
    raw = zlib.compress(b"".join(rows), 9)
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0)) + chunk(b"IDAT", raw) + chunk(b"IEND", b"")
    Path(path).write_bytes(data)

here = Path(__file__).parent.parent / "icons"
here.mkdir(exist_ok=True)
for name, n in (("icon-192.png", 192), ("icon-512.png", 512), ("apple-touch-icon.png", 180)):
    png(here / name, n)
print("icons ok")
