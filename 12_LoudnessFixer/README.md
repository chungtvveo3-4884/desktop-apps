# Podcast Loudness Fixer v1.0.0

Measure and normalize podcast audio to the delivery standard —
stereo **−16 LUFS** / mono **−19 LUFS**, true peak **−1 dBTP** —
offline, in one click.

## What it does

1. **Add files** (MP3, WAV, M4A) or, with Pro, a whole folder.
2. **Measure** — each file is measured with ffmpeg's `loudnorm`
   filter: integrated LUFS, true peak (dBTP), LRA, and a verdict
   (IN SPEC / TOO LOUD / TOO QUIET / PEAK TOO HIGH).
3. **Normalize** — dual-pass loudnorm: pass 1 measures, pass 2
   applies the measured values with `linear=true` (pure gain, no
   dynamic compression), then the output is measured again and the
   before/after numbers are shown. Output keeps the input format
   and is saved next to the original with a `_fixed` suffix. Your
   originals are never touched.

## Free vs Pro

| | Free | Pro ($14.99 one-time) |
|---|---|---|
| Files per run | 3 | unlimited (whole folder) |
| Target | stereo −16 LUFS only | stereo −16, mono −19, custom −14…−30 LUFS |
| Metadata | dropped | kept (artist, title, …) |
| Output folder | same as source | choose any folder |

Pro is unlocked in-app with an offline licence key:
`LOUDNESS-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `LOUDNESS-00000000`.

## Honest limits

- **Gain raises noise too.** Turning a quiet recording up also
  turns its background noise up. The app does not remove noise.
- **Lossy in → lossy out.** Normalizing an MP3 cannot restore the
  quality lost when it was encoded. WAV in → WAV out stays lossless.
- **No voice isolation, no noise removal, no de-essing.** This is a
  loudness tool, not a mastering suite.
- Cuts are gain-only (`linear=true`): files with very uneven
  sections keep their unevenness; LRA is reported, not forced down.
- Measurement tolerance: the app promises ±0.5 LUFS against the
  target (the loudnorm dual-pass result on real files).

## How it works (engine)

`loudness.py` (stdlib only) drives the ffmpeg binary:

- `find_ffmpeg()` / `find_ffprobe()` — env override
  `LOUDNESS_FIXER_FFMPEG` / `LOUDNESS_FIXER_FFPROBE`, then a binary
  bundled next to the script/exe (`ffmpeg.exe`, `_MEIPASS`), then
  `ffmpeg` on PATH.
- `probe_audio()` — ffprobe JSON (duration, channels, codec, tags);
  falls back to parsing `ffmpeg -i` output if ffprobe is absent.
- `measure_loudness()` — `ffmpeg -i file -af
  loudnorm=I=-16:TP=-1:LRA=11:print_format=json -f null -`, parses
  the `input_i` / `input_tp` / `input_lra` / `input_thresh` /
  `target_offset` JSON from stderr.
- `normalize_file()` — pass 2 with `measured_I/TP/LRA/thresh` +
  `offset` + `linear=true`, codec by output extension (MP3 →
  libmp3lame 192k, WAV → pcm_s16le, M4A → aac 192k), `-map_metadata
  0` (Pro) or `-1` (Free), then re-measures the output.

## Bundling ffmpeg for the Windows build

ffmpeg is **not** a Python dependency — it is an external binary
that ships inside the MSIX next to the app exe. Steps for the
workflow (see file 14 for the verified pipeline):

1. Download the pinned build from gyan.dev:
   `ffmpeg-release-essentials.zip` redirects (HTTP 303) to the
   current release zip — **pin the exact version, 9.1**
   (`ffmpeg-9.1-essentials_build.zip`, ~109–113 MB; the .7z is
   ~27–35 MB with identical contents).
   ```powershell
   curl -L -o ffmpeg.zip https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip
   ```
2. Extract `ffmpeg.exe` (~97–102 MB) **and `ffprobe.exe`** from the
   zip and stage both next to the app exe before the MSIX step.
   The app finds them via `_MEIPASS` / the exe folder; if only
   `ffmpeg.exe` is present, probing falls back to `ffmpeg -i`.
3. Include the ffmpeg licence + attribution in the package: the
   gyan.dev essentials build is **GPL** (it includes libx264).
   Ship `LICENSE` / `COPYRIGHT` from the zip and a short notice in
   the app (About text / README) stating the app uses ffmpeg under
   the GPL and where to get the source.
4. MSIX size: ~110 MB of ffmpeg inside a package whose Store limit
   is **25 GB** — size is a non-issue.
5. PyInstaller: add the two binaries as `--add-binary` data files
   (or copy them into the staging folder in the workflow before
   `build-msix.ps1` runs) so they land next to the exe.

## Tests

```bash
python3 test_desktop.py
```

Real ffmpeg, no mocks: generates tones, measures them, normalizes
them, and asserts the results are within ±0.5 LUFS of the target.
Exit 0 = all pass. See `BUILD_REPORT.md` for the count and the
bugs the tests caught.

## Screenshots (Store, 1280×800)

```bash
python3 -m venv .venv && .venv/bin/pip install mss
Xvfb :95 -screen 0 1280x800x24 &
DISPLAY=:95 python3 app.py --screenshot good   # then grab with mss
DISPLAY=:95 python3 app.py --screenshot bad
DISPLAY=:95 python3 app.py --screenshot pro
rm -rf .venv
```

Screenshots land in `00_MSIX_Packaging/screenshots/` with the
`loudness_` prefix. The demo measures real audio with ffmpeg, so
allow a few seconds before grabbing (the window only appears after
the demo measurement finishes).

## Files

- `loudness.py` — engine: probe, measure, assess, normalize, keys.
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot` demo mode.
- `tests/make_samples.py` — generates the 4 sample audio files.
- `test_desktop.py` — test suite (real ffmpeg).
- `samples/` — sample_good.wav (−16 LUFS), sample_bad_loud.mp3
  (−9 LUFS), sample_bad_quiet.wav (−30 LUFS), sample_mono.wav
  (mono, −12 LUFS).
- `requirements.txt` — stdlib only.
- `STORE_LISTING.md`, `BUILD_REPORT.md`, this file.
