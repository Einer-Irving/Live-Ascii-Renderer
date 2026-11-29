import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps

W, H = 1024, 576
BUILD = Path(__file__).resolve().parent / "build"

ap = argparse.ArgumentParser()
ap.add_argument("image", type=Path)
ap.add_argument("--mode", choices=["crop", "pad"], default="crop",
                help="crop = fill the 1024x576 frame (default); pad = keep whole photo, black bars")
ap.add_argument("--focus-x", type=float, default=0.5, help="0=left .. 1=right (crop mode)")
ap.add_argument("--focus-y", type=float, default=0.35, help="0=top .. 1=bottom (crop mode)")
args = ap.parse_args()

img = ImageOps.exif_transpose(Image.open(args.image)).convert("RGB")
if args.mode == "crop":
    out = ImageOps.fit(img, (W, H), Image.LANCZOS, centering=(args.focus_x, args.focus_y))
else:
    out = ImageOps.pad(img, (W, H), Image.LANCZOS, color=(0, 0, 0))

BUILD.mkdir(exist_ok=True)
out.save(BUILD / "prepared.png")

grid = out.copy()
d = ImageDraw.Draw(grid)
for x in range(0, W, 50):
    major = x % 100 == 0
    d.line([(x, 0), (x, H)], fill=(255, 60, 60) if major else (90, 90, 255), width=1)
    if major:
        d.text((x + 2, 2), str(x), fill=(255, 255, 0))
for y in range(0, H, 50):
    major = y % 100 == 0
    d.line([(0, y), (W, y)], fill=(255, 60, 60) if major else (90, 90, 255), width=1)
    if major:
        d.text((2, y + 2), str(y), fill=(255, 255, 0))
grid.save(BUILD / "grid.png")
print(f"Wrote {BUILD / 'prepared.png'} and {BUILD / 'grid.png'}")
print("Open grid.png and note coordinates for landmarks.json")
