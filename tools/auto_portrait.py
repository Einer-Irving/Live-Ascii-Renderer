r"""Automatic Living-ASCII-Portrait generator: give it ANY photo with a face.

It detects the face outline + both eyes, removes the background, scales and
positions the head on the 1024x576 canvas, writes landmarks.json, then runs
build_portrait_data.py to produce ../portrait-data.js.

Usage (Windows):  py tools\auto_portrait.py "C:\Users\Nate\Documents\Blip\image.jpg"
Usage (Linux):    python3 tools/auto_portrait.py ~/Documents/Blip/image.jpg

Install (Python 3.9-3.12 recommended):
    pip install Pillow numpy opencv-python "mediapipe==0.10.14"
Detection order: MediaPipe FaceMesh -> OpenCV Haar cascades -> manual (prepare_image.py)."""

import argparse, json, math, os, subprocess, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

W, H = 1024, 576
HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"

# --- FaceMesh landmark index sets -------------------------------------------------
FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378,
             400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21,
             54, 103, 67, 109]
EYE_A = ([33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246], 33, 133)
EYE_B = ([362, 382, 381, 380, 374, 373, 390, 249, 263, 466, 388, 387, 386, 385, 384, 398], 362, 263)


def eye_from_points(pts, c1, c2, scale_min=0.4):
    """pts: Nx2 contour, c1/c2: the two eye corners. Returns eye dict in image px."""
    if c1[0] > c2[0]:
        c1, c2 = c2, c1
    tilt = math.atan2(c2[1] - c1[1], c2[0] - c1[0])
    ct, st = math.cos(tilt), math.sin(tilt)
    cx, cy = float(pts[:, 0].mean()), float(pts[:, 1].mean())
    v = -(pts[:, 0] - cx) * st + (pts[:, 1] - cy) * ct
    rx = math.hypot(c2[0] - c1[0], c2[1] - c1[1]) / 2 * 1.08
    ry = max((v.max() - v.min()) / 2 * 1.3, rx * scale_min)
    return {"cx": cx, "cy": cy, "rx": rx, "ry": ry, "tilt": tilt}


_WARNED = set()
ENGINE_OK = {"mediapipe": False, "opencv": False}


def warn_once(msg):
    if msg not in _WARNED:
        _WARNED.add(msg)
        print("[warn]", msg)


# --- detectors ---------------------------------------------------------------------
def detect_mediapipe(rgb):
    import mediapipe as mp
    if not hasattr(mp, "solutions"):
        warn_once("the installed mediapipe has no legacy 'solutions' API. "
                  'Use Python 3.9-3.12 and: pip install "mediapipe==0.10.14"')
        return None
    ENGINE_OK["mediapipe"] = True
    h, w = rgb.shape[:2]
    with mp.solutions.face_mesh.FaceMesh(static_image_mode=True, max_num_faces=5,
                                         refine_landmarks=True,
                                         min_detection_confidence=0.3) as fm:
        res = fm.process(rgb)
    if not res.multi_face_landmarks:
        return None
    best, best_area = None, -1
    for f in res.multi_face_landmarks:
        pts = np.array([[l.x * w, l.y * h] for l in f.landmark])
        o = pts[FACE_OVAL]
        area = (o[:, 0].max() - o[:, 0].min()) * (o[:, 1].max() - o[:, 1].min())
        if area > best_area:
            best, best_area = pts, area
    pts = best
    ea = eye_from_points(pts[EYE_A[0]], pts[EYE_A[1]], pts[EYE_A[2]])
    eb = eye_from_points(pts[EYE_B[0]], pts[EYE_B[1]], pts[EYE_B[2]])
    left, right = (ea, eb) if ea["cx"] < eb["cx"] else (eb, ea)
    eye_mid_y = (left["cy"] + right["cy"]) / 2
    tilt_line = math.atan2(right["cy"] - left["cy"], right["cx"] - left["cx"])
    upright = bool(eye_mid_y < pts[1][1] < pts[152][1] and abs(tilt_line) < 0.7)
    return {"method": "mediapipe", "face_poly": pts[FACE_OVAL], "eye_left": left,
            "eye_right": right, "mask": None, "upright": upright}


