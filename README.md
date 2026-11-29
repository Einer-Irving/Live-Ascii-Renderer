# ✨ Living ASCII Portrait

An interactive, animated ASCII portrait built using HTML, CSS, and JavaScript. It transforms a portrait into a living digital artwork using ASCII characters, cinematic animations, and interactive visual effects.

This project brings a static portrait to life with flowing hair, animated eyes, cursor interactions, and a cinematic zoom effect. You can also swap in **your own photo** and regenerate the whole portrait with a single command, or turn **any video into ASCII art**.

## 🌌 Features

- **ASCII Portrait Rendering** – Converts a portrait into an interactive ASCII character composition.
- **Cinematic Reveal** – Characters gradually appear to reveal the complete portrait.
- **Smooth Face Zoom** – A cinematic camera movement brings the face into focus.
- **Animated Hair** – Flowing hair strands create a subtle sense of movement.
- **Eye Animation** – Animated eyes with blinking and cursor-based gaze interactions.
- **Mouse Interaction** – Cursor movement influences the portrait with displacement and ripple effects.
- **Breathing Effect** – Subtle motion gives the portrait a living appearance.
- **Glow and Shimmer** – Delicate visual effects add depth to the ASCII artwork.
- **Responsive Design** – Canvas adjusts to different screen sizes.
- **Bring Your Own Photo** – Automatic face and eye detection turns any portrait into a living ASCII version.
- **Video to ASCII (Browser)** – Play any video or your webcam as live ASCII art, then record it.
- **Video to ASCII (Python)** – Convert a video file into an ASCII `.mp4` that keeps the original sound.

## 🛠️ Tech Stack

- HTML5
- CSS3
- JavaScript
- HTML Canvas API
- Python 3.9 – 3.12 (optional, for generating your own portrait data)
- Pillow and NumPy (image processing and ASCII generation)
- OpenCV and MediaPipe (automatic face and eye detection, video reading)
- ffmpeg (optional, keeps the sound when converting videos)

## 📁 Project Structure

```text
Living-ASCII-Portrait/
│
├── index.html
├── styles.css
├── portrait-data.js
├── wallpaper.js
├── video.html
├── video.js
├── README.md
├── .gitignore
│
└── tools/
    ├── auto_portrait.py
    ├── prepare_image.py
    ├── build_portrait_data.py
    ├── video_to_ascii.py
    ├── landmarks.json
    ├── requirements.txt
    └── build/
```

### File Description

| File | Description |
|---|---|
| `index.html` | Main HTML structure and canvas element |
| `styles.css` | Full-screen layout and styling |
| `portrait-data.js` | Generated ASCII portrait data (the file the animation reads) |
| `wallpaper.js` | Animation engine, rendering, and interactions |
| `tools/auto_portrait.py` | **Recommended.** Detects the face and eyes in any photo, then builds `portrait-data.js` automatically |
| `tools/prepare_image.py` | Manual route, step 1: fits a photo to the 1024×576 canvas and draws a coordinate grid |
| `tools/build_portrait_data.py` | Reads the prepared image and `landmarks.json`, then generates `portrait-data.js` |
| `video.html` | Video page: plays a video file or webcam as live ASCII, with controls and recording |
| `video.js` | Engine for `video.html` (frame sampling, ASCII drawing, recording) |
| `tools/video_to_ascii.py` | Converts a video file into an ASCII `.mp4` from the command line |
| `tools/landmarks.json` | Face outline, eye positions and region settings used to build the portrait |
| `tools/requirements.txt` | Python dependencies |
| `tools/build/` | Generated preview images (`prepared.png`, `mask_preview.png`, `ascii_preview.png`) |

## 🚀 Getting Started

Follow these steps to run the project locally.

### 1. Clone the Repository

```bash
git clone YOUR_REPOSITORY_URL
```

### 2. Open the Project

- Open Visual Studio Code.
- Select **File → Open Folder**.
- Choose the downloaded project folder.

### 3. Install Live Server

If you haven't already:

- Open the Extensions section in VS Code.
- Search for **Live Server**.
- Install the extension.

