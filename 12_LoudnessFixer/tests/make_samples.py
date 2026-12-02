#!/usr/bin/env python3
"""Generate sample audio files for Podcast Loudness Fixer tests.

Run from the 12_LoudnessFixer folder:
    python3 tests/make_samples.py
Needs ffmpeg on PATH (system ffmpeg 8.1.2 on this machine).

Writes to samples/:
- sample_good.wav      — stereo, exactly -16 LUFS (in spec).
- sample_bad_loud.mp3  — stereo, exactly -9 LUFS (TOO LOUD).
- sample_bad_quiet.wav — stereo, exactly -30 LUFS (TOO QUIET).
- sample_mono.wav      — mono, exactly -12 LUFS (mono target is -19,
                         so this reads TOO LOUD under the mono rule).

Method: generate a raw sine tone, then normalize it to the exact
LUFS value with the app's own engine and verify the result. This
makes the fixtures deterministic regardless of the sine source's
amplitude quirks (the lavfi sine sits near -18 dBFS peak, not 0).
"""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import loudness  # noqa: E402

SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")


def run(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)}\n{proc.stderr[-800:]}")


def make_fixture(path, target_lufs, freq=440, duration=3.0,
                 channels=2, codec="pcm_s16le", extra=None):
    """Generate a tone, normalize it to an exact LUFS value, verify."""
    raw = path + ".raw.wav"
    cmd = ["ffmpeg", "-y", "-f", "lavfi",
           "-i", f"sine=frequency={freq}:duration={duration}",
           "-ac", str(channels), "-c:a", "pcm_s16le", raw]
    run(cmd)
    try:
        result = loudness.normalize_file(raw, path, target_lufs=target_lufs)
    finally:
        if os.path.exists(raw):
            os.remove(raw)
    after = result["after"]["integrated"]
    if abs(after - target_lufs) > 0.5:
        raise RuntimeError(
            f"{path}: wanted {target_lufs} LUFS, got {after:.2f}")
    print(f"Wrote {path}: {after:.2f} LUFS "
          f"(target {target_lufs}), TP={result['after']['true_peak']:.2f} "
          f"dBTP, {result['channels']} ch")
    return result


def main():
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    make_fixture(os.path.join(SAMPLES_DIR, "sample_good.wav"),
                 target_lufs=-16.0)
    make_fixture(os.path.join(SAMPLES_DIR, "sample_bad_loud.mp3"),
                 target_lufs=-9.0, extra=None)
    # NOTE: normalize_file picks the codec from the output extension,
    # so the .mp3 fixture above is encoded as MP3 automatically.
    make_fixture(os.path.join(SAMPLES_DIR, "sample_bad_quiet.wav"),
                 target_lufs=-30.0)
    make_fixture(os.path.join(SAMPLES_DIR, "sample_mono.wav"),
                 target_lufs=-12.0, freq=330, duration=2.0, channels=1)


if __name__ == "__main__":
    main()
