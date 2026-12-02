# Podcast Loudness Fixer — Microsoft Store listing

## App name
**Podcast Loudness Fixer**

## Short description (Store, 1 line)
Measure and normalize podcast audio to the delivery standard — stereo −16 LUFS / mono −19 LUFS, true peak −1 dBTP — in one click, fully offline.

## Description
Podcast platforms expect a consistent loudness. Episodes that are too
quiet get turned up (and bring their background noise with them);
episodes that are too loud get turned down. The delivery standard is
stereo −16 LUFS / mono −19 LUFS, true peak −1 dBTP.

Podcast Loudness Fixer measures any MP3, WAV or M4A file with
ffmpeg's loudnorm filter and normalizes it to the standard in a
dual-pass run (measure, then apply a linear gain — no dynamic
compression), then measures the result again and shows you the
before/after numbers: integrated LUFS, true peak, and LRA.

- Measure: integrated LUFS, true peak (dBTP) and LRA for every file,
  with a clear IN SPEC / TOO LOUD / TOO QUIET verdict.
- Normalize: one click fixes the whole batch to the podcast
  standard. Output files keep the input format (MP3 stays MP3,
  WAV stays WAV) and are saved next to the original with a _fixed
  suffix — your originals are never touched.
- Report: export a plain-text loudness report for your records.

The free version measures and normalizes 3 files per run at the
stereo −16 LUFS standard. Pro ($14.99 one-time) unlocks batching a
whole folder, the mono −19 LUFS standard, a custom LUFS target,
keeping your metadata (artist, title), and choosing the output
folder.

Honest limits, stated in the app: raising a quiet file's gain also
raises its background noise. A lossy file stays lossy — normalizing
an MP3 cannot restore the quality lost when it was encoded. The app
does not isolate voices, remove noise, or de-ess.

The app runs fully offline. Your audio never leaves your computer.
No account, no subscription.

## Keywords (7)
podcast loudness, LUFS normalizer, podcast audio fixer, normalize
audio, loudnorm, podcast mastering, true peak

## Category
Productivity + Utilities & tools

## Age rating
Everyone / 3+

## Pricing
Free (Store) — Pro $14.99 one-time, unlocked in-app with an offline
licence key.

## Screenshots (1280x800, in order)
1. `loudness_free_good.png` — Free version, a file already at
   −16 LUFS: IN SPEC.
2. `loudness_free_bad.png` — Free version, two files out of spec:
   one too loud (−9 LUFS), one too quiet (−30 LUFS).
3. `loudness_pro_good.png` — Pro version after normalizing both
   files to −16 LUFS: both IN SPEC.

## Privacy
The app collects no personal information and runs locally. It reads
and writes only the audio files the user chooses. It makes no
network requests.
