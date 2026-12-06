"""Render a 16:9 desktop (1920x1080) colour MP4 from video/index.html.

Modeled on ~/video/video_tools/make_video.py: frames are drawn by the real page in
headless Chromium (with the Macintosh II 16-colour palette enabled), sound effects are
captured from the page's Web Audio CUES via OfflineAudioContext, mixed with the Heart
narration .ogg clips into 48 kHz stereo AAC, and muxed with libx264 (CRF 19, bt709).
Also writes .srt subtitles and YouTube .chapters.txt beside the output MP4.

Usage:
  kv/bin/python video_tools/make_video.py out.mp4 /tmp/work $(cat video_tools/short-cut.txt)
  kv/bin/python video_tools/make_video.py out.mp4 /tmp/work $(cat video_tools/full-cut.txt)
  STILLS=1 kv/bin/python video_tools/make_video.py out.mp4 /tmp/work $(cat video_tools/short-cut.txt)

Optional env vars:
  SUBTITLE="General overview"   Subtitle shown in header (auto-detected if omitted)
  STILLS=1                      Write one PNG frame per line into workdir/frames and exit
"""

from __future__ import annotations

import functools
import html as _html
import json
import os
import re
import subprocess
import sys
import threading
import time
from fractions import Fraction
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import av
import numpy as np
import soundfile as sf

VIDEO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, WORK = sys.argv[1], sys.argv[2]
raw_spec = sys.argv[3:]
SPEC: list[str] = []
i_arg = 0
while i_arg < len(raw_spec):
    if raw_spec[i_arg] == "--cut":
        with open(raw_spec[i_arg + 1], encoding="utf-8") as cf:
            for ln in cf:
                ln = ln.strip()
                if ln and not ln.startswith("#"):
                    SPEC.append(ln)
        i_arg += 2
    else:
        SPEC.append(raw_spec[i_arg])
        i_arg += 1
STILLS = bool(os.environ.get("STILLS"))

W, H_PX = 1920, 1080
FPS, GAP, BETWEEN, ACTCARD, ENDCARD, RATE = 15, 0.30, 0.80, 3.0, 7.0, 48000

os.makedirs(os.path.join(WORK, "frames"), exist_ok=True)
page = open(os.path.join(VIDEO_DIR, "index.html"), encoding="utf-8").read()

# Parse scenes, headings, and optional act dividers from index.html
ALL_KEYS: list[str] = []
TITLES: dict[str, str] = {}
ACTS_MAP: dict[str, tuple[str, str]] = {}
cur_title, pending_act = "", None
for m in re.finditer(
    r'<div class="act"[^>]*data-act-no="(?P<an>[^"]*)"[^>]*data-act-title="(?P<at>[^"]*)"'
    r'|<h2>(?P<ti>[^<]*)</h2>'
    r'|<canvas data-scene="(?P<k>\w+)"',
    page,
):
    if m["an"] is not None:
        pending_act = (_html.unescape(m["an"]), _html.unescape(m["at"]))
    elif m["ti"] is not None:
        cur_title = _html.unescape(m["ti"]).strip()
    else:
        k = m["k"]
        ALL_KEYS.append(k)
        TITLES[k] = cur_title
        if pending_act is not None:
            ACTS_MAP[k] = pending_act
            pending_act = None

# Parse CLI spec: tokens can be scene keys, key:0,2 line selectors, or @ACT:Label|Title cards
ITEMS: list[tuple[str, list[int] | None]] = []
INLINE_CARDS: dict[int, tuple[str, str]] = {}
if SPEC:
    for tok in SPEC:
        if tok.startswith("@CARD:"):
            parts = tok[6:].split("|", 1)
            INLINE_CARDS[len(ITEMS)] = (parts[0], parts[1] if len(parts) > 1 else "")
        elif ":" in tok:
            k, ls = tok.split(":", 1)
            ITEMS.append((k, [int(x) for x in ls.split(",")]))
        else:
            ITEMS.append((tok, None))
else:
    ITEMS = [(k, None) for k in ALL_KEYS]

# Detect subtitle automatically if not set
SUBTITLE = os.environ.get("SUBTITLE")
if not SUBTITLE:
    keys_set = {k for k, _ in ITEMS}
    SUBTITLE = "Technical deep dive" if ("suite" in keys_set or "ppb_recal" in keys_set) else "General overview"


