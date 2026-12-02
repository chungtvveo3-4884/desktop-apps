# BUILD REPORT — Simple Lossless Video Trimmer v1.0.0 (02/12/2026)

## Decision
Chung chose "Làm hết tất cả" at 19:24 on 02/12/2026 after the
file-15 research round. This app is batch 1 of that order
(file-15 candidate #1): LosslessCut is #11 on the Microsoft Store
Top paid chart at $19.99 despite its GitHub version being free —
buyers pay for convenience + a signed install + auto-updates.
This app wins on price ($9.99) and simplicity (two handles, no
timeline, no keyframe UI) for non-technical users. Scope for this
build: local build + verification ONLY — no GitHub push, no
Partner Center, no workflow change.

## What it does
Cut / merge / extract audio from videos WITHOUT re-encoding, by
driving a bundled ffmpeg binary with stream-copy commands:

- Trim: `ffmpeg -y -ss START -to END -i INPUT -c copy OUTPUT`
  (`-ss` before `-i` = fast keyframe seek; `-to` = absolute end)
- Merge: `ffmpeg -y -f concat -safe 0 -i LIST.txt -c copy OUTPUT`
- Extract audio: `ffmpeg -y -i INPUT -vn -c:a copy OUTPUT`

GUI: open a video (probe shows duration / resolution / codec /
audio), drag two handles or type a time (M:SS.s), Trim & save.
Pro adds multi-segment merge, extract audio, batch folder.

## Files
`~/workspace/your_files/TrienKhai_Vong11/11_VideoTrimmer/`
- `video_trim.py` — engine: time parsing, range validation, ffmpeg
  command builders, probing (`ffmpeg -i` output — no ffprobe
  needed, so only ffmpeg.exe is bundled), licence-key check,
  free daily limit (3 trims/day, `~/.vidtrim_usage.json`).
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot`
  good|bad|pro demo mode.
- `tests/make_samples.py` — generates `samples/sample.mp4` (10 s,
  640x360, H.264 + AAC, `-g 25` = keyframe every 1 s) and
  `samples/corrupt.mp4` (random bytes, error path).
- `test_desktop.py` — 77 assertions, stdlib only.
- `samples/sample.mp4` (197,787 B), `samples/corrupt.mp4` (4,096 B).
- `requirements.txt` — stdlib only (ffmpeg is an external binary).
- `STORE_LISTING.md`, `README.md`, this file.

## Verification (02/12/2026)
- `python3 test_desktop.py` — **78/78 PASS, 0 failed, 0 skipped**,
  exit 0, re-run by main agent 02/12 after the ffmpeg-locate fix below.
- **Packaging bug found + fixed by main agent 02/12 (before MSIX build):**
  `find_ffmpeg()` searched only the script dir / `_MEIPASS` / cwd — under
  PyInstaller onefile the bundled `ffmpeg.exe` lives next to the installed
  exe, i.e. `dirname(sys.executable)`, which was NOT searched, so the
  shipped app would have found no ffmpeg on a real Windows machine.
  Fixed: `dirname(abspath(sys.executable))` added to the search bases
  (before `_MEIPASS`/cwd). Regression test added: fake `ffmpeg` in a temp
  dir + patched `sys.executable` → found. Same fix applied to
  Loudness Fixer `_bundled()` (02/12).
  exit 0. ffmpeg 8.1.2 IS installed on this VM (`/usr/bin/ffmpeg`),
  so the real-run section ran for real — nothing faked. Covers:
  time parsing (incl. 10 invalid forms rejected), range validation
  (8 cases), exact command construction (`-c copy`, `-ss` before
  `-i`, concat list quoting incl. single-quote escape), output
  naming + collision (`_1`), licence-key validation, free daily
  limit (3/day, next-day reset, corrupt usage file = fresh),
  `find_ffmpeg`, and REAL ffmpeg runs verified independently with
  ffprobe: probe 10.0 s / 640x360 / h264 / aac; corrupt + missing
  files fail cleanly; real trim 2–8 s → ~6 s clip (keyframe snap
  tolerance 1 s) with video + audio streams kept; real extract
  audio → audio stream only, no video stream; real merge of two
  trims → ~8 s; bad range and <2-segment merge refused without
  running ffmpeg.
- Screenshots (1280x800, visually checked by eye — all three read
  back): `vidtrim_free_good.png` (sample loaded, cut 0:02.0 →
  0:08.0 ready, clip 0:06.0, ffmpeg command in log),
  `vidtrim_free_bad.png` (Start 0:08.0 / End 0:02.0, red error
  "End (0:02.0) must be after Start (0:08.0)"),
  `vidtrim_pro_good.png` (PRO unlocked, 2 segments queued, merge
  command in log). No layout overflow, no clipped text, keyframe
  warning visible in all three. Saved in
  `00_MSIX_Packaging/screenshots/`.

## Bugs found and fixed
1. **Real bug, found by tests:** `suggest_output()` numbered the
   first collision `_2` instead of `_1` (counter incremented
   before use). Fixed; regression covered by the existing test.
2. **Screenshot-tooling bug (not the app):** the first grabs on a
   fresh Xvfb came back pure black (3,057 B) — the first window
   mapped on a fresh X server sometimes loses its initial expose,
   and the failure was flaky (same command rendered fine on a
   retry). Fixed in `/tmp/shot_vidtrim.py` with a warm-up grab +
   a retry loop that keeps the first non-black frame. The app
   itself was alive and correct in every run; no app code changed
   for this.
3. **Cosmetic, found by screenshot review:** in Pro mode the
   segment buttons still read "Add segment (Pro)" /
   "Merge segments (Pro)" while the toolbar buttons had dropped
   the suffix. Fixed with a shared `_set_pro_ui()`; pro
   screenshot re-taken and re-checked.

## Pricing / licensing
Free (Store) — trim 1 segment per video, 3 videos per day.
Pro $9.99 one-time, offline licence key.
Key: `VIDTRIM-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `VIDTRIM-00000000`.

## Bundling ffmpeg (for the MSIX build — NOT done in this batch)
See README.md "Bundling ffmpeg": the workflow must curl the
gyan.dev essentials zip (pin 9.1 — file 14 verified the redirect),
extract `ffmpeg.exe`, stage it next to the app exe, and ship the
ffmpeg licence (essentials build is GPL). `find_ffmpeg()` looks
next to the script/exe first, then PATH. Only ffmpeg.exe is
needed — probing parses `ffmpeg -i`, no ffprobe. MSIX size is a
non-issue (25 GB limit; ffmpeg.exe ~100 MB). The workflow change
is deliberately NOT part of this batch (task scope: build +
verify local only).

## Store status
- **Not yet submitted.** Name "Simple Lossless Video Trimmer"
  has NOT been availability-checked on Partner Center — check it
  when creating the draft (the plain "Offline PDF Toolkit" name
  was taken, so do not assume this one is free).
- No workflow change made (per task scope). When this app ships,
  add the 8th matrix entry to `00_MSIX_Packaging/build-store.yml`
  (`app_dir: 11_VideoTrimmer`, `exe_name: VideoTrimmer`,
  `app_id: ChungTran.SimpleLosslessVideoTrimmer`, `display_name:
  "Simple Lossless Video Trimmer"`) + the ffmpeg download step
  from the README, then push via the deploy key and run
  workflow_dispatch like run #6.

## Honest limits
- **Cuts snap to the nearest keyframe.** Lossless cuts cannot
  start exactly on a non-keyframe; the real cut point may be up
  to one keyframe interval away from the requested time.
  Frame-exact cuts need re-encoding, which this app does NOT do.
  Shown in the window at all times (yellow warning) and in the
  Store description.
- No effects, no transitions, no re-encoding, no repair. A
  corrupt source file is reported as an error, never "fixed".
- Merged segments must share codec / resolution / frame rate
  (concat + `-c copy` cannot join mismatched streams). The GUI
  only merges segments trimmed from one source video, so this
  holds by construction there.
- Audio extraction copies the stream: AAC → `.m4a`, MP3 → `.mp3`,
  anything else → `.mka` (Matroska Audio accepts any audio codec
  without re-encoding).
- Trim runs synchronously in the GUI (the window waits while
  ffmpeg works). Fine for short clips; a very long file blocks
  the UI until ffmpeg finishes — noted for a future version.
