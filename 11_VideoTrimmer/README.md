# Simple Lossless Video Trimmer v1.0

Cut videos without re-encoding. Drag two handles, save — the clip
is written in seconds, picture and sound bit-for-bit the same as
the original.

## Run

    python3 app.py            # needs ffmpeg on PATH, or ffmpeg.exe
                              # next to app.py (Windows bundle)

## Files

- `video_trim.py` — engine: time parsing, range validation, ffmpeg
  command builders (trim / concat merge / extract audio), probing
  (`ffmpeg -i`), licence-key check, free daily limit (3 trims/day,
  stored in `~/.vidtrim_usage.json`).
- `app.py` — tkinter GUI, Free/Pro gating, `--screenshot good|bad|pro`
  demo mode for Store screenshots.
- `tests/make_samples.py` — generates `samples/sample.mp4` (10 s,
  640x360, H.264 + AAC, keyframe every 1 s) and
  `samples/corrupt.mp4` (random bytes, for the error path).
- `test_desktop.py` — 77 assertions, stdlib only, includes real
  ffmpeg runs (trim / merge / extract verified with ffprobe).
- `samples/sample.mp4`, `samples/corrupt.mp4` — generated samples.
- `requirements.txt` — stdlib only (ffmpeg is an external binary).
- `STORE_LISTING.md`, this file, `BUILD_REPORT.md`.

## Pricing / licensing

Free (Store) — trim 1 segment per video, 3 videos per day.
Pro $9.99 one-time, offline licence key.
Key: `VIDTRIM-` + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): `VIDTRIM-00000000`.

## Bundling ffmpeg (Windows Store build)

ffmpeg is the engine; it ships as a binary, not a Python package.
The MSIX workflow must download it and stage it next to the app
exe before running build-msix.ps1 (ffmpeg is NOT in
requirements.txt and PyInstaller does not fetch it):

    # in .github/workflows/build-store.yml, per-app step (Windows runner):
    curl -L -o ffmpeg.zip https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip
    # pin the exact version at build time — file 14 verified the
    # redirect lands on ffmpeg-9.1-essentials_build.zip (other
    # sources cite 8.1.2 / 9.0.2; pin what the redirect returns)
    Expand-Archive ffmpeg.zip -DestinationPath ffmpeg_dl
    Copy-Item ffmpeg_dl\ffmpeg-*-essentials_build\bin\ffmpeg.exe <stage dir>\
    # + copy ffmpeg's licence: ffmpeg_dl\ffmpeg-*-essentials_build\LICENSE

`video_trim.find_ffmpeg()` looks for `ffmpeg.exe` next to the
script/exe first, then on PATH, so the bundled binary is found
automatically. The app never needs ffprobe — probing parses
`ffmpeg -i` output, so only ffmpeg.exe is bundled.

MSIX size is a non-issue (package limit 25 GB per Microsoft Learn;
ffmpeg.exe is ~100 MB). The essentials build is GPL — ship its
licence file + attribution in the package (see workflow step above).

## Honest limits (also shown in the app window)

1. **Cuts snap to the nearest keyframe.** Lossless (stream-copy)
   cuts cannot start exactly on a non-keyframe, so the real cut
   point may be up to one keyframe interval away from the requested
   time. Frame-exact cuts need re-encoding, which this app does
   NOT do. (The sample video uses `-g 25`, i.e. a keyframe every
   1 s at 25 fps, so demo trims land within ~1 s.)
2. **No effects, no transitions, no re-encoding, no repair.** A
   corrupt or unreadable source file is reported as an error.
3. **Merged segments must share codec / resolution / frame rate**
   — the concat demuxer with `-c copy` cannot join mismatched
   streams. The app trims segments from one source video, so this
   holds by construction in the GUI; `run_merge()` itself trusts
   its inputs.
4. Audio extraction copies the stream: AAC → `.m4a`, MP3 → `.mp3`,
   anything else → `.mka` (Matroska Audio accepts any audio codec
   without re-encoding).