def load48(path: str) -> np.ndarray:
    x, sr = sf.read(path, dtype="float32")
    if x.ndim > 1:
        x = x.mean(axis=1)
    rs = av.AudioResampler(format="flt", layout="mono", rate=RATE)
    f = av.AudioFrame.from_ndarray(x[None, :], format="flt", layout="mono")
    f.sample_rate = sr
    out = rs.resample(f) + rs.resample(None)
    return np.concatenate([o.to_ndarray()[0] for o in out])


# Build timeline from exact audio clip lengths
timeline, cards, audio_at = [], [], []
t = 0.4
for idx, (k, line_sel) in enumerate(ITEMS):
    if idx in INLINE_CARDS:
        no, title = INLINE_CARDS[idx]
        cards.append(dict(start=t - 0.3, end=t - 0.3 + ACTCARD, no=no, title=title))
        t += ACTCARD
    elif not SPEC and k in ACTS_MAP:
        no, title = ACTS_MAP[k]
        cards.append(dict(start=t - 0.3, end=t - 0.3 + ACTCARD, no=no, title=title))
        t += ACTCARD
    clips_k = []
    i = 0
    while os.path.exists(os.path.join(VIDEO_DIR, "audio", f"{k}-{i}.ogg")):
        clips_k.append((i, load48(os.path.join(VIDEO_DIR, "audio", f"{k}-{i}.ogg"))))
        i += 1
    assert clips_k, f"missing audio clips for scene {k!r}"
    if line_sel is not None:
        clips_k = [(i, c) for i, c in clips_k if i in line_sel]
    for i, c in clips_k:
        d = len(c) / RATE
        timeline.append(dict(key=k, i=i, start=t, dur=d))
        audio_at.append((t, c))
        t += d + GAP
    t += BETWEEN

end_start, total = t, t + ENDCARD
for n, e in enumerate(timeline):
    e["until"] = timeline[n + 1]["start"] if n + 1 < len(timeline) else end_start
nframes = int(round(total * FPS))

# Inject hooks into index.html (enabling COLOUR = true, exposing SCENES/SYNC/NARR/CUES/painter, capturing tagBand)
HOOK = r'''
COLOUR = true;
window.__v = {
  SCENES, SYNC, NARR, DUR, CUES, painter,
  titles: Object.fromEntries(
    [...document.querySelectorAll("canvas[data-scene]")].map(c => [
      c.dataset.scene,
      c.closest("figure").querySelector(".win-title").textContent.trim()
    ])
  )
};
window.__sfx = async (C, timeAt) => {
  const sr = 48000;
  const off = new OfflineAudioContext(2, Math.ceil((C.total + 2.0) * sr), sr);
  let NOW = 0;
  const proxy = new Proxy(off, {
    get(target, prop) {
      if (prop === "currentTime") return NOW;
      if (prop === "state") return "running";
      if (prop === "resume" || prop === "suspend") return () => Promise.resolve();
      const v = target[prop];
      return typeof v === "function" ? v.bind(target) : v;
    }
  });
  ac = proxy; master = null; sfx = null; soundBox.checked = true; audio();
  let fired = 0, pt = null, prevLine = null;
  for (let n = 0; n < Math.round(C.endStart * C.fps); n++) {
    const tau = n / C.fps;
    NOW = tau;
    if (C.cards.some(c => tau >= c.start && tau < c.end)) { pt = null; continue; }
    const { e, first, T } = timeAt(tau);
    if (tau < first.start) { pt = null; continue; }
    if (e !== prevLine) { prevLine = e; pt = null; }
    if (pt !== null) {
      for (const [per, at, fn] of CUES[e.key] || []) {
        const a = pt % per, b = T % per;
        if (b >= a ? (a < at && at <= b) : (at > a || at <= b)) { fn(); fired++; }
      }
    }
    pt = T;
  }
  const buf = await off.startRendering();
  const out = new Float32Array(buf.length * 2);
  out.set(buf.getChannelData(0), 0);
  out.set(buf.getChannelData(1), buf.length);
  await fetch("/sfx/0", { method: "POST", body: out.buffer });
  return { fired };
};
'''

cut = page.rfind("})();")
assert cut != -1
page = page[:cut] + HOOK + page[cut:]
tb_sig = "const tagBand = (p, a, b) => {"
assert page.count(tb_sig) == 1
page = page.replace(tb_sig, tb_sig + " window.__band = [a, b];")

taus = [e["start"] + e["dur"] * 0.85 for e in timeline] if STILLS else None
if STILLS:
    # Also include 1 still per Act card + the end card
    for c in cards:
        taus.append(c["start"] + 1.0)
    taus.append(end_start + 1.0)
    nframes = len(taus)