def person_mask(rgb):
    """Person/background mask from MediaPipe selfie segmentation (None if unavailable)."""
    try:
        import mediapipe as mp
        if not hasattr(mp, "solutions"):
            return None
        with mp.solutions.selfie_segmentation.SelfieSegmentation(model_selection=0) as seg:
            return np.asarray(seg.process(rgb).segmentation_mask, dtype=np.float32)
    except Exception as e:
        print("[warn] person segmentation unavailable:", e)
        return None


def orientation_scores(img):
    """Face-detector confidence at 0/90/180/270 deg (sum of the near + far models).
    The landmark mesh happily 'finds' a face even when it is upside-down, so we use
    the detector's confidence to decide which way up the photo is."""
    import mediapipe as mp
    if not hasattr(mp, "solutions"):
        raise ImportError("no legacy mediapipe solutions")
    scores = {}
    for rot in (0, 90, 180, 270):
        im = img if rot == 0 else img.rotate(rot, expand=True)
        rgb = np.asarray(im)
        tot = 0.0
        for ms in (0, 1):
            with mp.solutions.face_detection.FaceDetection(model_selection=ms,
                                                           min_detection_confidence=0.2) as fd:
                r = fd.process(rgb)
            if r.detections:
                tot += max(d.score[0] for d in r.detections)
        scores[rot] = tot
    return scores


