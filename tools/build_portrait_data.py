"""Generate portrait-data.js from build/prepared.png + tools/landmarks.json.

Usage (Windows):  py tools\build_portrait_data.py
Usage (Linux):    python3 tools/build_portrait_data.py
Needs: pip install Pillow numpy
"""
import json, math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"
IMG_PATH = BUILD / "prepared.png"
LM_PATH = HERE / "landmarks.json"
OUT_JS = HERE.parent / "portrait-data.js"

COLS, ROWS = 220, 92
W, H = 1024, 576
CW, CH = W / COLS, H / ROWS

R_HAIR, R_FACE, R_EYE_L, R_EYE_R, R_BINDI, R_HAND, R_BODY = 1, 2, 3, 4, 5, 6, 7

lm = json.loads(LM_PATH.read_text(encoding="utf-8"))
FACE_POLY = [tuple(p) for p in lm["face_poly"]]
EYE_L = dict(lm["eye_left"]);  EYE_R = dict(lm["eye_right"])
BINDI = lm.get("bindi")
HAND_POLY = [tuple(p) for p in lm.get("hand_poly") or []]
BODY_POLYS = [[tuple(p) for p in poly] for poly in lm.get("body_polys") or []]
# Optional: cells whose centre is outside this polygon are dropped (removes a bright background).
SUBJECT = [tuple(p) for p in lm.get("subject_poly") or []]
# Optional: outside the face, drop cells brighter than this (bright wall/pillow bleeding in).
BG_CUT = lm.get("bg_lum_cut")
# Optional: circles {"cx","cy","r"} where the cut above is skipped (e.g. an earring).
KEEP_BRIGHT = lm.get("keep_bright") or []
FACE_GAIN = float(lm.get("face_local_contrast", 1.6))
# Optional (written by auto_portrait.py): hair = inside the head ellipse and above body_below_y,
# everything else outside the face = body/clothes.
HEAD_ELL = lm.get("head_ellipse")
BODY_BELOW_Y = lm.get("body_below_y")

# The hair logic below was tuned on the original portrait. Map your image into
# that "original space" using the face polygon so the same rules still apply.
ORIG_FACE_TOP, ORIG_FACE_H, ORIG_CX = 82.0, 284.0, 622.0
f_ys = [p[1] for p in FACE_POLY]; f_xs = [p[0] for p in FACE_POLY]
FACE_TOP = min(f_ys)
S = max(1e-6, (max(f_ys) - FACE_TOP) / ORIG_FACE_H)          # scale vs original
FCX = (min(f_xs) + max(f_xs)) / 2
fc = lm.get("face_center") or [FCX, FACE_TOP + (222 - 82) * S]

def to_orig(x, y):
    return (x - FCX) / S + ORIG_CX, (y - FACE_TOP) / S + ORIG_FACE_TOP

def point_in_poly(x, y, poly):
    inside = False
    n = len(poly)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]; xj, yj = poly[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-9) + xi):
            inside = not inside
        j = i
    return inside

def dist_to_poly_edges(x, y, poly):
    min_d = 1e9
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 < 1e-9:
            d = math.hypot(x - x1, y - y1)
        else:
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / l2))
            d = math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))
        min_d = min(min_d, d)
    return min_d

def eye_local_coords(x, y, eye):
    dx, dy = x - eye["cx"], y - eye["cy"]
    ct, st = math.cos(eye["tilt"]), math.sin(eye["tilt"])
    u = (dx * ct + dy * st) / eye["rx"]
    v = (-dx * st + dy * ct) / eye["ry"]
    if abs(u) >= 1.0:
        return None
    max_v = (1.0 - u * u) ** 0.70
    if abs(v) <= max_v:
        return (u, v / (max_v + 1e-6), max_v)
    return None

def load_font(size):
    for p in ("C:/Windows/Fonts/consola.ttf",
              "/System/Library/Fonts/Menlo.ttc",
              "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
              "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
              "DejaVuSansMono.ttf"):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()

if not IMG_PATH.exists():
    raise SystemExit("Run prepare_image.py first (build/prepared.png missing).")

base = Image.open(IMG_PATH).convert("RGB")
if base.size != (W, H):
    raise SystemExit(f"prepared.png must be {W}x{H}, got {base.size}. Re-run prepare_image.py.")
