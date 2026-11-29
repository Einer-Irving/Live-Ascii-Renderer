import argparse
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
except ImportError as e:
    sys.exit(f"Missing package: {e.name}. Run:  pip install Pillow numpy opencv-python")

DEFAULT_RAMP = " .,:;-~=+*!?#%@08&$"   # same ramp as portrait-data.js
TINT_BGR = (255, 244, 236)              # rgb(236, 244, 255), the portrait's cool white

FONT_PATHS = (
    "C:/Windows/Fonts/consola.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",   # Debian / Ubuntu
    "/usr/share/fonts/TTF/DejaVuSansMono.ttf",               # Arch
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    "/usr/share/fonts/liberation/LiberationMono-Regular.ttf",
    "DejaVuSansMono.ttf",
)


def load_font(size):
    for p in FONT_PATHS:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    print("[warn] no monospace font found; spacing may look uneven. "
          "Install DejaVu Sans Mono (Linux: fonts-dejavu-core / ttf-dejavu).")
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def build_atlas(ramp, font_size):
    """Pre-render every ramp character once. Returns (atlas[n, ch, cw], cw, ch)."""
    font = load_font(font_size)
    cw = max(1, int(round(font.getlength("M"))))
    try:
        ascent, descent = font.getmetrics()
        ch = ascent + descent
    except Exception:
        ch = int(round(font_size * 1.2))
    atlas = np.zeros((len(ramp), ch, cw), np.uint8)
    for i, c in enumerate(ramp):
        img = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(img).text((0, 0), c, font=font, fill=255)
        atlas[i] = np.asarray(img)
    return atlas, cw, ch


def make_lut(n, lo, hi, gamma, invert):
    """Map every gray value 0..255 to a ramp index 0..n-1."""
    v = (np.arange(256, dtype=np.float32) - lo) / max(1.0, hi - lo)
    v = np.clip(v, 0, 1) ** gamma
    idx = np.rint(v * (n - 1)).astype(np.int32)
    return (n - 1 - idx if invert else idx).astype(np.intp)


def find_levels(cap, total):
    if total <= 0:
        return 0.0, 255.0
    vals = []
    for k in range(24):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(total * (k + 0.5) / 24))
        ok, frame = cap.read()
        if not ok:
            continue
        g = cv2.cvtColor(cv2.resize(frame, (96, 54)), cv2.COLOR_BGR2GRAY)
        vals.append(g.ravel())
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    if not vals:
        return 0.0, 255.0
    allv = np.concatenate(vals)
    lo, hi = np.percentile(allv, [2, 98])
    if hi - lo < 24:            
        return 0.0, 255.0
    return float(lo), float(hi)


