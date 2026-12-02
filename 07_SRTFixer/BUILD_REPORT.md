# SRT Subtitle Fixer — Build Report

**Date:** 2026-12-02
**Version:** 1.0.0
**Folder:** `~/workspace/your_files/TrienKhai_Vong11/07_SRTFixer/`

## What it is
Desktop app (tkinter, Python stdlib only) that checks .srt/.vtt
subtitle files against 12 QA rules and auto-fixes what it finds,
offline. Second new app after Offline PDF Toolkit Pro; chosen by
Chung on 2026-12-02 as the next app in the Microsoft Store research
shortlist (rank #2 in `TrienKhai_Vong12/12_AppGame_MicrosoftStore_NghienCuu_2026-12-01.md`).

## Files
- `srt_fixer.py` — engine: SRT/VTT parser, 12 checks (S01–S12),
  auto-fix (basic + full), time helpers, line wrapper, cue splitter.
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot` demo mode.
- `tests/make_samples.py` — generates 5 sample files.
- `test_desktop.py` — 46 assertions.
- `samples/` — sample_good.srt, sample_bad.srt,
  sample_malformed.srt, sample_empty.srt, sample_good.vtt.
- `requirements.txt` — stdlib only (comment line, no packages).
- `STORE_LISTING.md`, `README.md`, this file.

## Test result
**46/46 pass** (run 2026-12-02). First run was 44/46; the two
failures were real engine bugs, fixed before shipping:
1. The overlap pad (80 ms) was smaller than the S08 gap minimum
   (100 ms), so a "fixed" file still failed the gap check — pad
   raised to 100 ms.
2. Splitting a cue does NOT fix reading speed (it halves text and
   time together) — CPS is now fixed by extending the end time
   (with a 100 ms safety margin), and cues are only split for
   over-long duration or too many lines. The bad sample's timeline
   was also shifted +1 s from cue 6 onward so the too-fast cue has
   room to be extended.

## Free vs Pro
- Free: checks S01, S02, S09, S12 + basic fix (renumber, drop empty
  cues, fix overlaps) + export fixed .srt.
- Pro $9.99 one-time: all 12 checks + full auto-fix + batch folder.
- Licence key: `SRTFIXER-` + 8 hex, digit-sum mod 16 == 0.
  Test key (screenshots only, never ship): `SRTFIXER-00000000`.

## Screenshots (1280x800, real app under Xvfb, visually checked)
- `00_MSIX_Packaging/screenshots/srt_free_good.png` — 4 core checks PASS
- `00_MSIX_Packaging/screenshots/srt_free_bad.png` — S02 FAIL (red),
  S09 WARN (yellow), details shown
- `00_MSIX_Packaging/screenshots/srt_pro_good.png` — all 12 PASS
  after full auto-fix, "PRO version — unlocked"

## Workflow
`00_MSIX_Packaging/build-store.yml` now has a 5th matrix entry:
`app_dir: 07_SRTFixer`, `exe_name: SRTFixer`,
`app_id: ChungTran.SRTSubtitleFixer`,
`display_name: "SRT Subtitle Fixer"`. The Stage step already copies
`samples/` recursively, so the in-app sample buttons work in the
frozen build. `requirements.txt` is stdlib-only, so no extra install
is needed on the runner.

## Status / next steps
- [x] Engine + GUI + tests + screenshots + docs done (this report).
- [ ] Push to GitHub repo (blocked — same as PDF Toolkit: waiting
      for Chung to share a logged-in GitHub tab for web upload;
      upload list now covers BOTH 06_PDFToolkit and 07_SRTFixer,
      plus the 5-app workflow overwrite).
- [ ] Build .msix via GitHub Actions, verify manifest
      (Identity `ChungTran.SRTSubtitleFixer`, Publisher
      `CN=77A0E10C-621B-489B-BEED-66AE4A8DC2E1`, PublisherDisplayName
      "Chung Tran").
- [ ] Create Partner Center draft — name "SRT Subtitle Fixer" still
      needs the availability check (the plain "Offline PDF Toolkit"
      name was taken, so do not assume this one is free).
- [ ] Upload package, fix privacy answer to "Yes" with the
      no-collection text (runFullTrust pattern, same as the first
      3 apps), submit for certification.
