# SRT Subtitle Fixer

Offline SRT/VTT subtitle checker and auto-fixer. Pure Python stdlib —
no third-party dependencies, no network, no account.

## Features

- **12 QA checks (S01–S12):** malformed cues, overlaps, lines over
  42 characters, more than 2 lines per cue, reading speed over
  20 chars/second, cues under 0.8 s or over 7 s, gaps under 0.1 s,
  empty cues, duplicate text, formatting tags, no valid cues.
- **Auto-fix:** renumber, drop empty cues, merge duplicates, fix
  overlaps/gaps without shifting later cues (no desync), wrap long
  lines, split over-long cues, extend too-short/too-fast cues.
  Anything it cannot fix without desyncing is reported, not guessed.
- **Free:** 4 core checks (S01, S02, S09, S12) + basic fix + export.
- **Pro ($9.99 one-time, offline licence key `SRTFIXER-` + 8 hex,
  digit-sum mod 16 == 0):** all 12 checks, full auto-fix, batch
  folder (fixes every .srt/.vtt in a folder, writes `*_fixed.srt`).
- **Formats:** reads .srt and .vtt (timestamps with `,` or `.`),
  always exports .srt.

## Run

```bash
python3 app.py
```

Demo mode (used for Store screenshots):

```bash
python3 app.py --screenshot good|bad|pro
```

## Tests

```bash
python3 test_desktop.py   # 46 assertions, regenerates samples first
```

Sample files in `samples/`: `sample_good.srt`, `sample_bad.srt`
(one planted problem per cue), `sample_malformed.srt`,
`sample_empty.srt`, `sample_good.vtt`.

## Build (Microsoft Store)

PyInstaller `--onefile --windowed` + MSIX packaging via the shared
workflow in `../00_MSIX_Packaging/build-store.yml` (matrix entry:
`app_dir: 07_SRTFixer`, `exe_name: SRTFixer`,
`app_id: ChungTran.SRTSubtitleFixer`). The workflow stages the
`samples/` folder next to the exe so the in-app sample buttons work
in the frozen build.

## Honest limits

- A cue that is too fast to read **and** has no room before the next
  cue cannot be fixed by extending — the fixer extends it to the
  limit and reports the residual problem instead of shifting later
  cues (which would desync the subtitles from the audio).
- The fixer never changes the words of a subtitle, only timing,
  line breaks and formatting tags.
