/* ASCII Video: plays a video file or webcam as live ASCII art on a canvas,
   and can record the result. Uses the same character ramp and cool-white
   tint as the Living ASCII Portrait. */
(() => {
  'use strict';

  const RAMP = ' .,:;-~=+*!?#%@08&$';          // same ramp as portrait-data.js
  const N = RAMP.length;
  const FONT = '"SF Mono", "Menlo", "Consolas", "Liberation Mono", "Courier New", monospace';
  const VIDEO_EXT = /\.(mp4|m4v|mov|webm|ogv|ogg|mkv)$/i;

  const $ = (id) => document.getElementById(id);
  const stage = $('stage');
  const ctx = stage.getContext('2d');
  const video = $('src');
  const fileInput = $('file');
  const statusEl = $('status');
  const ui = {
    open: $('openBtn'), cam: $('camBtn'), play: $('playBtn'), rec: $('recBtn'),
    cols: $('cols'), colsOut: $('colsOut'),
    bright: $('bright'), brightOut: $('brightOut'),
    color: $('color'), invert: $('invert'),
  };

  // Offscreen canvases used to shrink each video frame to one pixel per character.
  const mid = document.createElement('canvas');
  const midCtx = mid.getContext('2d');
  const small = document.createElement('canvas');
  const smallCtx = small.getContext('2d', { willReadFrequently: true });
  midCtx.imageSmoothingQuality = 'high';
  smallCtx.imageSmoothingQuality = 'high';

  const state = {
    cols: +ui.cols.value,
    brightness: +ui.bright.value / 100,
    color: false,
    invert: false,
    mode: null,            // 'file' | 'cam' | null
    name: 'video',
  };

  let objectUrl = null;
  let camStream = null;
  let generation = 0;      // bumps whenever the source changes, to stop old frame loops
  let lut = buildLut();

  // ---------------------------------------------------------------- helpers
  function say(msg) { statusEl.textContent = msg || ''; }

  function buildLut() {
    const gamma = 1 / state.brightness;           // brighter slider = lower gamma
    const out = new Uint8Array(256);
    for (let i = 0; i < 256; i++) {
      let idx = Math.round(Math.pow(i / 255, gamma) * (N - 1));
      if (state.invert) idx = N - 1 - idx;
      out[i] = idx;
    }
    return out;
  }

  // Width of one character relative to a line height of 1.2 x font size.
  function measureAspect() {
    ctx.font = `100px ${FONT}`;
    return ctx.measureText('M').width / 120;
  }
  let aspect = measureAspect();

  // Pre-built fill styles so we don't build strings for every character.
  const monoStyles = Array.from({ length: N }, (_, i) => {
    const t = i / (N - 1);
    const r = Math.round(90 + (236 - 90) * t);
    const g = Math.round(110 + (244 - 110) * t);
    const b = Math.round(140 + (255 - 140) * t);
    return `rgb(${r},${g},${b})`;
  });
  const colorStyles = new Array(4096);
  function colorStyle(key) {
    return colorStyles[key] || (colorStyles[key] = (() => {
      const r = ((key >> 8) & 15) * 17, g = ((key >> 4) & 15) * 17, b = (key & 15) * 17;
      return `rgb(${r},${g},${b})`;
    })());
  }

  function resizeStage() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.max(1, Math.round(window.innerWidth * dpr));
    const h = Math.max(1, Math.round(window.innerHeight * dpr));
    if (stage.width !== w || stage.height !== h) {
      stage.width = w;
      stage.height = h;
    }
    redraw();
  }

  // ---------------------------------------------------------------- drawing
  function draw() {
    const vw = video.videoWidth, vh = video.videoHeight;
    if (!vw || !vh || video.readyState < 2) return;

    const cols = state.cols;
    const rows = Math.max(1, Math.round(cols * (vh / vw) * aspect));

    // Shrink in two steps (to 4x, then 1x) so detail is averaged, not skipped.
    const mw = cols * 4, mh = rows * 4;
    if (mid.width !== mw || mid.height !== mh) { mid.width = mw; mid.height = mh; midCtx.imageSmoothingQuality = 'high'; }
    if (small.width !== cols || small.height !== rows) { small.width = cols; small.height = rows; smallCtx.imageSmoothingQuality = 'high'; }
    midCtx.drawImage(video, 0, 0, mw, mh);
    smallCtx.drawImage(mid, 0, 0, cols, rows);

    let px;
    try {
      px = smallCtx.getImageData(0, 0, cols, rows).data;
    } catch (e) {
      return;                                        // frame not readable yet
    }

    const W = stage.width, H = stage.height;
    ctx.fillStyle = '#000';
    ctx.fillRect(0, 0, W, H);

    const cellW = Math.min(W / cols, (H * aspect) / rows);
    const cellH = cellW / aspect;
    const ox = (W - cellW * cols) / 2;
    const oy = (H - cellH * rows) / 2;
    const fontPx = cellH / 1.2;

    ctx.font = `500 ${fontPx.toFixed(2)}px ${FONT}`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';

    const mirror = state.mode === 'cam';             // webcams feel natural mirrored
    const useColor = state.color;
    let lastStyle = '';

    for (let r = 0; r < rows; r++) {
      const y = oy + (r + 0.5) * cellH;
      for (let c = 0; c < cols; c++) {
        const i = (r * cols + c) * 4;
        const R = px[i], G = px[i + 1], B = px[i + 2];
        const idx = lut[(R * 54 + G * 183 + B * 19) >> 8];
        if (idx === 0) continue;                     // a space: nothing to draw

        let style;
        if (useColor) {
          const mx = Math.max(R, G, B);
          const boost = Math.min(4, Math.max(1, 255 / Math.max(mx, 64)));
          const qr = Math.min(15, ((R * boost) | 0) >> 4);
          const qg = Math.min(15, ((G * boost) | 0) >> 4);
          const qb = Math.min(15, ((B * boost) | 0) >> 4);
          style = colorStyle((qr << 8) | (qg << 4) | qb);
        } else {
          style = monoStyles[idx];
        }
        if (style !== lastStyle) { ctx.fillStyle = style; lastStyle = style; }

        const x = ox + ((mirror ? cols - 1 - c : c) + 0.5) * cellW;
        ctx.fillText(RAMP[idx], x, y);
      }
    }
  }

  function redraw() { if (state.mode) draw(); }

  // Draw a frame whenever the video has a new one (falls back to rAF).
  function startLoop() {
    const gen = ++generation;
    const tick = () => {
      if (gen !== generation) return;
      draw();
      schedule(tick);
    };
    schedule(tick);
    function schedule(fn) {
      if ('requestVideoFrameCallback' in video) video.requestVideoFrameCallback(fn);
      else requestAnimationFrame(fn);
    }
  }

  // ---------------------------------------------------------------- sources
  function setHasMedia(on) {
    document.body.classList.toggle('has-media', on);
    ui.play.disabled = !on;
    ui.rec.disabled = !on;
    wake();
  }

  function releaseSources() {
    stopRecording(true);
    if (camStream) { camStream.getTracks().forEach((t) => t.stop()); camStream = null; }
    video.srcObject = null;
    if (objectUrl) { URL.revokeObjectURL(objectUrl); objectUrl = null; }
  }

  function openFile(file) {
    if (!file) return;
    if (!(file.type.startsWith('video/') || VIDEO_EXT.test(file.name))) {
      say('That is not a video file. Try an MP4 or WebM.');
      return;
    }
    releaseSources();
    say('');
    state.mode = 'file';
    state.name = file.name.replace(/\.[^.]+$/, '') || 'video';
    objectUrl = URL.createObjectURL(file);
    video.muted = false;
    video.loop = true;
    video.src = objectUrl;
    setHasMedia(true);
    startLoop();
    video.play().catch(() => say('Press Play to start the video.'));
  }

  async function openCamera() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      say('The webcam needs a secure page. Use http://localhost (Live Server) or https.');
      return;
    }
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
    } catch (err) {
      say(err && err.name === 'NotAllowedError'
        ? 'Webcam blocked. Allow camera access for this page and try again.'
        : 'No webcam found, or it is in use by another app.');
      return;
    }
    releaseSources();
    say('');
    state.mode = 'cam';
    state.name = 'webcam';
    camStream = stream;
    video.removeAttribute('src');
    video.loop = false;
    video.muted = true;
    video.srcObject = stream;
    setHasMedia(true);
    startLoop();
    video.play().catch(() => {});
  }

  video.addEventListener('error', () => {
    if (state.mode === 'file') {
      say("This browser can't play that file. Try an MP4 (H.264) or WebM.");
      state.mode = null;
      setHasMedia(false);
    }
  });
  video.addEventListener('loadeddata', redraw);
  video.addEventListener('seeked', redraw);
  video.addEventListener('play', () => { ui.play.textContent = 'Pause'; wake(); });
  video.addEventListener('pause', () => { ui.play.textContent = 'Play'; wake(); });

  // ---------------------------------------------------------------- recording
  let recorder = null;
  let chunks = [];
  let recMime = '';

  function pickMime() {
    const list = [
      'video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm',
      'video/mp4;codecs=avc1.42E01E,mp4a.40.2', 'video/mp4',
    ];
    return list.find((m) => window.MediaRecorder && MediaRecorder.isTypeSupported(m)) || '';
  }

  function startRecording() {
    if (!window.MediaRecorder || !stage.captureStream) {
      say('Recording is not supported in this browser. Try Chrome, Edge or Firefox.');
      return;
    }
    recMime = pickMime();
    const out = stage.captureStream(30);
    let withAudio = false;
    if (state.mode === 'file') {
      try {
        const vs = video.captureStream ? video.captureStream() : (video.mozCaptureStream && video.mozCaptureStream());
        if (vs) vs.getAudioTracks().forEach((t) => { out.addTrack(t); withAudio = true; });
      } catch (e) { /* record without sound */ }
    }
    try {
      recorder = new MediaRecorder(out, recMime
        ? { mimeType: recMime, videoBitsPerSecond: 8000000 }
        : { videoBitsPerSecond: 8000000 });
    } catch (e) {
      say('Could not start recording in this browser.');
      recorder = null;
      return;
    }
    chunks = [];
    recorder.ondataavailable = (e) => { if (e.data && e.data.size) chunks.push(e.data); };
    recorder.onstop = saveRecording;
    recorder.start(250);
    ui.rec.textContent = 'Stop';
    ui.rec.classList.add('recording');

    if (state.mode === 'file') {
      video.loop = false;
      video.currentTime = 0;
      video.onended = () => stopRecording(false);
      video.play().catch(() => {});
      say(withAudio ? 'Recording from the start. It saves when the video ends, or press Stop.'
                    : 'Recording from the start (no sound in this browser). It saves when the video ends.');
    } else {
      say('Recording. Press Stop to save.');
    }
  }

  function stopRecording(discard) {
    video.onended = null;
    if (state.mode === 'file') video.loop = true;
    if (!recorder) return;
    const r = recorder;
    recorder = null;
    ui.rec.textContent = 'Record';
    ui.rec.classList.remove('recording');
    if (discard) { r.onstop = null; chunks = []; }
    if (r.state !== 'inactive') r.stop();
    if (discard) say('');
  }

  function saveRecording() {
    if (!chunks.length) { say('Nothing was recorded.'); return; }
    const type = (chunks[0].type || recMime || 'video/webm').split(';')[0];
    const ext = type.includes('mp4') ? 'mp4' : 'webm';
    const blob = new Blob(chunks, { type });
    chunks = [];
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${state.name}_ascii.${ext}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
    say(`Saved ${a.download}`);
  }

  // ---------------------------------------------------------------- controls
  ui.open.addEventListener('click', () => fileInput.click());
  fileInput.addEventListener('change', () => { openFile(fileInput.files[0]); fileInput.value = ''; });
  ui.cam.addEventListener('click', openCamera);
  ui.play.addEventListener('click', () => { video.paused ? video.play().catch(() => {}) : video.pause(); });
  ui.rec.addEventListener('click', () => { recorder ? stopRecording(false) : startRecording(); });

  ui.cols.addEventListener('input', () => {
    state.cols = +ui.cols.value;
    ui.colsOut.textContent = ui.cols.value;
    redraw();
  });
  ui.bright.addEventListener('input', () => {
    state.brightness = +ui.bright.value / 100;
    ui.brightOut.textContent = ui.bright.value;
    lut = buildLut();
    redraw();
  });
  ui.color.addEventListener('change', () => { state.color = ui.color.checked; redraw(); });
  ui.invert.addEventListener('change', () => { state.invert = ui.invert.checked; lut = buildLut(); redraw(); });

  window.addEventListener('keydown', (e) => {
    if (e.code === 'Space' && e.target === document.body && state.mode) {
      e.preventDefault();
      ui.play.click();
    }
  });

  // Drag and drop
  window.addEventListener('dragover', (e) => { e.preventDefault(); document.body.classList.add('dragging'); });
  window.addEventListener('dragleave', (e) => { if (!e.relatedTarget) document.body.classList.remove('dragging'); });
  window.addEventListener('drop', (e) => {
    e.preventDefault();
    document.body.classList.remove('dragging');
    openFile(e.dataTransfer && e.dataTransfer.files[0]);
  });

  // Hide the controls while a video plays and the pointer is still.
  let idleTimer = 0;
  function wake() {
    document.body.classList.remove('idle');
    clearTimeout(idleTimer);
    if (state.mode && !video.paused) {
      idleTimer = setTimeout(() => document.body.classList.add('idle'), 2800);
    }
  }
  ['pointermove', 'pointerdown', 'keydown', 'touchstart'].forEach((ev) =>
    window.addEventListener(ev, wake, { passive: true }));

  window.addEventListener('resize', resizeStage);
  resizeStage();
})();
