# BUILD REPORT — HEIC to JPG Converter v1.0.0 (02/12/2026)

## Decision
Đợt 1 trong chương trình "làm hết tất cả" của Chung (02/12/2026
19:24). App #4 theo file 13 (`TrienKhai_Vong12/
13_AppMoi_NhuCauCapThiet_2026-12-02.md`): iPhone chụp HEIC mặc
định từ 2017, Windows không mở được nếu không cài codec, Photos
chỉ convert từng file; đối thủ HEIC Convert Pro ~$4,99, free giới
hạn 3 ảnh/lần. Rủi ro libheif đã gỡ ở file 13: wheel
`pillow_heif-1.9.0-cp312-cp312-win_amd64.whl` (6,6 MB, bundle
libheif) tải được cho Windows.

## Files
`~/workspace/your_files/TrienKhai_Vong11/13_HeicConverter/`
- `heic_convert.py` — engine: key validation, file support by
  tier, recursive folder walk, convert_one / convert_batch,
  no-overwrite naming, EXIF keep/strip, 10/16-bit note.
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot` demo mode.
- `tests/make_samples.py` — generates 7 real sample files (4 HEIC
  with/without EXIF, 1 PNG, 1 16-bit PNG, 1 corrupt HEIC).
- `test_desktop.py` — 65 assertions.
- `samples/` — sample_a–d.heic, sample_e.png, deep16.png,
  corrupt.heic (synthetic gradients drawn with Pillow; no real
  photos bundled, nothing fetched from the web).
- `requirements.txt` — pillow==13.0.0, pillow-heif==1.9.0.
- `STORE_LISTING.md`, `README.md`, this file.

## Verification (02/12/2026, all run for real on this machine)
- `.venv/bin/python test_desktop.py` — **65/65 PASS**, exit 0.
  Covers: key validation (valid/invalid checksum, wrong prefix,
  short, non-hex, lowercase, surrounding spaces); tier support
  (.heic/.heif free, .png/.tiff Pro-only, .jpg/.txt never);
  recursive folder collection (free skips PNG+TXT, Pro finds PNG);
  HEIC -> JPG with size kept (800x600) and EXIF DateTimeOriginal
  round-tripped (2026:12:02 10:00:00 present in the JPG); EXIF
  strip (0 EXIF tags left); q95 file larger than q85 for the same
  photo; corrupt file -> error status and no JPG written; 16-bit
  source -> RGB JPG with the 8-bit warning note; PNG -> JPG in Pro;
  no-overwrite naming (`photo (1).jpg`, `photo (2).jpg`); Free
  batch of 5 -> 3 converted + 2 skipped with the limit reason;
  Pro batch of 5 -> 5 converted; a PNG inside a Free batch is
  skipped as Pro-only and does NOT eat one of the 3 free slots;
  summary text and format_bytes.
- **Real HEIC encode/decode verified on Linux** (not faked):
  pillow-heif 1.9.0 manylinux wheel installed in the app venv;
  a test HEIC was saved, re-opened as HEIF/RGB, converted to JPG
  with EXIF intact, and read back. `.heif` extension also opens.
  No test result was invented: every conversion above touched a
  real file on disk.
- Screenshots (1280x800, visually checked by eye):
  `heic_free_good.png` (3/3 Converted, EXIF kept),
  `heic_free_bad.png` (2 Converted, 1 Failed corrupt, 3 Skipped —
  Free limit + PNG needs Pro), `heic_pro_good.png` (Pro, 6/6
  Converted, EXIF removed, PNG + 16-bit note shown). Saved in
  `00_MSIX_Packaging/screenshots/` with the `heic_` prefix.
  Layout: no overflow, no clipped labels; status + honest-limits
  lines fully visible.
- **Two real bugs found by screenshot review and fixed before
  finishing:**
  1. The error message for a corrupt file leaked the full local
     path (`cannot identify image file '/home/hatch/workspace/
     your_fi…`). Fixed: the engine now replaces the source path
     with its basename in every error note.
  2. The 10/16-bit note was clipped by the Details column
     ("…colour range may na…"). Fixed: shortened to "10/16-bit
     source -> 8-bit JPG; colour range may narrow." — now fully
     visible in the Pro screenshot.
  After both fixes: tests re-run **65/65 PASS**, all 3 screenshots
  re-taken with clean demo output folders and re-checked by eye.
- Screenshot mechanics: Xvfb on display **:94** (own display, not
  :99); mss run with `DISPLAY=:94`. One self-inflicted incident:
  `pkill -f "app.py --screenshot good"` matched the shell's own
  command line and killed it — killed the leftover app by PID
  instead. Xvfb :94 was stopped and the venv deleted after the
  screenshots (see Cleanup).

## Pricing / licensing
Free (Store) — Pro $9.99 one-time, offline licence key.
Key: `HEIC2JPG-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `HEIC2JPG-00000000`.

## Store status
- **Not yet submitted — and NOT touched in this task.** Per the
  task scope: no GitHub push, no Partner Center, no workflow
  change. Name "HEIC to JPG Converter" has NOT been
  availability-checked on Partner Center — check it when creating
  the draft (the plain "Offline PDF Toolkit" name was taken, so do
  not assume this one is free).
- For the next step (separate task): add the 14th matrix entry to
  `00_MSIX_Packaging/build-store.yml` (`app_dir: 13_HeicConverter`,
  `exe_name: HeicConverter`, `app_id: ChungTran.HeicConverter`,
  `display_name: "HEIC to JPG Converter"`), push via the deploy
  key, trigger the workflow, download + manifest-verify the
  .msix, then submit.

## Honest limits
- One way only — no JPG to HEIC.
- 10/16-bit HEIC sources become 8-bit JPG; colour range may
  narrow (noted per file, and in the GUI + listing).
- Conversion only — no crop, resize, filter or colour change.
- HEIC files with multiple images (bursts, live photos) convert
  the main image only.
- A corrupt/truncated HEIC fails cleanly with an error row; no
  half file is written.

## Cleanup
- App venv `.venv/` deleted after screenshots (recreate with
  `python3 -m venv .venv && .venv/bin/pip install -r
  requirements.txt` if more screenshots are needed).
- Xvfb on :94 stopped after the screenshots.
- Demo outputs in /tmp/heic_demo_{good,bad,pro} are disposable.
