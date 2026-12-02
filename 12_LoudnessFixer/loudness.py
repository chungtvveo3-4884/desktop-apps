#!/usr/bin/env python3
"""Podcast Loudness Fixer — engine (v1.0).

Measures and normalizes podcast audio to the delivery standard:
- stereo: -16 LUFS integrated, true peak -1 dBTP
- mono:   -19 LUFS integrated, true peak -1 dBTP
(LRA target 11 LU — loudnorm default.)

How it works: ffmpeg's `loudnorm` filter, dual-pass.
Pass 1 measures the file (integrated LUFS, true peak, LRA, threshold).
Pass 2 applies the measured values with linear=true (pure gain, no
dynamic compression) and verifies the output by measuring it again.

ffmpeg is an external binary, NOT a Python dependency:
- On Windows it is bundled next to the app exe (ffmpeg.exe +
  ffprobe.exe, gyan.dev essentials build, pinned 9.1 — see README).
- On this dev machine the system ffmpeg 8.1.2 is used for tests.

Supported input: MP3, WAV, M4A. Output keeps the input format.
No network, no account, everything local.
"""

import json
import os
import re
import shutil
import subprocess
import sys

TARGET_STEREO = -16.0
TARGET_MONO = -19.0
TARGET_TP = -1.0
TARGET_LRA = 11.0
TOLERANCE_LUFS = 0.5
FREE_LIMIT = 3
SUPPORTED_EXTS = {".mp3", ".wav", ".m4a"}

KEY_PREFIX = "LOUDNESS-"
KEY_RE = re.compile(r"^LOUDNESS-[0-9A-F]{8}$")
TEST_KEY = "LOUDNESS-00000000"  # screenshots only, never ship

# Codec per output extension: (ffmpeg audio codec, extra args)
CODECS = {
    ".mp3": ("libmp3lame", ["-b:a", "192k"]),
    ".wav": ("pcm_s16le", []),
    ".m4a": ("aac", ["-b:a", "192k"]),
}

FFMPEG_TIMEOUT = 180


class LoudnessError(Exception):
    """Raised when ffmpeg/ffprobe fails or a file is unusable."""


# ----------------------------------------------------------------------
# ffmpeg location
# ----------------------------------------------------------------------
def _bundled(name):
    """Look for a binary bundled next to the script / exe / _MEIPASS."""
    here = os.path.dirname(os.path.abspath(__file__))
    exe_dir = os.path.dirname(os.path.abspath(sys.executable))
    bases = [here, exe_dir, os.getcwd(), getattr(sys, "_MEIPASS", here)]
    for base in bases:
        path = os.path.join(base, name)
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


def find_ffmpeg():
    env = os.environ.get("LOUDNESS_FIXER_FFMPEG")
    if env and os.path.isfile(env):
        return env
    for name in ("ffmpeg.exe", "ffmpeg"):
        found = _bundled(name)
        if found:
            return found
    return shutil.which("ffmpeg")


def find_ffprobe():
    env = os.environ.get("LOUDNESS_FIXER_FFPROBE")
    if env and os.path.isfile(env):
        return env
    for name in ("ffprobe.exe", "ffprobe"):
        found = _bundled(name)
        if found:
            return found
    return shutil.which("ffprobe")


def _run(cmd, timeout=FFMPEG_TIMEOUT):
    try:
        return subprocess.run(cmd, capture_output=True, text=True,
                              timeout=timeout)
    except FileNotFoundError as exc:
        raise LoudnessError(f"ffmpeg binary not found: {exc}")
    except subprocess.TimeoutExpired:
        raise LoudnessError("ffmpeg timed out")


