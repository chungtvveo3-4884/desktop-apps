# Podcast Audiogram Maker — Build Report (v1.0.2.0)

Built 08/12/2026. App 26 in the Store pipeline (after
25_WalmartReturns). Pro $14.99 one-time, key prefix `AUDI-`
(test key `AUDI-00000000`, screenshots only, never ship).

## What was built

`~/workspace/your_files/TrienKhai_Vong11/26_PodcastAudiogram/`

- `audiogram.py` — engine: probe audio/image/output, two-pass
  render (static base frame, then looped base + animated
  waveform + progress bar + time), licence-key validation,
  Free-limit helpers, usage totals.
- `app.py` — tkinter GUI, Free/Pro gating,
  `--screenshot <output-path> <mode>` (path first, mode
  second), demo modes good/bad/pro.
- `test_desktop.py` — 76 checks, **76 passed, 0 failed**
  (run 08/12/2026, ~2.5 min: every render assertion runs REAL
  ffmpeg on generated audio and checks the real MP4 output;
  waveform visibility AND progress-bar growth are
  pixel-checked as regression tests).
- `tests/make_samples.py` — regenerates `samples/`:
  `sample_ep1.mp3` (6s, 440 Hz tremolo, ~-3 dB peak —
  realistic podcast level), `sample_ep2.wav` (3s, 660 Hz),
  `sample_cover.png` (1200×1200, PIL-drawn),
  `sample_bad.txt` (not audio — error case).
- `tests/shoot.py` — 3 Store screenshots via own Xvfb `:97`
  (killed by PID, never `pkill -f`), needs mss in the venv.
- `fonts/` — DejaVuSans.ttf + DejaVuSans-Bold.ttf (OFL) for
  on-video title text. **Workflow matrix entry needs
  `extra_data: "26_PodcastAudiogram/fonts;fonts"`** (same
  pattern as PdfFiller) and the same ffmpeg step as
  VideoTrimmer / LoudnessFixer.
- `requirements.txt` (stdlib only), `STORE_LISTING.md`,
  `README.md`, this file.

## Features

- Input: audio MP3/WAV/M4A/AAC/FLAC/OGG/OPUS/WMA + optional
  cover image + episode title + subtitle.
- Output: MP4 H.264 yuv420p 30 fps CRF 23 veryfast; 9:16
  1080×1920 or 1:1 1080×1080 (Pro); length = audio length.
- Waveform styles: Bars (`showwaves mode=line`), Wave
  (`mode=p2p`), Center line (`mode=cline`) — Pro; Free Bars
  only. Cover fills the background darkened to 45% alpha and
  sits large as square art; progress bar + running time +
  total duration on every frame.
- Audio copied untouched when MP3/AAC; anything else → AAC
  192k; copy failure retries once with AAC.
- Free: 3 renders per run, Bars, 9:16, one file at a time.
  Pro: unlimited, all styles, 9:16 + 1:1, batch queue,
  choose output folder.

## Verification (all real ffmpeg, nothing mocked)

- Probe: mp3 6.0s / wav 3.0s / txt rejected / missing file
  rejected / cover 1200×1200.
- Renders: mp3+cover 9:16 Bars → 1080×1920 h264, audio
  copied (mp3), 6.0s ±0.2; wav no-cover 1:1 Wave →
  1080×1080, audio AAC, 3.0s ±0.2; tricky title
  (`Colon: test 100% & 'quotes' \ backslash`) Center style →
  valid 1080×1920; txt/missing rejected; explicit output
  path honoured.
- **Waveform visibility is pixel-checked** (regression test):
  bars region bright fraction >2%, wave line >0.5%.
- Frame QA by eye (08/12): cover art, title, subtitle,
  progress bar, `00:00:01.000` / `0:06` all correct in the
  rendered video.
- Screenshots 1280×800 checked by eye (see below).

## Bugs found and fixed during this build

1. **drawbox `w` expression:** `W` is not a constant in
   drawbox expressions — `(W-100)*t/6` fails to parse. Use
   the literal width (`980*t/6.000`).
