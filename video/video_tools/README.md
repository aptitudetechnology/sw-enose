# Making the Electronic Nose videos (16:9 desktop, colour)

`make_video.py` turns `video/index.html` into a 1920 × 1080 (16:9) colour MP4 for desktop viewing:
exact 4× integer-scaled 1-bit / Mac-16 pixel canvases (`1280 × 672`), colour-coded evidence bands
(`ESTABLISHED` / `PLAUSIBLE` / `UNTESTED`), Heart narration, synthesised Web Audio sound effects,
large `Literata` captions, Act title cards, an end card with links and credits, plus `.srt`
subtitles and YouTube `.chapters.txt`.

Rendered `.mp4`, `.srt`, and `.chapters.txt` files are git-ignored.

## Two cuts

- **Short / general-audience cut (`short-cut.txt`, ~6.5 min, well under 15 min):**
  Chapters 1–8 → two plain-English summary scenes (`plain_sensors`, `plain_smell`) with zero ML
  jargon → `proof` finale.
- **Long / technical deep-dive cut (`full-cut.txt`, ~12 min):**
  Chapters 1–8 → full software-defined e-nose suite (`suite`, `biomimetic`, `ppb`, `ppb_recal`,
  `qsor`, `qsor_ceiling`, `judge`, `judge_detect`) covering all milestones through `sw-ppb` M2 and
  `sw-odor-judge` M2 → `proof` finale.

## Needs

- Python 3.11+ with `av` (PyAV), `numpy`, and `soundfile` (e.g. `~/.cache/fridge-water-tts/kv/bin/python`)
- `chromium-browser` (draws frames from the real page and renders Web Audio cues)
- `node` (extracts `NARR` captions for `.srt`)
- Network access on first load so Google Fonts (`Pixelify Sans`, `Literata`, `IBM Plex Mono`) render

## Run

```bash
# Inspect 1 still PNG per narration line + cards first:
STILLS=1 python video/video_tools/make_video.py /tmp/short.mp4 /tmp/work-short --cut video/video_tools/short-cut.txt

# Build the short general-audience MP4 (~6.1 min) outside the repo:
mkdir -p ~/Videos/sw-enose
python video/video_tools/make_video.py ~/Videos/sw-enose/e-nose-short.mp4 /tmp/work-short --cut video/video_tools/short-cut.txt

# Build the full technical deep-dive MP4 (~10.6 min) outside the repo:
python video/video_tools/make_video.py ~/Videos/sw-enose/e-nose-technical.mp4 /tmp/work-full --cut video/video_tools/full-cut.txt
```
