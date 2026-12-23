"""apng_preview.py - check an APNG by replaying its frames and saving a strip of snapshots.

Usage:
  python apng_preview.py loop.png [--crop x,y,w,h] [--every N] [--scale S] [--out strip.png]

Replays every frame (dispose/blend rules) on an RGBA canvas, but only inside --crop, so it stays
fast in plain Python. Saves every Nth canvas side by side (default 8), plus frame 0, then the strip
is easy to look at: does the moving part move, do the still parts stay still, are there seams?
Standard library only. Handles 8-bit RGBA/RGB APNGs with any PNG row filter.
"""
import argparse
import struct
import sys
import zlib

sys.path.insert(0, __import__("os").path.dirname(__file__))
from make_apng import read_chunks, chunk, SIG  # noqa: E402


def unfilter(raw, w, h, bpp):
    stride = w * bpp
    out = bytearray(stride * h)
    prev = bytearray(stride)
    pos = 0
    for y in range(h):
        ft = raw[pos]
        line = bytearray(raw[pos + 1:pos + 1 + stride])
        pos += 1 + stride
        if ft == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ft == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("apng")
    ap.add_argument("--crop", default="")
    ap.add_argument("--every", type=int, default=8)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    chunks = read_chunks(open(a.apng, "rb").read())
    ihdr = next(d for t, d in chunks if t == b"IHDR")
    W, H, depth, ctype = struct.unpack(">IIBB", ihdr[:10])
    if depth != 8 or ctype not in (2, 6):
        sys.exit("only 8-bit RGB/RGBA")
    bpp = 4 if ctype == 6 else 3
    cx, cy, cw, ch = (int(v) for v in a.crop.split(",")) if a.crop else (0, 0, W, H)
    canvas = bytearray(cw * ch * 4)
    frames, cur, data = [], None, []
    for t, d in chunks:
        if t == b"fcTL":
            if cur:
                frames.append((cur, b"".join(data)))
            cur, data = struct.unpack(">IIIIIHHBB", d), []
        elif t == b"IDAT" and cur:
            data.append(d)
        elif t == b"fdAT":
            data.append(d[4:])
    frames.append((cur, b"".join(data)))
    shots = []
    for idx, (fc, zd) in enumerate(frames):
        _, fw, fh, fx, fy, _, _, dispose, blend = fc
        px = unfilter(zlib.decompress(zd), fw, fh, bpp)
        saved = bytes(canvas) if dispose == 2 else None
        for y in range(max(fy, cy), min(fy + fh, cy + ch)):
            for x in range(max(fx, cx), min(fx + fw, cx + cw)):
                s = ((y - fy) * fw + (x - fx)) * bpp
                r, g, b = px[s], px[s + 1], px[s + 2]
                al = px[s + 3] if bpp == 4 else 255
                o = ((y - cy) * cw + (x - cx)) * 4
                if blend == 0 or al == 255:
                    canvas[o:o + 4] = bytes((r, g, b, al))
                elif al:
                    k = al / 255.0
                    canvas[o] = round(r * k + canvas[o] * (1 - k))
                    canvas[o + 1] = round(g * k + canvas[o + 1] * (1 - k))
                    canvas[o + 2] = round(b * k + canvas[o + 2] * (1 - k))
                    canvas[o + 3] = 255
        if idx % a.every == 0:
            shots.append(bytes(canvas))
        if saved is not None:
            canvas[:] = saved
        elif dispose == 1:
            canvas[:] = bytes(len(canvas))
    sw = cw * len(shots) + 4 * (len(shots) - 1)
    rows = []
    for y in range(ch):
        row = bytearray()
        for i, sh in enumerate(shots):
            if i:
                row += b"\xff\xff\xff\xff" * 4
            row += sh[y * cw * 4:(y + 1) * cw * 4]
        rows.append(b"\x00" + bytes(row))
    out = a.out or a.apng.rsplit(".", 1)[0] + "_preview.png"
    png = SIG + chunk(b"IHDR", struct.pack(">IIBBBBB", sw, ch, 8, 6, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b"")
    open(out, "wb").write(png)
    print(f"{len(frames)} frames replayed, {len(shots)} snapshots (every {a.every}), crop {cx},{cy},{cw},{ch} -> {out}")


if __name__ == "__main__":
    main()