scene_order = []
for k, _ in ITEMS:
    if k not in scene_order:
        scene_order.append(k)

CFG = dict(
    timeline=timeline,
    fps=FPS,
    nframes=nframes,
    endStart=end_start,
    titles=TITLES,
    cards=cards,
    taus=taus,
    total=total,
    subtitle=SUBTITLE,
    sceneOrder=scene_order,
)

COMPOSITOR = r'''
<script>
addEventListener("load", async () => {
  const C = __CFG__, V = window.__v;
  await Promise.all([
    '600 48px "Pixelify Sans"', '400 32px "Pixelify Sans"', '600 72px "Pixelify Sans"',
    '400 36px "Literata"', '600 44px "Literata"', '400 20px "IBM Plex Mono"'
  ].map(f => document.fonts.load(f)));
  const fontsOk = document.fonts.check('600 48px "Pixelify Sans"') && document.fonts.check('400 36px "Literata"');

  const W = 1920, H = 1080;
  const cv = document.createElement("canvas"); cv.width = W; cv.height = H;
  const g = cv.getContext("2d");
  const src = document.createElement("canvas"); src.width = 320; src.height = 200;

  const INK = "#141414", PAPER = "#fbfbf8", MUTE = "#5b5b55", WASH = "#eeeee8";
  const STRIPES = ["#5ebd3e", "#ffb900", "#f78200", "#e23838", "#973999", "#009cdf"];
  const TAG = {
    ESTABLISHED: ["#00BB00", "#000000"],
    PLAUSIBLE:   ["#0099FF", "#000000"],
    UNTESTED:    ["#FFFF00", "#000000"]
  };

  const txt = (s, x, y, font, fill = INK, align = "center") => {
    g.font = font; g.fillStyle = fill; g.textAlign = align; g.textBaseline = "alphabetic";
    g.fillText(s, x, y);
  };
  const wrap = (s, font, maxW) => {
    g.font = font;
    const out = []; let line = "";
    for (const w of s.split(/\s+/)) {
      const t = line ? line + " " + w : w;
      if (g.measureText(t).width > maxW && line) { out.push(line); line = w; }
      else line = t;
    }
    if (line) out.push(line);
    return out;
  };

  const drawBackdrop = () => {
    g.fillStyle = PAPER; g.fillRect(0, 0, W, H);
    STRIPES.forEach((c, i) => { g.fillStyle = c; g.fillRect(i * (W / 6), 0, W / 6 + 1, 10); });
  };

  const drawFooter = () => {
    g.fillStyle = "#cfcfc6"; g.fillRect(48, 1036, W - 96, 1);
    txt("ownhealth.bio  ·  github.com/aptitudetechnology/sw-enose", 48, 1064, '400 19px "IBM Plex Mono"', MUTE, "left");
    txt("Not medical advice  ·  Synthetic narration (Heart)", W - 48, 1064, '400 19px "Literata"', MUTE, "right");
  };

  const timeAt = tau => {
    let e = C.timeline[0];
    for (const x of C.timeline) if (tau >= x.start) e = x;
    const sy = V.SYNC[e.key];
    const first = C.timeline.find(x => x.key === e.key);
    const since = Math.max(0, tau - e.start);
    let T = 0;
    if (tau >= first.start) {
      if (sy) {
        const a = sy[e.i], b = sy[e.i + 1] - 0.05;
        const k = Math.min(2.5, Math.max(0.5, (b - a) / e.dur));
        T = Math.min(a + since * k, b);
      } else {
        T = tau - first.start;
      }
    }
    return { e, first, T };
  };

  const frame = tau => {
    drawBackdrop();

    // End card
    if (tau >= C.endStart) {
      txt("The Electronic Nose", 960, 128, '600 68px "Pixelify Sans"', INK, "center");
      txt(C.subtitle, 960, 178, '400 32px "Pixelify Sans"', MUTE, "center");
      g.fillStyle = INK; g.fillRect(140, 210, 1640, 2);

      // Left column: evidence label key
      txt("Every picture carries an evidence label", 520, 290, '600 34px "Pixelify Sans"', INK, "center");
      const labels = [
        ["ESTABLISHED", "Shown by cited sources, or measured in open software"],
        ["PLAUSIBLE",   "Follows from known science, not yet proven at home"],
        ["UNTESTED",    "No public clinical or sub-ppm evidence found"]
      ];
      labels.forEach(([name, desc], i) => {
        const y = 335 + i * 165, col = TAG[name];
        g.fillStyle = INK; g.fillRect(176, y + 6, 688, 122);
        g.fillStyle = col[0]; g.fillRect(170, y, 688, 122);
        g.strokeStyle = INK; g.lineWidth = 3; g.strokeRect(170, y, 688, 122);
        txt(name, 514, y + 52, '600 38px "Pixelify Sans"', col[1], "center");
        wrap(desc, '400 23px "Literata"', 640).forEach((l, k) =>
          txt(l, 514, y + 86 + k * 28, '400 23px "Literata"', col[1], "center")
        );
      });

      // Right column: links & credits
      txt("Open code, pre-registered plans & sources", 1360, 290, '600 34px "Pixelify Sans"', INK, "center");
      const links = [
        "ownhealth.bio",
        "github.com/aptitudetechnology/sw-enose",
        "github.com/aptitudetechnology/sw-qsor",
        "github.com/aptitudetechnology/sw-odor-judge"
      ];
      g.fillStyle = WASH; g.fillRect(980, 335, 760, 250);
      g.strokeStyle = INK; g.lineWidth = 2; g.strokeRect(980, 335, 760, 250);
      links.forEach((u, i) => txt(u, 1012, 392 + i * 54, '500 25px "IBM Plex Mono"', INK, "left"));

      const notes = [
        "All curves and counts are illustrative unless a label says otherwise.",
        "None of this is medical advice. No e-nose is ready to diagnose at home.",
        "",
        "Narration: Chatterbox TTS conditioned on Kokoro af_heart.",
        "Sound effects: synthesised with the Web Audio API.",
        "Graphics: 320x200 1-bit / Mac-16 pixel kit (4x integer scale)."
      ];
      notes.forEach((l, i) => txt(l, 980, 650 + i * 38, '400 23px "Literata"', i < 2 ? INK : MUTE, "left"));
      drawFooter();
      return;
    }

    // Act title card
    const card = C.cards.find(c => tau >= c.start && tau < c.end);
    if (card) {
      txt("The Electronic Nose", 960, 120, '600 40px "Pixelify Sans"', MUTE, "center");
      g.fillStyle = INK; g.fillRect(660, 146, 600, 2);
      txt(card.no.toUpperCase(), 960, 460, '600 84px "Pixelify Sans"', INK, "center");
      wrap(card.title, '600 54px "Literata"', 1400).forEach((l, k) =>
        txt(l, 960, 560 + k * 74, '600 54px "Literata"', INK, "center")
      );
      drawFooter();
      return;
    }

    // Main scene frame
    const { e, first, T } = timeAt(tau);
    const scIdx = C.sceneOrder.indexOf(e.key) + 1;

    // Header
    txt("The Electronic Nose", 48, 56, '600 38px "Pixelify Sans"', INK, "left");
    txt(C.subtitle, 48, 84, '400 21px "Pixelify Sans"', MUTE, "left");
    const chap = `${scIdx} / ${C.sceneOrder.length}  ·  ${C.titles[e.key] || e.key}`;
    txt(chap, W - 48, 54, '600 30px "Pixelify Sans"', INK, "right");
    txt(V.titles[e.key] || "", W - 48, 84, '400 21px "Pixelify Sans"', MUTE, "right");
    g.fillStyle = INK; g.fillRect(48, 96, W - 96, 2);

    // Draw the 320x200 scene on offscreen canvas and blit 320x168 at exact 4x (1280x672)
    window.__band = null;
    V.SCENES[e.key](V.painter(src, "#000000", "#FFFFFF"), T);
    const band = window.__band;
    const sh = band ? 168 : 200;
    const dw = 1280, dh = sh * 4;
    const px = Math.round((W - dw) / 2), py = 112;

    // Classic Mac window drop shadow + 4x crisp canvas
    g.fillStyle = INK; g.fillRect(px + 6, py + 6, dw, dh);
    g.imageSmoothingEnabled = false;
    g.drawImage(src, 0, 0, 320, sh, px, py, dw, dh);
    g.strokeStyle = INK; g.lineWidth = 4; g.strokeRect(px, py, dw, dh);

    // Enlarged colour-coded evidence tag band directly beneath window
    let capTop = py + dh + 18;
    if (band) {
      const lab = Object.keys(TAG).find(k => band[1].indexOf(k) === 0);
      const col = lab ? TAG[lab] : ["#FFFFFF", "#000000"];
      const bh = 78;
      g.fillStyle = INK; g.fillRect(px + 4, capTop + 4, dw, bh);
      g.fillStyle = col[0]; g.fillRect(px, capTop, dw, bh);
      g.strokeStyle = INK; g.lineWidth = 3; g.strokeRect(px, capTop, dw, bh);
      txt(band[0], W / 2, capTop + 33, '600 25px "Pixelify Sans"', col[1], "center");
      txt(band[1], W / 2, capTop + 64, '600 23px "Pixelify Sans"', col[1], "center");
      capTop += bh + 18;
    }

    // Narration captions (cleanly fitted between capTop and footer y=1030)
    const availH = 1028 - capTop;
    const lineText = V.NARR[e.key][e.i];
    let sz = 34, ls = wrap(lineText, `400 ${sz}px "Literata"`, 1620);
    while (ls.length * sz * 1.32 > availH - 8 && sz > 20) {
      sz -= 1;
      ls = wrap(lineText, `400 ${sz}px "Literata"`, 1660);
    }
    const blockH = ls.length * sz * 1.32;
    const startY = capTop + Math.max(sz, (availH - blockH) / 2 + sz * 0.82);
    if (tau >= first.start) {
      ls.forEach((l, k) => txt(l, W / 2, startY + k * sz * 1.32, `400 ${sz}px "Literata"`, INK, "center"));
    }

    drawFooter();
  };

  await fetch("/info", { method: "POST", body: JSON.stringify({ fontsOk }) });
  for (let n = 0; n < C.nframes; n++) {
    frame(C.taus ? C.taus[n] : n / C.fps);
    const blob = await new Promise(r => cv.toBlob(r, "image/png"));
    await fetch("/frame/" + n, { method: "POST", body: blob });
  }
  if (!C.taus) {
    const fx = await window.__sfx(C, timeAt);
    await fetch("/info", { method: "POST", body: JSON.stringify(fx) });
  }
  await fetch("/done", { method: "POST", body: "" });
});
</script>
'''