### 4. Run the Project

- Open `index.html`.
- Right-click inside the editor.
- Select **Open with Live Server**.

Your project will automatically open in your default browser.

No Live Server? Any local web server works. From the project folder, run:

```bash
# Windows
py -m http.server 8000

# Linux
python3 -m http.server 8000
```

Then open `http://localhost:8000` in your browser.

That's it! Your Living ASCII Portrait is ready to run. ✨

**Note:** Python is only required for generating a new portrait. You don't need it to run the existing project.

## 🖼️ Using Your Own Image

Want to turn a different photo into a living ASCII portrait? The `tools/` folder does everything for you.

### 1. Set Up Python (one time only)

Python **3.9 to 3.12** is recommended. MediaPipe does not support newer versions yet. From the project folder, create a virtual environment and install the dependencies.

**Windows 11 (PowerShell):**

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r tools\requirements.txt
```

**Linux (Debian / Ubuntu based):**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r tools/requirements.txt
```

**Linux (Arch based):**

Arch ships the newest Python, which may be newer than MediaPipe supports. If `python --version` shows 3.13 or higher, install Python 3.12 first (for example the `python312` package from the AUR, or `pyenv`) and create the environment with it:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r tools/requirements.txt
```

If you can only use a newer Python, skip MediaPipe and use `--method opencv` in step 3 (less accurate, but it works).

### 2. Choose a Good Photo

- A clear, front-facing portrait with the face fully visible works best.
- Plain backgrounds give the cleanest result.
- One person per photo. If several faces are found, the largest one is used.

### 3. Generate the Portrait

**Windows 11:**

```powershell
python tools\auto_portrait.py "C:\path\to\your-photo.jpg"
```

**Linux:**

```bash
python3 tools/auto_portrait.py ~/path/to/your-photo.jpg
```

This script will:

1. Detect the face outline and both eyes.
2. Remove the background.
3. Scale and position the head on the 1024×576 canvas.
4. Write `tools/landmarks.json`.
5. Generate a new `portrait-data.js` in the project root.

### 4. Check the Result

Open the generated previews in `tools/build/`:

- `mask_preview.png` – shows the detected regions (hair, face, eyes, body) in colour.
- `ascii_preview.png` – shows a static preview of the ASCII result.

Then refresh `index.html` in your browser (hard refresh with `Ctrl + F5` if you still see the old portrait).

### 5. Tweak If Needed

If the result isn't quite right, run the same command again with one or more options:

| Problem | Fix |
|---|---|
| Face is too small or too big | `--face-height 0.55` (bigger) or `--face-height 0.38` (smaller). Default is `0.46` |
| Face is not centred | `--face-x 0.5 --face-y 0.45`, adjusting each value between `0` and `1` |
| Long hair behaves like clothes | `--body-below 1.3` keeps more of it in the flowing "hair" group |
| Background is left in | Use a plainer background, or try `--method opencv` |
| Original background is wanted | `--no-bg-removal` keeps it |
| Only prepare the image and landmarks | `--no-build` skips generating `portrait-data.js` |

Example:

```bash
python3 tools/auto_portrait.py ~/photo.jpg --face-height 0.52 --body-below 1.3
```

### All Options

| Option | Default | Description |
|---|---|---|
| `--face-height` | `0.46` | Face height as a fraction of the canvas height (zoom) |
| `--face-x` | `0.5` | Horizontal position of the face centre (`0` to `1`) |
| `--face-y` | `0.45` | Vertical position of the face centre (`0` to `1`) |
| `--body-below` | `0.92` | Below this fraction of the face height, anything that isn't face is treated as body / clothes |
| `--method` | `auto` | Detection method: `auto`, `mediapipe` or `opencv` |
| `--no-bg-removal` | off | Keep the original background |
| `--no-build` | off | Only prepare the image and `landmarks.json` |

> **Tip:** The close-up camera framing in `wallpaper.js` was tuned for the original portrait. If the zoom doesn't suit your photo, adjust the `desiredCloseHeight` value in `wallpaper.js`.

## 🔧 Manual Method (If Detection Fails)

If automatic detection can't find a face (for example an illustration, a side profile or a heavily covered face), you can place the landmarks by hand.

### 1. Prepare the Image

**Windows 11:**

```powershell
python tools\prepare_image.py "C:\path\to\your-photo.jpg"
```

**Linux:**

```bash
python3 tools/prepare_image.py ~/path/to/your-photo.jpg
```

Options:

| Option | Description |
|---|---|
| `--mode crop` | Fills the 1024×576 frame (default) |
| `--mode pad` | Keeps the whole photo with black bars |
| `--focus-x`, `--focus-y` | Where to centre the crop (`0` to `1`, crop mode only) |

This creates `tools/build/prepared.png` and `tools/build/grid.png`.

### 2. Read the Coordinates

Open `tools/build/grid.png`. It has a coordinate grid drawn over your photo. Note the pixel positions of:

- The face outline
- The centre and size of each eye

### 3. Edit `tools/landmarks.json`

All coordinates are pixels on the 1024×576 prepared image.

| Field | Description |
|---|---|
| `face_poly` | List of `[x, y]` points tracing the face outline |
| `eye_left`, `eye_right` | Eye centre `cx`, `cy`, radii `rx`, `ry` and `tilt` (radians) |
| `face_center` | `[x, y]` centre of the face |
| `bindi` | Optional forehead mark, or `null` |
| `hand_poly`, `body_polys` | Optional outlines for a hand or clothing, or empty lists |
| `subject_poly` | Optional outline of the subject. Cells outside it are removed (clears a bright background) |
| `head_ellipse`, `body_below_y` | Split between hair and body / clothes |
| `face_local_contrast` | Contrast boost on the face (default `1.6`) |

### 4. Build the Portrait Data

**Windows 11:**

```powershell
python tools\build_portrait_data.py
```

**Linux:**

```bash
python3 tools/build_portrait_data.py
```

This reads `tools/build/prepared.png` and `tools/landmarks.json`, then writes a new `portrait-data.js`. Check `tools/build/mask_preview.png` and `tools/build/ascii_preview.png`, adjust `landmarks.json` if needed, and run it again.

## 🎬 Turning Videos Into ASCII Art

There are two ways to do it. Use the browser page to watch, experiment and record quickly. Use the Python tool when you want a proper `.mp4` file with the original sound.

### Option 1: In the Browser (Live)

1. Start the project with Live Server (see **Getting Started**).
2. Open `video.html`. In Live Server you can also add `/video.html` to the address in your browser.
3. Click **Open video**, or drag a video file onto the page. Click **Webcam** to use your camera instead.

Controls:

| Control | What it does |
|---|---|
| Detail | Number of characters across (more = sharper, slower) |
| Brightness | Brighter or darker result. Raise it for dark videos |
| Colour | Tints each character with the colour from the video |
| Invert | Swaps light and dark |
| Pause / Play | Also works with the space bar |
| Record | Restarts the video and saves an ASCII copy when it ends (or when you press Stop) |

The controls fade out while a video plays. Move the mouse to bring them back.

Good to know:

- Your video is converted in your browser. It is never uploaded anywhere.
- Recording runs in real time, so a 2 minute video takes 2 minutes. It records at the size of your browser window and saves a `.webm` (or `.mp4` in browsers that only support that).
- Sound is included when you record a video file, if your browser supports it. Webcam recordings have no sound.
- The webcam only works on `http://localhost` (Live Server) or `https`.
- What plays depends on your browser. MP4 (H.264) and WebM are the safest choices.