# ----------------------------------------------------------------------
# probe / measure
# ----------------------------------------------------------------------
def probe_audio(path):
    """Return {duration, channels, sample_rate, codec, format, tags}.

    Uses ffprobe when available, otherwise parses `ffmpeg -i` output.
    Raises LoudnessError for files that are not readable audio.
    """
    if not os.path.isfile(path):
        raise LoudnessError(f"File not found: {path}")
    ffprobe = find_ffprobe()
    if ffprobe:
        cmd = [ffprobe, "-v", "quiet", "-print_format", "json",
               "-show_format", "-show_streams", path]
        proc = _run(cmd, timeout=60)
        if proc.returncode != 0:
            raise LoudnessError(
                f"ffprobe could not read this file: {path}")
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            raise LoudnessError(f"ffprobe returned bad JSON for {path}")
        audio = None
        for stream in data.get("streams", []):
            if stream.get("codec_type") == "audio":
                audio = stream
                break
        if audio is None:
            raise LoudnessError(f"No audio stream in file: {path}")
        fmt = data.get("format", {})
        tags = {}
        for src in (audio.get("tags", {}), fmt.get("tags", {})):
            for key, value in src.items():
                tags[key.lower()] = value
        return {
            "duration": float(fmt.get("duration") or
                              audio.get("duration") or 0.0),
            "channels": int(audio.get("channels") or 0),
            "sample_rate": int(audio.get("sample_rate") or 0),
            "codec": audio.get("codec_name", ""),
            "format": fmt.get("format_name", ""),
            "tags": tags,
        }
    # Fallback: parse `ffmpeg -i` stderr.
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise LoudnessError("Neither ffprobe nor ffmpeg was found.")
    proc = _run([ffmpeg, "-i", path], timeout=60)
    err = proc.stderr or ""
    dur = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    stream = re.search(r"Stream #\d+:\d+.*Audio: (\w+), (\d+) Hz, "
                       r"(\w+)", err)
    if not dur or not stream:
        raise LoudnessError(f"ffmpeg could not read this file: {path}")
    hours, minutes, seconds = dur.groups()
    layout = stream.group(3).lower()
    channels = {"mono": 1, "stereo": 2, "2.1": 3, "3.0": 3,
                "4.0": 4, "5.1": 6, "7.1": 8}.get(layout, 0)
    return {
        "duration": int(hours) * 3600 + int(minutes) * 60 + float(seconds),
        "channels": channels,
        "sample_rate": int(stream.group(2)),
        "codec": stream.group(1),
        "format": "",
        "tags": {},
    }


_JSON_RE = re.compile(r"\{[^{}]*\"input_i\"[^{}]*\}")


def measure_loudness(path):
    """Measure a file with loudnorm (pass 1).

    Returns {integrated, true_peak, lra, threshold, target_offset}
    in LUFS / dBTP / LU / dB. Raises LoudnessError on failure.
    """
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise LoudnessError("ffmpeg was not found.")
    if not os.path.isfile(path):
        raise LoudnessError(f"File not found: {path}")
    cmd = [ffmpeg, "-i", path, "-vn", "-sn", "-dn",
           "-af", ("loudnorm=I=-16:TP=-1:LRA=11:"
                   "print_format=json"),
           "-f", "null", "-"]
    proc = _run(cmd)
    match = _JSON_RE.search(proc.stderr or "")
    if not match:
        tail = (proc.stderr or "")[-600:]
        raise LoudnessError(
            f"loudnorm did not return a measurement for {path}:\n{tail}")
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        raise LoudnessError(f"loudnorm returned bad JSON for {path}")
    try:
        return {
            "integrated": float(data["input_i"]),
            "true_peak": float(data["input_tp"]),
            "lra": float(data["input_lra"]),
            "threshold": float(data["input_thresh"]),
            "target_offset": float(data["target_offset"]),
        }
    except (KeyError, ValueError, TypeError):
        raise LoudnessError(
            f"loudnorm measurement incomplete for {path}: {data}")


# ----------------------------------------------------------------------
# assess / targets
# ----------------------------------------------------------------------
def default_target(channels):
    """Podcast standard: mono -19 LUFS, anything else -16 LUFS."""
    return TARGET_MONO if channels == 1 else TARGET_STEREO