harness = (page + COMPOSITOR.replace("__CFG__", json.dumps(CFG))).encode("utf-8")

done, info = threading.Event(), {}
fxbus = np.zeros((2, int(total * RATE) + RATE * 3), dtype="float32")
VID = os.path.join(WORK, "video-only.mp4")
enc, seen = {}, [0, time.time()]
if not STILLS:
    enc["c"] = av.open(VID, "w")
    v = enc["v"] = enc["c"].add_stream("libx264", rate=30)
    v.width, v.height, v.pix_fmt = W, H_PX, "yuv420p"
    v.options = {
        "crf": "19",
        "preset": "medium",
        "tune": "animation",
        "colorspace": "bt709",
        "color_primaries": "bt709",
        "color_trc": "bt709",
    }


def take(n: int, body: bytes):
    if STILLS:
        with open(os.path.join(WORK, "frames", f"{n:06d}.png"), "wb") as f:
            f.write(body)
        return
    assert n == seen[0], (n, seen[0])
    dec = av.CodecContext.create("png", "r")
    frame = dec.decode(av.Packet(body)) or dec.decode(None)
    base = frame[0].reformat(format="yuv420p", dst_colorspace="ITU709")
    for j in range(2):
        base.pict_type = 0
        base.pts = 2 * n + j
        base.time_base = Fraction(1, 30)
        for p in enc["v"].encode(base):
            enc["c"].mux(p)
    seen[0] += 1
    if n % 1000 == 0:
        print(f"frame {n}/{nframes}  {time.time() - seen[1]:.0f}s", flush=True)


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith("/_harness.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(harness)))
            self.end_headers()
            self.wfile.write(harness)
        else:
            super().do_GET()

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        m = re.fullmatch(r"/frame/(\d+)", self.path)
        s_ = re.fullmatch(r"/sfx/(\d+)", self.path)
        if m:
            take(int(m.group(1)), body)
        elif s_:
            fx = np.frombuffer(body, dtype="float32")
            half = len(fx) // 2
            fx = np.stack([fx[:half], fx[half:]])
            a = int(s_.group(1))
            n_ = min(fx.shape[1], fxbus.shape[1] - a)
            fxbus[:, a:a + n_] += fx[:, :n_]
        elif self.path == "/info":
            info.update(json.loads(body))
        elif self.path == "/done":
            done.set()
        self.send_response(204)
        self.end_headers()


srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=VIDEO_DIR))
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_address[1]}/_harness.html"
log = open(os.path.join(WORK, "chromium.log"), "w")
br = subprocess.Popen(
    [
        "chromium-browser", "--headless", "--disable-gpu", "--no-first-run",
        "--mute-audio", "--remote-debugging-port=0", "--enable-logging=stderr", url,
    ],
    stdout=log,
    stderr=log,
)
print(
    f"rendering {nframes} frames ({W}x{H_PX} colour), {total / 60:.2f} min, "
    f"{len(scene_order)} scenes -> {OUT}",
    flush=True,
)
ok = done.wait(timeout=3600)
try:
    br.terminate()
