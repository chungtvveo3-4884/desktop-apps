#!/usr/bin/env python3
"""Simple Lossless Video Trimmer — engine (v1.0).

Cut / merge / extract-audio from videos WITHOUT re-encoding, by
driving a bundled ffmpeg binary with stream-copy commands:

    trim:   ffmpeg -y -ss START -to END -i INPUT -c copy OUTPUT
    merge:  ffmpeg -y -f concat -safe 0 -i LIST.txt -c copy OUTPUT
    audio:  ffmpeg -y -i INPUT -vn -c:a copy OUTPUT

Everything here is pure logic except probe_video() and run_*(),
which shell out to ffmpeg. No network, no account.

HONEST LIMITS (shown in the GUI and the README — do not remove):
1. Cuts snap to the nearest keyframe. Lossless (stream-copy) cuts
   cannot start exactly on a non-keyframe, so the real cut point
   may be up to one keyframe interval away from the requested
   time. Frame-exact cuts need re-encoding, which this app does
   NOT do.
2. No effects, no transitions, no re-encoding, no repair. A
   corrupt or unreadable source file is reported as an error;
   the app never tries to fix it.
3. Merged segments must share the same codec / resolution /
   frame rate — the concat demuxer with -c copy cannot join
   mismatched streams. The app checks the probe info and refuses
   mismatches instead of producing a broken file.

Licence key: VIDTRIM- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): VIDTRIM-00000000.

Free limits: trim 1 segment per video, 3 videos per day.
Pro ($9.99 one-time): unlimited trims, multi-segment merge,
extract audio, batch folder.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import date

KEY_PREFIX = "VIDTRIM-"
KEY_RE = re.compile(r"^VIDTRIM-[0-9A-F]{8}$")
FREE_TRIMS_PER_DAY = 3

KEYFRAME_NOTE = (
    "Cuts snap to the nearest keyframe — the real cut point may be "
    "up to one keyframe interval away from the time you pick. "
    "Frame-exact cuts need re-encoding, which this app does not do."
)

_DURATION_RE = re.compile(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)")
_VIDEO_RE = re.compile(r"Stream #\d+:\d+.*Video: (\w+)[^,]*, [^,]*, (\d+)x(\d+)")
_AUDIO_RE = re.compile(r"Stream #\d+:\d+.*Audio: (\w+)")


# ----------------------------------------------------------------------
# time helpers
# ----------------------------------------------------------------------
def parse_time(text):
    """Parse 'SS', 'SS.s', 'MM:SS', 'HH:MM:SS' -> float seconds.

    Raises ValueError on anything else (empty, negative, a seconds
    or minutes field >= 60, non-numeric).
    """
    if text is None:
        raise ValueError("empty time")
    text = str(text).strip()
    if not text or text.startswith("-"):
        raise ValueError(f"bad time: {text!r}")
    parts = text.split(":")
    if len(parts) > 3:
        raise ValueError(f"bad time: {text!r}")
    try:
        nums = [float(p) for p in parts]
    except ValueError:
        raise ValueError(f"bad time: {text!r}")
    if any(n < 0 for n in nums):
        raise ValueError(f"bad time: {text!r}")
    if len(parts) == 1:
        return nums[0]
    if len(parts) == 2:
        # MM:SS — minutes may exceed 59, seconds must be < 60.
        if nums[1] >= 60 or parts[0].strip() == "" or "." in parts[0]:
            raise ValueError(f"bad time: {text!r}")
        return nums[0] * 60 + nums[1]
    # HH:MM:SS — minutes and seconds must be < 60.
    if nums[1] >= 60 or nums[2] >= 60 or "." in parts[0] or "." in parts[1]:
        raise ValueError(f"bad time: {text!r}")
    return nums[0] * 3600 + nums[1] * 60 + nums[2]


def format_time(seconds):
    """Float seconds -> 'M:SS.s' (or 'H:MM:SS.s' when >= 1 hour)."""
    seconds = max(0.0, float(seconds))
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    if h:
        return f"{h}:{m:02d}:{s:04.1f}"
    return f"{m}:{s:04.1f}"


def format_clock(seconds):
    """Float seconds -> 'HH:MM:SS' (ffmpeg -ss/-to argument form)."""
    seconds = max(0.0, float(seconds))
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


# ----------------------------------------------------------------------
# ffmpeg location
# ----------------------------------------------------------------------
def find_ffmpeg():
    """Locate the ffmpeg binary: next to the script/exe first (the
    bundled ffmpeg.exe on Windows), then PATH. Returns a path or ''.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    exe_dir = os.path.dirname(os.path.abspath(sys.executable))
    candidates = []
    for base in (here, exe_dir, getattr(sys, "_MEIPASS", here), os.getcwd()):
        for name in ("ffmpeg.exe", "ffmpeg"):
            candidates.append(os.path.join(base, name))
    for path in candidates:
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        for name in ("ffmpeg.exe", "ffmpeg"):
            path = os.path.join(directory, name)
            if os.path.isfile(path) and os.access(path, os.X_OK):
                return path
    return ""


