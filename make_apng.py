"""Still to Loop: turn a still + a few variant images into a looping APNG cinemagraph.

Usage:
  python make_apng.py <folder> [options]

Inputs: by default base.* + key_*.* (a horde_anim.py run); otherwise every image in the folder,
sorted by name, first = the still. Or pass --inputs a.png,b.png,...
Options:
  --mask full | auto:N | rects:x,y,w,h;x,y,w,h | mask.png   what moves (default full)
  --feather PX   soft mask edge (default 12)      --width PX  output width (default 480)
  --steps N      frames per keyframe change (default 8)   --fps N  playback speed (default 16)
  --max-mb MB    size limit; steps, then width, shrink until the file fits (default 9.5,
                 because platforms reject animated uploads that are not APNG under 10 MB)
  --out NAME     output file (default loop.png)
Needs: Python 3.8+ and Godot 4 on PATH (headless). No Pillow, numpy or ffmpeg.

How it stays fast and small:
- Godot only decodes and resizes the images and builds the mask (key_NN.rgba, mask.raw).
- Frame 0 is the full still. Every later frame is a crop of the moving box: the next keyframe's
  colour where the mask is set (zeroed elsewhere, so it compresses to almost nothing) with alpha
  = mask x a_k, drawn OVER the canvas and kept (dispose NONE). The alpha steps are chosen so the
  canvas reaches the eased mix A*(1-t_k) + B*t_k: a_k = (t_k - t_(k-1)) / (1 - t_(k-1)).
  So no per-pixel maths in Python: only bytes.translate, slicing and one big-int AND per key.
Older outputs are kept with a _prev suffix (never deleted).
"""
import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import time
import zlib

SIG = b"\x89PNG\r\n\x1a\n"
HERE = os.path.dirname(os.path.abspath(__file__))
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")
SKIP = ("_prev", "loop", "sheet", "mask", "frame_")


def chunk(typ, data):
    return struct.pack(">I", len(data)) + typ + data + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)


def read_chunks(blob):
    if blob[:8] != SIG:
        raise ValueError("not a PNG")
    pos, out = 8, []
    while pos < len(blob):
        ln = struct.unpack(">I", blob[pos:pos + 4])[0]
        typ, data = blob[pos + 4:pos + 8], blob[pos + 8:pos + 8 + ln]
        if zlib.crc32(typ + data) & 0xFFFFFFFF != struct.unpack(">I", blob[pos + 8 + ln:pos + 12 + ln])[0]:
            raise ValueError(f"bad CRC in {typ!r}")
        out.append((typ, data))
        pos += 12 + ln
    return out


def keep_old(path):
    """Move an existing file/folder aside instead of deleting it."""
    if not os.path.exists(path):
        return
    base, ext = os.path.splitext(path) if os.path.isfile(path) else (path, "")
    dest = f"{base}_prev{ext}"
    if os.path.exists(dest):
        dest = f"{base}_prev_{time.strftime('%Y%m%d_%H%M%S')}{ext}"
    os.replace(path, dest)


def ease(t):
    return t * t * (3.0 - 2.0 * t)


def idat(raw, w, h, bpp=4):
    """PNG image data, filter 0 on every row (fast; zeroed areas still compress well)."""
    stride = w * bpp
    rows = b"".join(b"\x00" + raw[y * stride:(y + 1) * stride] for y in range(h))
    return zlib.compress(rows, 9)


def crop(buf, w, box, bpp):
    x0, y0, bw, bh = box
    return b"".join(buf[((y * w) + x0) * bpp:((y * w) + x0 + bw) * bpp] for y in range(y0, y0 + bh))


def bbox(mask, w, h, floor=2):
    hit = bytes(0 if v <= floor else 1 for v in range(256))
    x0, x1, y0, y1 = w, -1, h, -1
    for y in range(h):
        row = mask[y * w:(y + 1) * w].translate(hit)
        a = row.find(1)
        if a < 0:
            continue
        x0, x1 = min(x0, a), max(x1, row.rfind(1))
        y0 = min(y0, y)
        y1 = y
    return None if x1 < 0 else (x0, y0, x1 - x0 + 1, y1 - y0 + 1)


def run_godot(inputs, work, width, mask, feather):
    keep_old(work)
    os.makedirs(work)
    list_file = os.path.join(work, "inputs.txt")
    with open(list_file, "w", encoding="utf-8") as fh:
        fh.write("\n".join(p.replace("\\", "/") for p in inputs))
    godot = shutil.which("godot") or shutil.which("godot4")
    if not godot:
        sys.exit("Godot 4 not found on PATH")
    r = subprocess.run([godot, "--headless", "-s", os.path.join(HERE, "frames_godot.gd"), "--",
                        list_file.replace("\\", "/"), work.replace("\\", "/"), str(width), mask, str(feather)],
                       capture_output=True, text=True, timeout=900)
    if r.returncode != 0 or not os.path.exists(os.path.join(work, "info.json")):
        sys.exit("Godot failed:\n" + (r.stdout or "")[-600:] + (r.stderr or "")[-800:])
    info = json.load(open(os.path.join(work, "info.json"), encoding="utf-8"))
    w, h, n = info["w"], info["h"], info["keyframes"]
    keys = [open(os.path.join(work, f"key_{i:02d}.rgba"), "rb").read() for i in range(n)]
    m = open(os.path.join(work, "mask.raw"), "rb").read()
    soft_path = os.path.join(work, "mask_soft.raw")
    if os.path.exists(soft_path):
        m = bytes(map(max, m, open(soft_path, "rb").read()))
    gray = b"".join(b"\x00" + m[y * w:(y + 1) * w] for y in range(h))
    with open(os.path.join(work, "mask.png"), "wb") as fh:  # final mask, to check what moves
        fh.write(SIG + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0)) +
                 chunk(b"IDAT", zlib.compress(gray, 9)) + chunk(b"IEND", b""))
    return w, h, keys, m