def detect_opencv(rgb):
    import cv2
    base = os.path.join(os.path.dirname(cv2.__file__), "data")
    fc = cv2.CascadeClassifier(os.path.join(base, "haarcascade_frontalface_default.xml"))
    ec = cv2.CascadeClassifier(os.path.join(base, "haarcascade_eye.xml"))
    if fc.empty():
        warn_once("OpenCV Haar cascades not found (install 'opencv-python', not the -headless build).")
        return None
    ENGINE_OK["opencv"] = True
    gray = cv2.equalizeHist(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY))
    h, w = gray.shape
    faces = fc.detectMultiScale(gray, 1.1, 5, minSize=(max(40, w // 12), max(40, h // 12)))
    if len(faces) == 0:
        return None
    x, y, fw, fh = max(faces, key=lambda r: r[2] * r[3])
    # Haar box ~ brows..chin; build an oval that also covers the forehead
    ccx, ccy, rx, ry = x + fw / 2, y + 0.42 * fh, 0.52 * fw, 0.62 * fh
    ang = np.linspace(0, 2 * np.pi, 36, endpoint=False)
    oval = np.stack([ccx + rx * np.cos(ang), ccy + ry * np.sin(ang)], 1)
    # eyes: search the upper part of the face box
    roi = gray[y: y + int(0.62 * fh), x: x + fw]
    found = ec.detectMultiScale(roi, 1.1, 4, minSize=(fw // 8, fw // 10))
    cands = [(x + ex + ew / 2, y + ey + eh / 2, ew) for ex, ey, ew, eh in found]
    lefts = [c for c in cands if c[0] < x + fw / 2]
    rights = [c for c in cands if c[0] >= x + fw / 2]
    def mk(c, fallback_cx):
        if c is None:
            cx, cy, ew = fallback_cx, y + 0.38 * fh, fw * 0.26
        else:
            cx, cy, ew = c[0], c[1], c[2] * 0.9
        return {"cx": float(cx), "cy": float(cy), "rx": ew / 2 * 1.1,
                "ry": max(ew * 0.18, 4), "tilt": 0.0}
    L = max(lefts, key=lambda c: c[2]) if lefts else None
    R = max(rights, key=lambda c: c[2]) if rights else None
    left, right = mk(L, x + 0.30 * fw), mk(R, x + 0.70 * fw)
    # keep the eyes level when they were estimated, so a wrong detection can't skew them
    if L is None or R is None or abs(left["cy"] - right["cy"]) > 0.12 * fh:
        cy = (left["cy"] + right["cy"]) / 2 if (L and R) else y + 0.38 * fh
        left["cy"] = right["cy"] = cy
    return {"method": "opencv", "face_poly": oval, "eye_left": left, "eye_right": right, "mask": None, "upright": True}


def border_mask(rgb):
    """Fallback background removal: pixels close to the median border colour are background."""
    h, w = rgb.shape[:2]
    b = max(4, int(0.04 * min(h, w)))
    border = np.concatenate([rgb[:b].reshape(-1, 3), rgb[-b:].reshape(-1, 3),
                             rgb[:, :b].reshape(-1, 3), rgb[:, -b:].reshape(-1, 3)])
    bg = np.median(border, axis=0)
    dist = np.sqrt(((rgb.astype(np.float32) - bg) ** 2).sum(2))
    m = Image.fromarray(((dist > 42) * 255).astype(np.uint8))
    m = m.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(7))
    m = np.asarray(m, dtype=np.float32) / 255.0
    frac = float(m.mean())
    return m if 0.08 < frac < 0.97 else None


def scan(im, method):
    """One detection attempt on one image. Returns a result dict or None."""
    rgb = np.asarray(im)
    res = None
    if method in ("auto", "mediapipe"):
        try:
            res = detect_mediapipe(rgb)
        except ImportError:
            if method == "mediapipe":
                raise
    if res is None and method in ("auto", "opencv"):
        try:
            res = detect_opencv(rgb)
        except ImportError:
            pass
    return res


def face_area(res):
    fp = np.asarray(res["face_poly"])
    return (fp[:, 0].max() - fp[:, 0].min()) * (fp[:, 1].max() - fp[:, 1].min())


def detect(img, method):
    """Find the face. Order: most likely orientation first (handles sideways phone photos),
    then zoomed tiles (small face in a big frame). Returns (image_used, result_or_None)."""
    rots = [0, 90, 270, 180]
    if method != "opencv":
        try:
            sc = orientation_scores(img)
            sc[0] += 0.10                      # prefer the photo as given
            if max(sc.values()) > 0.3:
                rots = sorted(sc, key=lambda r: -sc[r])
        except ImportError:
            pass
    for rot in rots:
        im = img if rot == 0 else img.rotate(rot, expand=True)
        res = scan(im, method)
        if res is not None:
            if rot:
                print(f"[info] photo looked sideways; rotated it {rot} deg")
            return im, res
    # zoom search: slide a window over the picture so a small face becomes big enough
    for frac in (0.55, 0.35):
        ww, wh = int(img.width * frac), int(img.height * frac)
        hits = []
        for ty in np.linspace(0, img.height - wh, 4 if frac < 0.5 else 3):
            for tx in np.linspace(0, img.width - ww, 4 if frac < 0.5 else 3):
                crop = img.crop((int(tx), int(ty), int(tx) + ww, int(ty) + wh))
                res = scan(crop, method)
                if res is not None:
                    hits.append((face_area(res), crop))
        if hits:
            print(f"[info] face was small in the frame; zoomed in (window {int(frac * 100)}%)")
            crop = max(hits, key=lambda h: h[0])[1]
            return crop, scan(crop, method)
    return img, None


# --- main --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", type=Path)
    ap.add_argument("--face-height", type=float, default=0.46)
    ap.add_argument("--face-x", type=float, default=0.5)
    ap.add_argument("--face-y", type=float, default=0.45)
    ap.add_argument("--body-below", type=float, default=0.92)
    ap.add_argument("--no-bg-removal", action="store_true")
    ap.add_argument("--method", choices=["auto", "mediapipe", "opencv"], default="auto")
    ap.add_argument("--no-build", action="store_true")
    a = ap.parse_args()

    img = ImageOps.exif_transpose(Image.open(a.image)).convert("RGB")
    if max(img.size) > 2400:
        img.thumbnail((2400, 2400), Image.LANCZOS)

    img, res = detect(img, a.method)
    if res is None:
        if not any(ENGINE_OK.values()):
            sys.exit("No face detector is usable on this machine. Install one:\n"
                     '  pip install opencv-python "mediapipe==0.10.14"   (Python 3.9-3.12)\n'
                     "or use the manual route: prepare_image.py -> edit landmarks.json -> build_portrait_data.py")
        sys.exit("No face found. Try a clearer, front-facing photo, or use the manual route:\n"
                 "  prepare_image.py -> edit landmarks.json -> build_portrait_data.py")
    print(f"[info] face detected with: {res['method']}")

    fp = np.asarray(res["face_poly"], dtype=float)
    f_top, f_bot = fp[:, 1].min(), fp[:, 1].max()
    f_l, f_r = fp[:, 0].min(), fp[:, 0].max()
    fh_img = f_bot - f_top
    s = a.face_height * H / fh_img
    fcx_img, fcy_img = (f_l + f_r) / 2, (f_top + f_bot) / 2
    ox = a.face_x * W - fcx_img * s
    oy = a.face_y * H - fcy_img * s
    T = lambda x, y: (x * s + ox, y * s + oy)

    nw, nh = max(1, round(img.width * s)), max(1, round(img.height * s))
    img_rs = img.resize((nw, nh), Image.LANCZOS)

    face_c = [list(T(x, y)) for x, y in fp]
    mask_img = None
    if not a.no_bg_removal:
        m = person_mask(np.asarray(img))
        if m is not None:
            m = (m > 0.5).astype(np.float32)
        else:
            m = border_mask(np.asarray(img))
            if m is not None:
                print("[info] background removed using border colour (no person mask available)")
            else:
                print("[warn] background looks busy; could not remove it automatically")
        if m is not None:
            mi = Image.fromarray((m * 255).astype(np.uint8)).resize((nw, nh), Image.BILINEAR)
            mi = mi.point(lambda v: 255 if v > 127 else 0).filter(ImageFilter.MinFilter(3))
            ImageDraw.Draw(mi).polygon([((x - ox), (y - oy)) for x, y in face_c], fill=255)  # keep the face
            mask_img = mi

    canvas = Image.new("RGB", (W, H), (0, 0, 0))
    canvas.paste(img_rs, (round(ox), round(oy)), mask_img)
    BUILD.mkdir(exist_ok=True)
    canvas.save(BUILD / "prepared.png")

    def eye_c(e):
        cx, cy = T(e["cx"], e["cy"])
        return {"cx": round(cx, 1), "cy": round(cy, 1), "rx": round(max(e["rx"] * s, 6), 1),
                "ry": round(max(e["ry"] * s, 5), 1), "tilt": round(e["tilt"], 3)}

    el, er = eye_c(res["eye_left"]), eye_c(res["eye_right"])
    c_top, c_bot = f_top * s + oy, f_bot * s + oy
    c_l, c_r = f_l * s + ox, f_r * s + ox
    face_h_c, face_w_c = c_bot - c_top, c_r - c_l
    mid_x, mid_y = (el["cx"] + er["cx"]) / 2, (el["cy"] + er["cy"]) / 2
    lm = {
        "_help": "Auto-generated by auto_portrait.py. Coordinates are px on the 1024x576 prepared image.",
        "method": res["method"],
        "face_poly": [[round(x, 1), round(y, 1)] for x, y in face_c],
        "eye_left": el, "eye_right": er,
        "bindi": None, "hand_poly": [], "body_polys": [], "subject_poly": [],
        "face_center": [round(mid_x, 1), round(mid_y + 0.056 * face_h_c, 1)],
        "head_ellipse": {"cx": round((c_l + c_r) / 2, 1), "cy": round(c_top + 0.35 * face_h_c, 1),
                         "rx": round(0.70 * face_w_c, 1), "ry": round(1.0 * face_h_c, 1)},
        "body_below_y": round(c_top + a.body_below * face_h_c, 1),
        "face_local_contrast": 2.8,
    }
    (HERE / "landmarks.json").write_text(json.dumps(lm, indent=2), encoding="utf-8")
    print("[info] wrote tools/landmarks.json and tools/build/prepared.png")

    if not a.no_build:
        r = subprocess.run([sys.executable, str(HERE / "build_portrait_data.py")])
        if r.returncode:
            sys.exit(r.returncode)
        print("Done. Open index.html with Live Server (or any static server).")


if __name__ == "__main__":
    main()