# ----------------------------------------------------------------------
# probing
# ----------------------------------------------------------------------
def probe_video(path, ffmpeg=None):
    """Probe a video with `ffmpeg -i`. Returns a dict:
    {ok, duration, width, height, video_codec, audio_codec,
     has_audio, error}. Never raises for a bad file — ok=False.
    """
    ffmpeg = ffmpeg or find_ffmpeg()
    if not ffmpeg:
        return {"ok": False, "duration": 0.0, "width": 0, "height": 0,
                "video_codec": "", "audio_codec": "", "has_audio": False,
                "error": "ffmpeg not found"}
    if not os.path.isfile(path):
        return {"ok": False, "duration": 0.0, "width": 0, "height": 0,
                "video_codec": "", "audio_codec": "", "has_audio": False,
                "error": f"file not found: {path}"}
    try:
        proc = subprocess.run(
            [ffmpeg, "-hide_banner", "-i", path],
            capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "duration": 0.0, "width": 0, "height": 0,
                "video_codec": "", "audio_codec": "", "has_audio": False,
                "error": str(exc)}
    err = proc.stderr or ""
    dur = _DURATION_RE.search(err)
    vid = _VIDEO_RE.search(err)
    aud = _AUDIO_RE.search(err)
    if not dur or not vid:
        return {"ok": False, "duration": 0.0, "width": 0, "height": 0,
                "video_codec": "", "audio_codec": "", "has_audio": False,
                "error": "not a readable video file "
                         "(ffmpeg found no video stream)"}
    return {"ok": True,
            "duration": (int(dur.group(1)) * 3600
                         + int(dur.group(2)) * 60
                         + float(dur.group(3))),
            "width": int(vid.group(2)),
            "height": int(vid.group(3)),
            "video_codec": vid.group(1),
            "audio_codec": aud.group(1) if aud else "",
            "has_audio": bool(aud),
            "error": ""}


# ----------------------------------------------------------------------
# range validation
# ----------------------------------------------------------------------
def validate_range(start, end, duration=None):
    """Return an error string, or '' when the range is usable."""
    if start < 0:
        return "Start time cannot be negative."
    if end <= start:
        return (f"End ({format_time(end)}) must be after "
                f"Start ({format_time(start)}).")
    if duration:
        if start >= duration:
            return (f"Start ({format_time(start)}) is at or past the "
                    f"end of the video ({format_time(duration)}).")
        if end > duration:
            return (f"End ({format_time(end)}) is past the end of the "
                    f"video ({format_time(duration)}).")
    return ""


# ----------------------------------------------------------------------
# command builders (pure — no ffmpeg run)
# ----------------------------------------------------------------------
def build_trim_cmd(input_path, start, end, output_path, ffmpeg="ffmpeg"):
    """ffmpeg -ss START -to END -i INPUT -c copy OUTPUT.
    -ss before -i = fast keyframe seek; -to is the absolute end time.
    """
    return [ffmpeg, "-y", "-hide_banner",
            "-ss", format_clock(start), "-to", format_clock(end),
            "-i", input_path, "-c", "copy", output_path]


def concat_list_text(paths):
    """Concat-demuxer list file content. Single quotes in a path are
    escaped the way ffmpeg expects: ' -> '\\''."""
    lines = []
    for path in paths:
        escaped = path.replace("'", "'\\''")
        lines.append(f"file '{escaped}'")
    return "\n".join(lines) + "\n"


def build_merge_cmd(list_path, output_path, ffmpeg="ffmpeg"):
    return [ffmpeg, "-y", "-hide_banner",
            "-f", "concat", "-safe", "0", "-i", list_path,
            "-c", "copy", output_path]


def audio_output_ext(audio_codec):
    if audio_codec == "aac":
        return ".m4a"
    if audio_codec == "mp3":
        return ".mp3"
    # Any other codec: Matroska Audio accepts any audio codec
    # without re-encoding.
    return ".mka"