### Option 2: Python Tool (ASCII `.mp4` With Sound)

**Setup:** Use the same virtual environment as in **Using Your Own Image**. If you only want this tool, you just need:

```bash
pip install Pillow numpy opencv-python
```

**Optional but recommended:** install ffmpeg. Without it the output has no sound. With it, the video keeps its original audio and plays on any device.

| System | Command |
|---|---|
| Windows 11 | `winget install ffmpeg` |
| Debian / Ubuntu based | `sudo apt install ffmpeg` |
| Arch based | `sudo pacman -S ffmpeg` |

**Run it:**

Windows 11:

```powershell
python tools\video_to_ascii.py "C:\path\to\clip.mp4"
```

Linux:

```bash
python3 tools/video_to_ascii.py ~/path/to/clip.mp4
```

The result is saved next to your video as `clip_ascii.mp4`.

**Tip:** preview a single frame first. It takes a second and lets you tune the look before converting the whole video:

```bash
python3 tools/video_to_ascii.py clip.mp4 --preview
python3 tools/video_to_ascii.py clip.mp4 --preview --cols 200 --color
```

This writes `clip_ascii_preview.png` and stops. When you like it, run the same command without `--preview`.

**Options:**

| Option | Default | Description |
|---|---|---|
| `-o`, `--output` | `<video>_ascii.mp4` | Where to save the result |
| `--cols` | `160` | Characters across. More = more detail, a bigger file and a slower conversion |
| `--font-size` | `14` | Size of each character in pixels. Controls the output resolution |
| `--color` | off | Tint each character with the colour from the video (default is the portrait's cool white) |
| `--invert` | off | Swap light and dark. Helps with bright, mostly white videos |
| `--gamma` | `1.0` | Above 1 darkens the midtones, below 1 brightens them |
| `--ramp` | the portrait's ramp | Your own characters, darkest to brightest, for example `--ramp " .:-=+*#%@"` |
| `--fps` | source rate | Lower the frame rate. It can't go above the source rate |
| `--max-seconds` | whole video | Only convert the first N seconds (handy for testing) |
| `--no-auto-levels` | off | Turn off the automatic contrast stretch |
| `--preview` | off | Save one frame as a PNG and stop |

Example:

```bash
python3 tools/video_to_ascii.py clip.mp4 --cols 200 --color --fps 24 -o clip_color.mp4
```

For a long video, test with `--max-seconds 5` first. Conversion time grows with video length and `--cols`.

## 🎨 How It Works

1. A portrait is processed into a grid of ASCII characters (220 × 92).
2. The generated data stores character positions, brightness, and portrait-region information (hair, face, eyes, body).
3. JavaScript renders the characters on an HTML Canvas.
4. Animation effects control the portrait reveal, camera movement, hair motion, and eye interactions.
5. Mouse movement adds another layer of interactivity.

## ❓ Troubleshooting

| Issue | Solution |
|---|---|
| `mediapipe` fails to install | Use Python 3.9 – 3.12, or run with `--method opencv` |
| `ModuleNotFoundError` | Activate the virtual environment first (`.venv\Scripts\activate` on Windows, `source .venv/bin/activate` on Linux) |
| `py` is not recognised (Windows) | Install Python from python.org and tick **Add Python to PATH**, or use `python` instead of `py` |
| Browser still shows the old portrait | Hard refresh with `Ctrl + F5` |
| `video.html` says it can't play the file | Convert it to MP4 (H.264) or WebM, or use the Python tool, which reads most formats |
| Webcam doesn't start | Open the page through Live Server (`localhost`) and allow camera access in the browser |
| Converted video has no sound | Install ffmpeg (see **Turning Videos Into ASCII Art**) and run the tool again |
| Video looks washed out or too dense | Adjust `--gamma`, try `--invert`, or change `--cols` |
| `ascii_preview.png` looks wrong or the text is tiny | The preview image uses Consolas on Windows or DejaVu Sans Mono on Linux. If neither is found, it falls back to a default font. On Linux install DejaVu (`sudo apt install fonts-dejavu-core` on Debian-based, `sudo pacman -S ttf-dejavu` on Arch-based). This only affects the preview, not the browser animation |

## 💡 Highlights

This project explores how code can transform a static image into an interactive digital experience.

Instead of simply displaying an image, it uses ASCII characters, animation, and real-time interactions to create something that feels alive.

**Built with code, creativity, and a little bit of imagination.**

## 📜 License

No license has been specified for this project yet.