img = base.convert("L")
smooth = img.filter(ImageFilter.GaussianBlur(radius=1.7))
raw_arr = np.array(img, dtype=float)
sm_arr = np.array(smooth, dtype=float)

# Local-contrast enhanced luminance (brings out lips, brows, nostrils, fabric folds)
big_arr = np.array(img.filter(ImageFilter.GaussianBlur(radius=12)), dtype=float)
enh_arr = np.clip(0.5 * sm_arr + 0.5 * raw_arr + FACE_GAIN * (sm_arr - big_arr), 0, 255)
_fm = Image.new("L", (W, H), 0)
ImageDraw.Draw(_fm).polygon(FACE_POLY, fill=255)
_fm = np.array(_fm) > 0
P_LO, P_HI = np.percentile(enh_arr[_fm], (3, 99))
P_HI = max(P_HI, P_LO + 1.0)

RAMP = " .,:;-~=+*!?#%@08&$"
cells = []
mask_img = base.copy()
mdraw = ImageDraw.Draw(mask_img)
prev = Image.new("RGB", (1280, 720), (0, 0, 0))
pdraw = ImageDraw.Draw(prev)
font = load_font(int(720 / ROWS * 1.08))
sx_p, sy_p = 1280 / COLS, 720 / ROWS
region_counts = {i: 0 for i in range(1, 8)}