def assess_loudness(measured, target):
    """Classify a measurement against a target.

    Returns (status, messages). Status is one of:
    IN SPEC / TOO LOUD / TOO QUIET / PEAK TOO HIGH.
    """
    messages = []
    integrated = measured["integrated"]
    tp = measured["true_peak"]
    if tp > TARGET_TP:
        messages.append(
            f"True peak {tp:.1f} dBTP is over the -1 dBTP limit.")
    if integrated > target + TOLERANCE_LUFS:
        messages.append(
            f"Integrated {integrated:.1f} LUFS is "
            f"{integrated - target:.1f} LU over the {target:.0f} LUFS "
            f"target.")
    elif integrated < target - TOLERANCE_LUFS:
        messages.append(
            f"Integrated {integrated:.1f} LUFS is "
            f"{target - integrated:.1f} LU under the {target:.0f} LUFS "
            f"target.")
    if not messages:
        return "IN SPEC", [f"Integrated {integrated:.1f} LUFS, true "
                           f"peak {tp:.1f} dBTP — in spec."]
    if tp > TARGET_TP:
        return "PEAK TOO HIGH", messages
    if integrated > target + TOLERANCE_LUFS:
        return "TOO LOUD", messages
    return "TOO QUIET", messages


def output_name(src):
    """<name>_fixed<ext> in the same folder as the source."""
    base, ext = os.path.splitext(src)
    return f"{base}_fixed{ext}"


def check_extension(path):
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTS:
        raise LoudnessError(
            f"Unsupported file type '{ext or '(none)'}' — "
            f"supported: MP3, WAV, M4A.")
    return ext


# ----------------------------------------------------------------------
# normalize (pass 2)
# ----------------------------------------------------------------------
def normalize_file(src, dst=None, target_lufs=None, target_tp=TARGET_TP,
                   target_lra=TARGET_LRA, keep_metadata=False,
                   measured=None):
    """Normalize one file (loudnorm dual-pass, linear gain only).

    Returns a result dict with before/after measurements. The output
    is verified by measuring it again; the caller can check
    result["after"]["integrated"] against the target.
    Raises LoudnessError on failure.
    """
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise LoudnessError("ffmpeg was not found.")
    check_extension(src)
    if not os.path.isfile(src):
        raise LoudnessError(f"File not found: {src}")
    dst = dst or output_name(src)
    if os.path.abspath(dst) == os.path.abspath(src):
        raise LoudnessError("Output path must differ from the input.")
    info = probe_audio(src)
    if target_lufs is None:
        target_lufs = default_target(info["channels"])
    if measured is None:
        measured = measure_loudness(src)
    ext = os.path.splitext(dst)[1].lower()
    if ext not in CODECS:
        raise LoudnessError(
            f"Unsupported output type '{ext}' — supported: MP3, WAV, M4A.")
    codec, extra = CODECS[ext]
    filt = ("loudnorm=I={:.2f}:TP={:.2f}:LRA={:.2f}:"
            "measured_I={:.2f}:measured_TP={:.2f}:"
            "measured_LRA={:.2f}:measured_thresh={:.2f}:"
            "offset={:.2f}:linear=true").format(
                target_lufs, target_tp, target_lra,
                measured["integrated"], measured["true_peak"],
                measured["lra"], measured["threshold"],
                measured["target_offset"])
    cmd = [ffmpeg, "-y", "-i", src, "-vn", "-sn", "-dn",
           "-af", filt,
           "-map_metadata", "0" if keep_metadata else "-1",
           "-c:a", codec] + extra + [dst]
    proc = _run(cmd)
    if proc.returncode != 0 or not os.path.isfile(dst):
        tail = (proc.stderr or "")[-600:]
        raise LoudnessError(
            f"ffmpeg failed to normalize {src}:\n{tail}")
    after = measure_loudness(dst)
    return {
        "source": src,
        "output": dst,
        "target": target_lufs,
        "channels": info["channels"],
        "duration": info["duration"],
        "before": measured,
        "after": after,
        "keep_metadata": keep_metadata,
    }


# ----------------------------------------------------------------------
# licence key
# ----------------------------------------------------------------------
def validate_key(key):
    key = key.strip().upper()
    if not KEY_RE.match(key):
        return False
    return sum(int(ch, 16) for ch in key.split("-")[1]) % 16 == 0


def format_lufs(value):
    return f"{value:.1f} LUFS"


def format_tp(value):
    return f"{value:.1f} dBTP"