def build(w, h, keys, mask, steps, fps):
    """Return the APNG bytes and the moving box."""
    box = (0, 0, w, h) if min(mask) == 255 else bbox(mask, w, h)
    if box is None:
        sys.exit("mask is empty: nothing would move")
    bw, bh = box[2], box[3]
    mcrop = crop(mask, w, box, 1)
    on = mcrop.translate(bytes([0] + [1] * 255))
    keep = int.from_bytes(b"".join((b"\x00\x00\x00\x00", b"\xff\xff\xff\x00")[v] for v in on), "big")
    nbytes = bw * bh * 4
    over = []  # per key: colour inside the mask, zero outside, alpha filled per frame
    for k in keys:
        rgb = (int.from_bytes(crop(k, w, box, 4), "big") & keep).to_bytes(nbytes, "big")
        over.append(bytearray(rgb))
    n_frames = 1 + len(keys) * steps
    parts = [SIG, chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)),
             chunk(b"acTL", struct.pack(">II", n_frames, 0)),
             chunk(b"fcTL", struct.pack(">IIIIIHHBB", 0, w, h, 0, 0, 1, fps, 0, 0)),
             chunk(b"IDAT", idat(keys[0], w, h))]
    seq = 1
    for s in range(len(keys)):
        target = over[(s + 1) % len(keys)]
        prev_t = 0.0
        for k in range(1, steps + 1):
            t = ease(k / steps)
            a = (t - prev_t) / (1.0 - prev_t)
            prev_t = t
            target[3::4] = mcrop.translate(bytes(min(255, round(v * a)) for v in range(256)))
            parts.append(chunk(b"fcTL", struct.pack(">IIIIIHHBB", seq, bw, bh, box[0], box[1], 1, fps, 0, 1)))
            parts.append(chunk(b"fdAT", struct.pack(">I", seq + 1) + idat(bytes(target), bw, bh)))
            seq += 2
    parts.append(chunk(b"IEND", b""))
    return b"".join(parts), box, n_frames


def verify(blob):
    chunks = read_chunks(blob)
    n_frames, plays = struct.unpack(">II", next(d for t, d in chunks if t == b"acTL"))
    fctl = [d for t, d in chunks if t == b"fcTL"]
    seqs = [struct.unpack(">I", d[:4])[0] for t, d in chunks if t in (b"fcTL", b"fdAT")]
    assert chunks[0][0] == b"IHDR" and chunks[-1][0] == b"IEND", "bad chunk order"
    assert len(fctl) == n_frames, "fcTL count != acTL"
    assert seqs == list(range(len(seqs))), "sequence numbers not contiguous"
    return n_frames, plays


def pick_inputs(folder, inputs):
    if inputs:
        return [os.path.abspath(p) for p in inputs.split(",")]
    files = sorted(f for f in os.listdir(folder) if f.lower().endswith(IMG_EXT))
    horde = [f for f in files if f.startswith("base.")] + [f for f in files if f.startswith("key_")]
    chosen = horde if len(horde) >= 2 else [f for f in files if not any(s in f.lower() for s in SKIP)]
    return [os.path.join(folder, f) for f in chosen]


def main():
    ap = argparse.ArgumentParser(description="Heartlight Loop Maker (APNG cinemagraphs)")
    ap.add_argument("folder")
    ap.add_argument("--inputs", default="")
    ap.add_argument("--mask", default="full")
    ap.add_argument("--feather", type=int, default=12)
    ap.add_argument("--width", type=int, default=480)
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--fps", type=int, default=16)
    ap.add_argument("--max-mb", type=float, default=9.5)
    ap.add_argument("--out", default="loop.png")
    a = ap.parse_args()
    t0 = time.time()
    folder = os.path.abspath(a.folder)
    inputs = pick_inputs(folder, a.inputs)
    if len(inputs) < 2:
        sys.exit("need at least 2 images (a still + 1 variant)")
    mask = os.path.abspath(a.mask).replace("\\", "/") if os.path.exists(a.mask) else a.mask
    work = os.path.join(folder, f"frames_{os.path.splitext(a.out)[0]}")
    width, steps, limit = a.width, a.steps, int(a.max_mb * 1e6)
    w, h, keys, m = run_godot(inputs, work, width, mask, a.feather)
    t1 = time.time()
    while True:
        blob, box, n = build(w, h, keys, m, steps, a.fps)
        if len(blob) <= limit:
            break
        print(f"  {len(blob) / 1e6:.2f} MB at width {width}, steps {steps}: over {a.max_mb} MB, shrinking")
        if steps > 3:
            steps -= 2
        elif width > 240:
            width = int(width * 0.85)
            w, h, keys, m = run_godot(inputs, work, width, mask, a.feather)
        else:
            sys.exit("cannot get under the size limit; use a smaller mask or fewer keyframes")
    nf, plays = verify(blob)
    out_path = os.path.join(folder, a.out)
    keep_old(out_path)
    with open(out_path + ".tmp", "wb") as fh:
        fh.write(blob)
    os.replace(out_path + ".tmp", out_path)
    print(f"APNG ok: {out_path}\n  {w}x{h}, {nf} frames, {a.fps} fps, {nf / a.fps:.2f} s loop, "
          f"plays {'forever' if plays == 0 else plays}, moving box {list(box)}, steps {steps}, "
          f"{len(blob) / 1e6:.2f} MB (limit {a.max_mb}), decode {t1 - t0:.1f} s, frames {time.time() - t1:.1f} s")


if __name__ == "__main__":
    main()