def render_frame(frame, cols, rows, atlas, cw, ch, lut, color):
    small = cv2.resize(frame, (cols, rows), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    glyphs = atlas[lut[gray]]                                  # (rows, cols, ch, cw)
    alpha = glyphs.transpose(0, 2, 1, 3).reshape(rows * ch, cols * cw)
    if color:
        mx = small.max(axis=2, keepdims=True).astype(np.float32)
        boost = np.clip(255.0 / np.maximum(mx, 64.0), 1.0, 4.0)  # keep hue, lift brightness
        tinted = np.clip(small.astype(np.float32) * boost, 0, 255).astype(np.uint8)
        cell = cv2.resize(tinted, (cols * cw, rows * ch), interpolation=cv2.INTER_NEAREST)
        out = (cell.astype(np.uint16) * alpha[..., None] // 255).astype(np.uint8)
    else:
        tint = np.array(TINT_BGR, np.uint16)
        out = (alpha[..., None].astype(np.uint16) * tint // 255).astype(np.uint8)
    h, w = out.shape[:2]
    if h % 2 or w % 2:                                         # H.264 needs even sizes
        out = np.pad(out, ((0, h % 2), (0, w % 2), (0, 0)))
    return out


def mux_with_ffmpeg(silent, source, output, seconds):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent)]
    if seconds:
        cmd += ["-t", str(seconds)]
    cmd += ["-i", str(source), "-map", "0:v:0", "-map", "1:a:0?",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(output)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print("[warn] ffmpeg failed, keeping the silent version:\n", res.stderr.strip())
        return False
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("-o", "--output", type=Path)
    ap.add_argument("--cols", type=int, default=160)
    ap.add_argument("--font-size", type=int, default=14)
    ap.add_argument("--color", action="store_true")
    ap.add_argument("--invert", action="store_true")
    ap.add_argument("--gamma", type=float, default=1.0)
    ap.add_argument("--ramp", type=str, default=DEFAULT_RAMP)
    ap.add_argument("--fps", type=float)
    ap.add_argument("--max-seconds", type=float)
    ap.add_argument("--no-auto-levels", action="store_true")
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args()

    if not args.video.is_file():
        sys.exit(f"File not found: {args.video}")
    if len(args.ramp) < 2:
        sys.exit("--ramp needs at least 2 characters")
    if args.cols < 8:
        sys.exit("--cols must be at least 8")

    cap = cv2.VideoCapture(str(args.video))
    if not cap.isOpened():
        sys.exit("Could not open that video. Try an .mp4 (H.264), .webm or .mov file.")
    src_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    src_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if src_w <= 0 or src_h <= 0:
        sys.exit("The video has no readable picture.")

    fps = min(args.fps, src_fps) if args.fps else src_fps
    atlas, cw, ch = build_atlas(args.ramp, args.font_size)
    rows = max(1, int(round(args.cols * (src_h / src_w) * (cw / ch))))

    lo, hi = (0.0, 255.0) if args.no_auto_levels else find_levels(cap, total)
    lut = make_lut(len(args.ramp), lo, hi, args.gamma, args.invert)

    out_path = args.output or args.video.with_name(args.video.stem + "_ascii.mp4")
    out_w = args.cols * cw + (args.cols * cw) % 2
    out_h = rows * ch + (rows * ch) % 2

    print(f"Source : {src_w}x{src_h} @ {src_fps:.2f} fps, {total if total > 0 else '?'} frames")
    print(f"Grid   : {args.cols} x {rows} characters -> {out_w}x{out_h} px @ {fps:.2f} fps")

    if args.preview:
        if total > 0:
            cap.set(cv2.CAP_PROP_POS_FRAMES, total // 4)
        ok, frame = cap.read()
        if not ok:
            sys.exit("Could not read a frame for the preview.")
        img = render_frame(frame, args.cols, rows, atlas, cw, ch, lut, args.color)
        png = out_path.with_name(out_path.stem + "_preview.png")
        cv2.imwrite(str(png), img)
        print("Wrote preview:", png)
        return

    ffmpeg = shutil.which("ffmpeg")
    tmp_dir = Path(tempfile.mkdtemp(prefix="ascii_video_"))
    silent = tmp_dir / "silent.mp4"
    writer = cv2.VideoWriter(str(silent), cv2.VideoWriter_fourcc(*"mp4v"), fps, (out_w, out_h))
    if not writer.isOpened():
        shutil.rmtree(tmp_dir, ignore_errors=True)
        sys.exit("Could not create the output video (OpenCV has no mp4 writer here).")

    limit = int(args.max_seconds * src_fps) if args.max_seconds else None
    step = fps / src_fps
    acc, read, written = 0.0, 0, 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok or (limit is not None and read >= limit):
                break
            read += 1
            acc += step
            if acc < 1.0 - 1e-9:
                continue
            acc -= 1.0
            writer.write(render_frame(frame, args.cols, rows, atlas, cw, ch, lut, args.color))
            written += 1
            if written % 10 == 0:
                pct = f"{100 * read / min(total, limit or total):5.1f}%" if total > 0 else f"{read} frames"
                print(f"\rConverting... {pct}", end="", flush=True)
    finally:
        writer.release()
        cap.release()
    print(f"\rConverted {written} frames.          ")

    if written == 0:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        sys.exit("No frames were converted.")

    if ffmpeg and mux_with_ffmpeg(silent, args.video, out_path, args.max_seconds):
        print("Wrote (H.264 + original audio):", out_path)
    else:
        shutil.move(str(silent), str(out_path))
        print("Wrote (silent):", out_path)
        if not ffmpeg:
            print("Tip: install ffmpeg to keep the sound and get a more compatible file.\n"
                  "  Windows: winget install ffmpeg   Debian/Ubuntu: sudo apt install ffmpeg"
                  "   Arch: sudo pacman -S ffmpeg")
    shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