for r in range(ROWS):
    y0, y1 = int(r * CH), max(int(r * CH) + 1, int((r + 1) * CH))
    cy = (r + 0.5) * CH
    for c in range(COLS):
        x0, x1 = int(c * CW), max(int(c * CW) + 1, int((c + 1) * CW))
        cx = (c + 0.5) * CW

        val_sm = sm_arr[y0:y1, x0:x1].mean()
        val_raw = raw_arr[y0:y1, x0:x1].mean()
        val_p90 = np.percentile(raw_arr[y0:y1, x0:x1], 90)
        raw_v = 0.50 * val_sm + 0.35 * val_raw + 0.15 * val_p90

        raw_e = enh_arr[y0:y1, x0:x1].mean()

        el = eye_local_coords(cx, cy, EYE_L)
        er = eye_local_coords(cx, cy, EYE_R)
        bd = (((cx - BINDI["cx"]) / BINDI["rx"]) ** 2 + ((cy - BINDI["cy"]) / BINDI["ry"]) ** 2) if BINDI else 9.0

        extra = {}
        if el is not None:
            region = R_EYE_L; extra = {"u": round(el[0], 3), "v": round(el[1], 3), "mv": round(el[2], 3)}
        elif er is not None:
            region = R_EYE_R; extra = {"u": round(er[0], 3), "v": round(er[1], 3), "mv": round(er[2], 3)}
        elif bd <= 1.0:
            region = R_BINDI
        elif point_in_poly(cx, cy, HAND_POLY):
            region = R_HAND
        elif point_in_poly(cx, cy, FACE_POLY):
            region = R_FACE
        elif any(point_in_poly(cx, cy, p) for p in BODY_POLYS):
            region = R_BODY
        elif BODY_BELOW_Y is not None and (
                cy > BODY_BELOW_Y or (HEAD_ELL and
                ((cx - HEAD_ELL["cx"]) / HEAD_ELL["rx"]) ** 2 + ((cy - HEAD_ELL["cy"]) / HEAD_ELL["ry"]) ** 2 > 1.0)):
            region = R_BODY
        else:
            region = R_HAIR

        if SUBJECT and region not in (R_EYE_L, R_EYE_R) and not point_in_poly(cx, cy, SUBJECT):
            continue

        if (BG_CUT is not None and region in (R_HAIR, R_BODY, R_HAND) and raw_v > BG_CUT
                and not any(math.hypot(cx - k["cx"], cy - k["cy"]) <= k["r"] for k in KEEP_BRIGHT)):
            continue

        if region == R_HAIR:
            v = max(0.0, (raw_e - 3.0) * 2.2)
            v = min(255.0, (v / 255.0) ** 0.84 * 255.0) if v > 0 else 0.0
            threshold = 10.5
        elif region in (R_EYE_L, R_EYE_R):
            t = min(1.0, max(0.0, (raw_e - P_LO) / (P_HI - P_LO)))
            v = 14.0 + 235.0 * t ** 1.25; threshold = -1.0
        elif region == R_BINDI:
            v = min(255.0, max(0.0, (raw_v - 18.0) * 0.9)); threshold = 28.0
        elif region == R_FACE:
            t = min(1.0, max(0.0, (raw_e - P_LO) / (P_HI - P_LO)))
            v = 14.0 + 235.0 * t ** 1.25; threshold = 12.0
        else:
            v = min(255.0, max(0.0, (raw_e - 4.0) * 1.9)); threshold = 12.0

        if v < threshold:
            continue

        hw, hs, hz = 0.0, 0, 0
        if region == R_HAIR:
            ux, uy = to_orig(cx, cy)             # original-space coords
            d_face = dist_to_poly_edges(cx, cy, FACE_POLY) / S
            w_dist = min(1.0, d_face / 85.0)
            w_vert = min(1.0, max(0.0, (uy - 22.0) / 240.0))
            hw = max(0.08, min(1.0, 0.25 * w_dist + 0.75 * (w_dist ** 0.65) * (0.38 + 0.62 * w_vert)))
            if uy > 340:
                hw = min(1.0, hw * 1.18)

            if uy < 95 and 460 < ux < 710:
                hz = 0; hs = int((ux - 460) / 32) % 8
            elif ux <= 575:
                hz = 3 if (uy > 350 and ux > 340) else 1
                hs = int(((ux + math.sin(uy * 0.014) * 28.0) - 280) / 34.0) % 10
            else:
                hz = 4 if uy > 300 else 2
                hs = (10 + int(((ux - 650) + math.sin(uy * 0.016 + 1.2) * 20.0) / 28.0)) % 16

            outer_c = max(0, c - 2) if ux < 610 else min(COLS - 1, c + 2)
            ox0, ox1 = int(outer_c * CW), int((outer_c + 1) * CW)
            extra["edge"] = 1 if sm_arr[y0:y1, ox0:ox1].mean() < 8.0 and uy > 45 else 0

        idx = 0 if v < 10 else min(len(RAMP) - 1, max(1, int((v / 255.0) ** 0.90 * (len(RAMP) - 1))))
        lum = int(min(255, 0 if v < 10 else (50 + v * 0.82)))

        if region in (R_EYE_L, R_EYE_R):
            u_int, v_int = int(round(extra["u"] * 100)), int(round(extra["v"] * 100))
        else:
            u_int, v_int = extra.get("edge", 0), 0

        cells.append([c, r, idx, lum, region, int(round(hw * 100)), hs, hz, u_int, v_int])
        region_counts[region] += 1

        if idx > 0:
            pdraw.text((c * sx_p, r * sy_p), RAMP[idx], fill=(lum, lum, lum), font=font)
        colors = {R_HAIR: (40, 140, 255) if hz in (0, 1, 2) else (0, 220, 220), R_FACE: (255, 200, 80),
                  R_EYE_L: (80, 255, 110), R_EYE_R: (80, 255, 110), R_BINDI: (255, 40, 80),
                  R_HAND: (230, 110, 255), R_BODY: (170, 170, 170)}
        if idx > 0 or region in (R_EYE_L, R_EYE_R):
            mdraw.rectangle([x0, y0, x0 + 3, y0 + 4], fill=colors[region])

BUILD.mkdir(exist_ok=True)
prev.save(BUILD / "ascii_preview.png")
mask_img.save(BUILD / "mask_preview.png")

def rel_eye(e):
    return {"cx": e["cx"] / W, "cy": e["cy"] / H, "rx": e["rx"] / W, "ry": e["ry"] / H}

payload = {
    "cols": COLS, "rows": ROWS, "srcW": W, "srcH": H, "ramp": RAMP,
    "faceCenter": [fc[0] / W, fc[1] / H],
    "eyes": {"left": rel_eye(EYE_L), "right": rel_eye(EYE_R)},
    "cells": cells,
}
with open(OUT_JS, "w", encoding="utf-8", newline="\n") as f:
    f.write("// Auto-generated ASCII portrait data (220x92 grid)\n")
    f.write("window.PORTRAIT_DATA = ")
    json.dump(payload, f, separators=(",", ":"))
    f.write(";\n")

print("Total cells exported:", len(cells))
print("Region breakdown:", region_counts)
print("Wrote", OUT_JS, f"({OUT_JS.stat().st_size / 1024:.1f} KB)")
print("Check build/mask_preview.png (region colours) and build/ascii_preview.png")