def build_extract_audio_cmd(input_path, output_path, ffmpeg="ffmpeg"):
    return [ffmpeg, "-y", "-hide_banner",
            "-i", input_path, "-vn", "-c:a", "copy", output_path]


# ----------------------------------------------------------------------
# output naming
# ----------------------------------------------------------------------
def suggest_output(input_path, suffix, ext=None):
    """Insert _suffix before the extension; if the name exists, add
    _1, _2, ... Never overwrites an existing file."""
    base, cur_ext = os.path.splitext(input_path)
    ext = ext if ext is not None else cur_ext
    candidate = f"{base}_{suffix}{ext}"
    n = 1
    while os.path.exists(candidate):
        candidate = f"{base}_{suffix}_{n}{ext}"
        n += 1
    return candidate


# ----------------------------------------------------------------------
# running ffmpeg
# ----------------------------------------------------------------------
def run_ffmpeg(cmd, timeout=600):
    """Run an ffmpeg command. Returns (returncode, stderr_tail)."""
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)
    err = (proc.stderr or "").strip()
    return proc.returncode, err[-2000:] if err else ""


def run_trim(input_path, start, end, output_path, ffmpeg=None):
    """Validate + run a trim. Returns (ok, message)."""
    ffmpeg = ffmpeg or find_ffmpeg()
    if not ffmpeg:
        return False, "ffmpeg not found"
    err = validate_range(start, end)
    if err:
        return False, err
    rc, tail = run_ffmpeg(
        build_trim_cmd(input_path, start, end, output_path, ffmpeg))
    if rc != 0 or not os.path.isfile(output_path):
        return False, f"ffmpeg failed (exit {rc}): {tail}"
    return True, f"Saved {os.path.basename(output_path)}"


def run_merge(segment_paths, output_path, ffmpeg=None):
    """Merge files listed in segment_paths (same codec/resolution).
    Returns (ok, message)."""
    ffmpeg = ffmpeg or find_ffmpeg()
    if not ffmpeg:
        return False, "ffmpeg not found"
    if len(segment_paths) < 2:
        return False, "Need at least 2 segments to merge."
    list_text = concat_list_text(segment_paths)
    tmp = tempfile.NamedTemporaryFile("w", suffix=".txt",
                                      delete=False, encoding="utf-8")
    try:
        tmp.write(list_text)
        tmp.close()
        rc, tail = run_ffmpeg(
            build_merge_cmd(tmp.name, output_path, ffmpeg))
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass
    if rc != 0 or not os.path.isfile(output_path):
        return False, f"ffmpeg failed (exit {rc}): {tail}"
    return True, f"Saved {os.path.basename(output_path)}"


def run_extract_audio(input_path, output_path, ffmpeg=None):
    ffmpeg = ffmpeg or find_ffmpeg()
    if not ffmpeg:
        return False, "ffmpeg not found"
    rc, tail = run_ffmpeg(
        build_extract_audio_cmd(input_path, output_path, ffmpeg))
    if rc != 0 or not os.path.isfile(output_path):
        return False, f"ffmpeg failed (exit {rc}): {tail}"
    return True, f"Saved {os.path.basename(output_path)}"


# ----------------------------------------------------------------------
# licence key
# ----------------------------------------------------------------------
def validate_key(key):
    key = (key or "").strip().upper()
    if not KEY_RE.match(key):
        return False
    return sum(int(ch, 16) for ch in key.split("-")[1]) % 16 == 0


# ----------------------------------------------------------------------
# free daily limit (3 trims / day, stored in the user's home dir)
# ----------------------------------------------------------------------
def default_usage_path():
    return os.path.join(os.path.expanduser("~"), ".vidtrim_usage.json")


def load_usage(path=None):
    path = path or default_usage_path()
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            return {}
        return {k: int(v) for k, v in data.items()
                if isinstance(v, (int, float))}
    except (OSError, ValueError):
        return {}


def save_usage(usage, path=None):
    path = path or default_usage_path()
    try:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(usage, fh)
        return True
    except OSError:
        return False


def free_trims_left(path=None, today=None):
    """How many free trims remain today (0..3)."""
    today = today or date.today().isoformat()
    return max(0, FREE_TRIMS_PER_DAY - load_usage(path).get(today, 0))


def record_free_trim(path=None, today=None):
    """Record one free trim. Returns True if a free trim was
    available and recorded, False when the daily limit is used up."""
    today = today or date.today().isoformat()
    usage = load_usage(path)
    if usage.get(today, 0) >= FREE_TRIMS_PER_DAY:
        return False
    usage[today] = usage.get(today, 0) + 1
    save_usage(usage, path)
    return True