except PermissionError:
    print("note: snap Chromium could not be terminated directly; pid", br.pid, flush=True)
srv.shutdown()
if not ok:
    sys.exit("renderer did not finish; see " + os.path.join(WORK, "chromium.log"))
print("frames done; fonts loaded:", info.get("fontsOk"), flush=True)
if STILLS:
    print(f"wrote {nframes} stills -> {os.path.join(WORK, 'frames')}", flush=True)
    sys.exit(0)

# Finalise video stream and mux with 48 kHz stereo AAC (Heart narration + Web Audio SFX)
for p_ in enc["v"].encode(None):
    enc["c"].mux(p_)
enc["c"].close()

mix = np.zeros(int(total * RATE) + RATE // 10, dtype="float32")
for at, c in audio_at:
    a = int(at * RATE)
    mix[a:a + len(c)] += c
voice = mix * 0.7
fx = fxbus[:, :len(mix)]
print(
    "effects: peak %.3f rms %.4f, voice rms %.4f; cues fired %s"
    % (np.abs(fx).max(), np.sqrt((fx ** 2).mean()), np.sqrt((voice ** 2).mean()), info.get("fired")),
    flush=True,
)
mix = np.stack([voice, voice]) + fx
mix *= 0.89 / max(1e-6, float(np.abs(mix).max()))

src_v = av.open(VID)
cont = av.open(OUT, "w", options={"movflags": "faststart"})
vout = cont.add_stream_from_template(src_v.streams.video[0])
au = cont.add_stream("aac", rate=RATE)
au.layout = "stereo"
au.bit_rate = 160000

pos = [0]


def audio_until(sec: float):
    while pos[0] < mix.shape[1] and pos[0] / RATE <= sec:
        chunk = mix[:, pos[0]:pos[0] + 1024]
        f = av.AudioFrame.from_ndarray(
            np.ascontiguousarray(chunk.astype("float32")), format="fltp", layout="stereo"
        )
        f.sample_rate = RATE
        f.pts = pos[0]
        f.time_base = Fraction(1, RATE)
        for p_ in au.encode(f):
            cont.mux(p_)
        pos[0] += 1024


for pkt in src_v.demux(src_v.streams.video[0]):
    if pkt.dts is None:
        continue
    audio_until(float(pkt.dts * pkt.time_base))
    pkt.stream = vout
    cont.mux(pkt)
audio_until(1e9)
for p_ in au.encode(None):
    cont.mux(p_)
cont.close()
src_v.close()
os.remove(VID)

# Write .srt subtitles and YouTube .chapters.txt
a_i = page.index("const NARR = {")
b_i = page.index("\n};", a_i) + 3
narr_js = os.path.join(WORK, "narr.js")
open(narr_js, "w", encoding="utf-8").write(page[a_i:b_i] + "\nprocess.stdout.write(JSON.stringify(NARR))")
NARR = json.loads(subprocess.check_output(["node", narr_js]))

ts = lambda x: "%02d:%02d:%02d,%03d" % (x // 3600, x % 3600 // 60, x % 60, round(x * 1000) % 1000)
srt_path = os.path.splitext(OUT)[0] + ".srt"
with open(srt_path, "w", encoding="utf-8") as f:
    for n, e in enumerate(timeline, 1):
        f.write(f"{n}\n{ts(e['start'])} --> {ts(e['start'] + e['dur'])}\n{NARR[e['key']][e['i']]}\n\n")

marks, last = [], None
for e in timeline:
    if e["key"] != last:
        last = e["key"]
        at = 0 if not marks else e["start"]
        marks.append("%d:%02d %s" % (at // 60, at % 60, TITLES.get(e["key"], e["key"])))
chap_path = os.path.splitext(OUT)[0] + ".chapters.txt"
open(chap_path, "w", encoding="utf-8").write("\n".join(marks) + "\n")
json.dump(dict(timeline=timeline, cards=cards, endStart=end_start, total=total), open(os.path.join(WORK, "timeline.json"), "w"), indent=1)
print("wrote", OUT, os.path.getsize(OUT), "bytes", flush=True)