2. **Video probe regex:** `(\w+)[^,]*, [^,]*, (\d+)x(\d+)`
   broke on `rgb24(pc, gbr/...)` (comma inside parens) and
   on the codec tag `0x31637661` (read as 0×31637661). Now
   `Video: (\w+).*?, (\d+)x(\d+)`.
3. **Per-frame cover scaling too slow:** scaling the cover
   every frame made a 6s render take ~110s. Fixed with
   two passes: composite the static base frame ONCE (~3s),
   loop it in the main render. 6s render now ~30s on this
   VM (~5× realtime; a real PC will be faster).
4. **`-loop 1` re-decodes the PNG every frame** (~100
   ms/frame). Fixed with the `loop=loop=-1:size=1` filter
   (frame held in memory). 46s → 30s.
5. **Waveform invisible (the big one):** default
   `showwaves` (`draw=scale`) renders a dim (max grey 141)
   thin line — nearly invisible, and quiet audio barely
   registers. Fixed with `draw=full:scale=sqrt` (full white
   255 bars; sqrt lifts quiet passages). Verified by pixel
   measurement: LOUD line/full+sqrt bright_frac 0.39, QUIET
   0.098 (vs 0.02 / 0.001 with defaults). The test suite
   now pixel-checks the rendered video's waveform region.
6. **Apostrophes break drawtext:** `text='it\'s'` is
   unescaped twice (filtergraph parser, then option
   parser), silently swallowing the `[vout]` label and
   failing the whole base render; a bare `%` also makes
   drawtext drop the entire line. Fixed: user text goes
   through `drawtext=textfile=...:expansion=none` (one
   temp file per line, literal content, no escaping).
   System-generated texts (`%{pts:hms}`, total duration)
   still use `text=` with escaping.
7. **Test-audio level:** the sine lavfi source is quiet
   (peak ~-18 dB); samples now use `volume=15dB` (~-3 dB
   peak, realistic podcast level).
8. **Progress bar stayed full from t=0:** a single drawbox
   with `w='980*t/DURATION'` does NOT track frame time in
   this ffmpeg build — its width froze at one value (full
   with `t=fill`, frozen 734px with `t=3`), and crop's
   `w`-expression fails at config because `t` is undefined
   there. Fixed with 20 stepped fill boxes using the
   timeline `enable='between(t,START,DURATION)'`, which
   DOES track t in seconds (verified: fill edge 294 / 539 /
   784 at t=1.5 / 2.5 / 3.5 of 4s). The test suite now
   checks the rendered bar's right edge at 1.5s vs 4.5s.
9. **Demo "bad" screenshot hung:** a rejected file counted
   toward the Free 1-file limit, so the second file popped
   a modal `messagebox` inside `__init__` (before the
   screenshot was scheduled) and blocked forever under
   Xvfb. Fixed: rejected (ERROR) entries never consume a
   Free slot, and `_demo` adds files quietly
   (`quiet=True`).

## Honest limits (also in GUI + listing + README)

1. No automatic captions (no speech-to-text in v1.0).
2. Render time grows with episode length — ~5× realtime
   on this VM for 1080×1920, faster on a real PC; ffmpeg
   runs one file at a time in the foreground.
3. The waveform shows amplitude, not a transcript.
4. WAV/FLAC/OGG sources are re-encoded to AAC 192k;
   MP3/AAC sources are copied untouched.
5. Title text is wrapped to at most 2 lines and truncated
   with an ellipsis when it still does not fit.

## Packaging notes (for the parent agent)

- App 26, exe_name `AudiogramMaker`, expected app_id
  `ChungTran.PodcastAudiogramMaker`, version 1.0.2.0.
- Matrix entry needs `extra_data:
  "26_PodcastAudiogram/fonts;fonts"`.
- Do NOT submit to the Store yet: the account is blocked
  from new-app submissions until 29/12/2026 (Policy
  1000.2.4). Build the .msix and hold it, same as
  Returns Watcher.
- No push / workflow edit / Partner Center touch was done
  by this build (parent's step).

## Screenshots

`00_MSIX_Packaging/screenshots/` (1280×800, checked by eye):
- `audiogram_good.png` — Free, 1 episode ready to render.
- `audiogram_bad.png` — Free, 1 file rejected (not audio).
- `audiogram_pro.png` — Pro, 2 episodes rendered, Wave, 1:1.
