#!/usr/bin/env python3
"""Podcast Audiogram Maker — engine (v1.0).

Turn a podcast audio file into a vertical (9:16) or square (1:1)
video with an animated waveform, cover art, episode title and a
progress bar, by driving a bundled ffmpeg binary in TWO passes
(the cover is static, so it is composited once):

    pass 1: cover image -> scaled background (darkened) + square
            cover + title + subtitle -> one still PNG
    pass 2: [audio] -> showwaves (bars / wave / centre line)
            [base PNG, looped in memory] + waveform overlay
            drawbox -> progress bar whose width grows with t
            drawtext -> running time %{pts:hms}, total duration
    [audio] -> output, mapped straight from the input (copy when
    the codec fits MP4, AAC 192k otherwise)

Audio is stream-copied when the source codec already fits MP4
(mp3 / aac); anything else (wav, flac, ogg, ...) is re-encoded
to AAC 192k. Video is H.264, yuv420p, 30 fps, CRF 23, preset
veryfast. Output length = audio length (within ~0.1s).

Everything here is pure logic except probe_*() and run_render(),
which shell out to ffmpeg. No network, no account.

HONEST LIMITS (shown in the GUI and the README — do not remove):
1. No automatic captions. v1.0 has no speech-to-text, so the
   video shows the episode title, not a transcript.
2. Render time grows with episode length: a 60-minute episode
   takes minutes, not seconds, and the progress bar is only
   updated between files in a batch (ffmpeg runs in the
   foreground, one file at a time).
3. The waveform is the audio's amplitude envelope (showwaves),
   not a transcript or a loudness measurement.
4. A WAV/FLAC/OGG source is re-encoded to AAC 192k (MP3/AAC
   sources are copied untouched). Lossy in -> lossy out: the
   re-encode cannot restore quality lost in the source.
5. Title text is wrapped to at most 2 lines and truncated with
   an ellipsis when it still does not fit.

Licence key: AUDI- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): AUDI-00000000.

Free limits: 3 renders per run, Bars style only, 9:16 only,
one file at a time (no batch).
Pro ($14.99 one-time): unlimited renders, all 3 waveform
styles, 9:16 + 1:1, batch a whole queue, choose output folder.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
from datetime import date

KEY_PREFIX = "AUDI-"
KEY_RE = re.compile(r"^AUDI-[0-9A-F]{8}$")
FREE_RENDERS_PER_RUN = 3

SUPPORTED_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".flac",
                        ".ogg", ".opus", ".wma"}
SUPPORTED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
# Codecs the MP4 container accepts without re-encoding.
COPYABLE_AUDIO_CODECS = {"mp3", "aac"}

# Waveform styles: showwaves modes. "line" draws vertical bars,
# "p2p" draws a connected wave, "cline" draws a centred line.
# (ffmpeg showwaves has no circular mode, so v1.0 offers these 3.)
# draw=full + scale=sqrt are REQUIRED, not cosmetic: the default
# draw=scale renders a dim (max grey 141) thin line that is
# nearly invisible, and quiet audio barely registers. With
# draw=full the bars are full white (255); scale=sqrt lifts
# quiet passages (sqrt(0.06) = 0.24) so a soft voice still
# shows. Verified by pixel measurement 08/12/2026:
# LOUD line/full+sqrt bright_frac 0.39, QUIET 0.098 (vs 0.02 /
# 0.001 with the defaults).
STYLES = {
    "bars": {"mode": "line", "label": "Bars"},
    "wave": {"mode": "p2p", "label": "Wave"},
    "center": {"mode": "cline", "label": "Center line"},
}
FREE_STYLES = ["bars"]

ASPECTS = {
    "9:16": (1080, 1920),
    "1:1": (1080, 1080),
}
FREE_ASPECTS = ["9:16"]

BG_COLORS = {
    "Dark navy": "0x16233d",
    "Charcoal": "0x1c1c1c",
    "Deep purple": "0x2d1b4e",
    "Teal": "0x0f3d3e",
    "Maroon": "0x4a1620",
}

# Layout per aspect: cover size/y, title y + size, subtitle y +
# size, waveform y + height, progress y, time y.
LAYOUTS = {
    "9:16": {"cover": 720, "cover_y": 150,
             "title_y": 910, "title_size": 56, "title_lh": 70,
             "sub_y": 1080, "sub_size": 36,
             "wave_y": 1200, "wave_h": 380,
             "progress_y": 1660, "time_y": 1690, "time_size": 30},
    "1:1": {"cover": 440, "cover_y": 80,
            "title_y": 560, "title_size": 48, "title_lh": 60,
            "sub_y": 690, "sub_size": 32,
            "wave_y": 750, "wave_h": 180,
            "progress_y": 970, "time_y": 995, "time_size": 28},
}

_DURATION_RE = re.compile(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)")
_VIDEO_RE = re.compile(r"Stream #\d+:\d+.*Video: (\w+).*?, (\d+)x(\d+)")
_AUDIO_RE = re.compile(r"Stream #\d+:\d+.*Audio: (\w+)[^,]*, (\d+) Hz, ([^,]*)")


class AudiogramError(Exception):
    """Anything the user can fix (bad file, missing ffmpeg, ...)."""


# ----------------------------------------------------------------------
# time helpers
# ----------------------------------------------------------------------
def format_time(seconds):
    """Float seconds -> 'M:SS' (or 'H:MM:SS' when >= 1 hour)."""
    seconds = max(0.0, float(seconds))
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def check_extension(path, allowed, what):
    ext = os.path.splitext(path)[1].lower()
    if ext not in allowed:
        raise AudiogramError(
            f"{what} not supported: {os.path.basename(path)} "
            f"({ext or 'no extension'}). Supported: "
            + ", ".join(sorted(allowed)))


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
    for base in (here, exe_dir, getattr(sys, "_MEIPASS", here),
                 os.getcwd()):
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


def find_font(bold=True):
    """Locate the bundled DejaVu font for drawtext: next to the
    script/exe first (PyInstaller --add-data 'fonts' folder), then
    the system font dir. Returns a path or ''."""
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(here, "fonts", name),
        os.path.join(getattr(sys, "_MEIPASS", here), "fonts", name),
        os.path.join(here, name),
        "/usr/share/fonts/truetype/dejavu/" + name,
        "C:\\Windows\\Fonts\\arial.ttf" if bold else
        "C:\\Windows\\Fonts\\arial.ttf",
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return ""


# ----------------------------------------------------------------------
# probing
# ----------------------------------------------------------------------
def _probe(path, ffmpeg):
    if not ffmpeg:
        return {"ok": False, "error": "ffmpeg not found"}
    if not os.path.isfile(path):
        return {"ok": False, "error": f"file not found: {path}"}
    try:
        proc = subprocess.run(
            [ffmpeg, "-hide_banner", "-i", path],
            capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "error": str(exc)}
    err = proc.stderr or ""
    dur = _DURATION_RE.search(err)
    vid = _VIDEO_RE.search(err)
    aud = _AUDIO_RE.search(err)
    return {"ok": bool(dur),
            "duration": (int(dur.group(1)) * 3600
                         + int(dur.group(2)) * 60
                         + float(dur.group(3))) if dur else 0.0,
            "width": int(vid.group(2)) if vid else 0,
            "height": int(vid.group(3)) if vid else 0,
            "video_codec": vid.group(1) if vid else "",
            "audio_codec": aud.group(1) if aud else "",
            "sample_rate": int(aud.group(2)) if aud else 0,
            "channels": (aud.group(3).strip() if aud else ""),
            "has_audio": bool(aud),
            "has_video": bool(vid),
            "error": "" if dur else "ffmpeg could not read this file"}


def probe_audio(path, ffmpeg=None):
    """Probe an audio file. Returns {ok, duration, audio_codec,
    sample_rate, channels, error}. Never raises for a bad file."""
    ffmpeg = ffmpeg or find_ffmpeg()
    try:
        check_extension(path, SUPPORTED_AUDIO_EXTS, "Audio file")
    except AudiogramError as exc:
        return {"ok": False, "duration": 0.0, "audio_codec": "",
                "sample_rate": 0, "channels": "", "error": str(exc)}
    info = _probe(path, ffmpeg)
    if not info["ok"]:
        return {"ok": False, "duration": 0.0, "audio_codec": "",
                "sample_rate": 0, "channels": "",
                "error": info["error"]}
    if not info["has_audio"]:
        return {"ok": False, "duration": 0.0, "audio_codec": "",
                "sample_rate": 0, "channels": "",
                "error": "no audio stream in this file"}
    info["error"] = ""
    return info


def probe_output(path, ffmpeg=None):
    """Probe a rendered video. Returns {ok, duration, width,
    height, video_codec, audio_codec, has_audio, error}."""
    ffmpeg = ffmpeg or find_ffmpeg()
    info = _probe(path, ffmpeg)
    if not info["ok"]:
        return {"ok": False, "duration": 0.0, "width": 0, "height": 0,
                "video_codec": "", "audio_codec": "", "has_audio": False,
                "error": info["error"]}
    return info


def probe_image(path, ffmpeg=None):
    """Probe a cover image. Returns {ok, width, height, error}.
    Still images have no Duration line, so this parses the Video
    stream line directly instead of reusing _probe()."""
    ffmpeg = ffmpeg or find_ffmpeg()
    try:
        check_extension(path, SUPPORTED_IMAGE_EXTS, "Cover image")
    except AudiogramError as exc:
        return {"ok": False, "width": 0, "height": 0, "error": str(exc)}
    if not ffmpeg:
        return {"ok": False, "width": 0, "height": 0,
                "error": "ffmpeg not found"}
    if not os.path.isfile(path):
        return {"ok": False, "width": 0, "height": 0,
                "error": f"file not found: {path}"}
    try:
        proc = subprocess.run(
            [ffmpeg, "-hide_banner", "-i", path],
            capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "width": 0, "height": 0, "error": str(exc)}
    vid = _VIDEO_RE.search(proc.stderr or "")
    if not vid:
        return {"ok": False, "width": 0, "height": 0,
                "error": "not a readable image file"}
    return {"ok": True, "width": int(vid.group(2)),
            "height": int(vid.group(3)), "error": ""}


# ----------------------------------------------------------------------
# title wrapping
# ----------------------------------------------------------------------
def wrap_title(title, fontsize, max_width=980, max_lines=2):
    """Wrap a title to at most max_lines lines, truncating with an
    ellipsis when it still does not fit. Character width is
    estimated at 0.55 * fontsize (DejaVu Bold average)."""
    title = " ".join((title or "").split())
    if not title:
        return []
    per_line = max(8, int(max_width / (fontsize * 0.55)))
    lines = textwrap.wrap(title, width=per_line) or [title]
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        # Trim the last line so the ellipsis fits.
        last = lines[-1]
        while len(last) > per_line - 1 and last:
            last = last[:last.rfind(" ") if " " in last else -1].strip()
            if not last:
                last = lines[-1][:per_line - 1]
                break
        lines[-1] = last + "\u2026"
    return lines


# ----------------------------------------------------------------------
# drawtext escaping
# ----------------------------------------------------------------------
def escape_drawtext(text):
    """Escape a literal string for drawtext=text='...': backslash,
    single quote, colon and percent are special to the filter
    parser / drawtext expansion."""
    return (text.replace("\\", "\\\\")
                .replace("'", "\\'")
                .replace(":", "\\:")
                .replace("%", "\\%"))


def escape_filter_path(path):
    """Escape a file path used inside a filter argument: backslash
    and colon are special (Windows drive letters contain ':')."""
    return path.replace("\\", "\\\\").replace(":", "\\:")


# ----------------------------------------------------------------------
# filter graph
# ----------------------------------------------------------------------
def _write_text_file(text_dir, name, text):
    """Write one drawtext line to a file; returns its path."""
    path = os.path.join(text_dir, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def build_base_filter(cover_path, title, subtitle, aspect, bg_color,
                      font_bold, font_plain, text_dir):
    """Filter for the ONE static base frame: background colour,
    darkened cover behind everything, square cover art, title
    (max 2 lines) and subtitle. Returns (filter_string,
    needs_cover_input). Writes one text file per drawn line
    into text_dir (the caller owns that directory).

    Title text goes through drawtext=textfile=...:expansion=none,
    NOT text='...': the filtergraph parser unescapes \' twice,
    so a title with an apostrophe ("It's", "Don't") silently
    broke the whole graph (08/12: [vout] vanished, base render
    failed); and a bare % in the text makes drawtext drop the
    whole line. textfile + expansion=none renders quotes,
    colons, backslashes and % literally. Verified 08/12/2026.

    The base is composited ONCE (one frame) because scaling the
    cover every frame made a 6s render take ~110s; the main
    render then just loops this still image.
    """
    if aspect not in ASPECTS:
        raise AudiogramError(f"unknown aspect: {aspect!r}")
    width, height = ASPECTS[aspect]
    lay = LAYOUTS[aspect]
    steps = []
    n = [0]

    def nxt():
        n[0] += 1
        return f"s{n[0]}"

    steps.append(f"color=c={bg_color}:s={width}x{height}:r=30[bg]")
    base = "bg"
    if cover_path:
        steps.append(
            f"[0:v]scale={width}:{height}"
            ":force_original_aspect_ratio=increase,"
            f"crop={width}:{height},format=rgba,"
            "colorchannelmixer=aa=0.45[bgimg]")
        out = nxt()
        steps.append(f"[bg][bgimg]overlay=0:0[{out}]")
        base = out
        cover = lay["cover"]
        steps.append(
            f"[0:v]scale={cover}:{cover}"
            ":force_original_aspect_ratio=increase,"
            f"crop={cover}:{cover}[cover]")
        out = nxt()
        steps.append(
            f"[{base}][cover]overlay=(W-w)/2:{lay['cover_y']}[{out}]")
        base = out
    for i, line in enumerate(wrap_title(title, lay["title_size"])):
        y = lay["title_y"] + i * lay["title_lh"]
        out = nxt()
        tfile = _write_text_file(text_dir, f"title_{i}.txt", line)
        steps.append(
            "[{b}]drawtext=fontfile={f}:textfile={t}:expansion=none"
            ":fontsize={s}:fontcolor=white:x=(w-text_w)/2:y={y}"
            "[{o}]".format(
                b=base, f=escape_filter_path(font_bold),
                t=escape_filter_path(tfile), s=lay["title_size"],
                y=y, o=out))
        base = out
    if (subtitle or "").strip():
        sub = " ".join(subtitle.split())
        out = nxt()
        tfile = _write_text_file(text_dir, "subtitle.txt", sub)
        steps.append(
            "[{b}]drawtext=fontfile={f}:textfile={t}:expansion=none"
            ":fontsize={s}:fontcolor=#cccccc:x=(w-text_w)/2:y={y}"
            "[{o}]".format(
                b=base, f=escape_filter_path(font_plain),
                t=escape_filter_path(tfile), s=lay["sub_size"],
                y=lay["sub_y"], o=out))
        base = out
    # The last step's output is the frame.
    steps[-1] = steps[-1].rsplit("[", 1)[0] + "[vout]"
    return ";".join(steps), bool(cover_path)


def build_filter(style, aspect, font_plain, duration):
    """Filter for the main render. Inputs: [0:a] audio,
    [1:v] looped base frame (built once by build_base_filter).
    Adds the animated waveform, the progress bar and the
    running / total time. Pure — no ffmpeg run."""
    if style not in STYLES:
        raise AudiogramError(f"unknown waveform style: {style!r}")
    if aspect not in ASPECTS:
        raise AudiogramError(f"unknown aspect: {aspect!r}")
    width, height = ASPECTS[aspect]
    lay = LAYOUTS[aspect]
    mode = STYLES[style]["mode"]
    steps = []
    n = [0]

    def nxt():
        n[0] += 1
        return f"s{n[0]}"

    # Waveform from the audio (the output audio is mapped
    # straight from input 0:a, never through the filter, so it
    # can be stream-copied when the codec fits MP4).
    steps.append(
        f"[0:a]showwaves=s={width - 100}x{lay['wave_h']}:mode={mode}"
        f":colors=white:rate=30:draw=full:scale=sqrt[wave]")
    # Loop the single base frame in memory (loop=loop=-1:size=1)
    # instead of re-decoding the PNG every frame: -loop 1 on the
    # image input re-decodes per frame and cost ~100ms/frame.
    steps.append("[1:v]loop=loop=-1:size=1:start=0[base]")
    out = nxt()
    steps.append(
        f"[base][wave]overlay=(W-w)/2:{lay['wave_y']}[{out}]")
    base = out
    # Progress bar: full track + growing fill.
    # The fill is 20 stepped boxes, NOT one drawbox with
    # w='980*t/DURATION': drawbox's w-expression does NOT track
    # frame time in this ffmpeg build — it freezes at one value
    # (measured 08/12: full width from t=0 with t=fill, frozen
    # 734px with t=3), and crop's w-expression fails at config
    # because t is undefined there. The timeline enable= option
    # DOES track t in seconds (verified 08/12: fill edge 294 /
    # 539 / 784 at t=1.5 / 2.5 / 3.5 of 4s), so each step box
    # turns on at its start time and stays on.
    py = lay["progress_y"]
    out = nxt()
    steps.append(
        f"[{base}]drawbox=x=50:y={py}:w={width - 100}:h=12"
        f":color=white@0.25:t=fill[{out}]")
    base = out
    PROGRESS_STEPS = 20
    bar_w = width - 100
    for i in range(PROGRESS_STEPS):
        start = duration * i / PROGRESS_STEPS
        w = bar_w * (i + 1) // PROGRESS_STEPS
        out = nxt()
        steps.append(
            f"[{base}]drawbox=x=50:y={py}:w={w}:h=12"
            f":color=white:t=fill"
            f":enable='between(t,{start:.3f},{duration:.3f})'"
            f"[{out}]")
        base = out
    # Running time (left) + total duration (right).
    ty = lay["time_y"]
    out = nxt()
    steps.append(
        "[{b}]drawtext=fontfile={f}:text='%{{pts\\:hms}}'"
        ":fontsize={s}:fontcolor=white:x=50:y={y}[{o}]".format(
            b=base, f=escape_filter_path(font_plain),
            s=lay["time_size"], y=ty, o=out))
    base = out
    total = format_time(duration)
    tw = len(total) * lay["time_size"] * 0.6
    steps.append(
        "[{b}]drawtext=fontfile={f}:text='{t}':fontsize={s}"
        ":fontcolor=white:x=w-{tw:.0f}-50:y={y}[vout]".format(
            b=base, f=escape_filter_path(font_plain),
            t=escape_drawtext(total), s=lay["time_size"],
            tw=tw, y=ty))
    return ";".join(steps)


def audio_copy_ok(audio_codec):
    """True when the source audio codec can be copied into MP4."""
    return (audio_codec or "").lower() in COPYABLE_AUDIO_CODECS


def build_base_cmd(cover_path, output_png, title="", subtitle="",
                   aspect="9:16", bg_color="0x16233d", ffmpeg="ffmpeg",
                   text_dir=None):
    """Build the ffmpeg command that composites the one static
    base frame (background + cover + title + subtitle) to a PNG.
    Writes the title/subtitle text files into text_dir (created
    by the caller when None — a fresh temp dir that the caller
    must delete after the run). Raises AudiogramError on bad
    aspect/fonts."""
    if text_dir is None:
        text_dir = tempfile.mkdtemp(prefix="audiogram_text_")
    font_bold = find_font(bold=True)
    font_plain = find_font(bold=False)
    if not font_bold or not font_plain:
        raise AudiogramError(
            "bundled fonts not found (DejaVuSans*.ttf)")
    filt, needs_cover = build_base_filter(
        cover_path, title, subtitle, aspect, bg_color,
        font_bold, font_plain, text_dir)
    cmd = [ffmpeg, "-y", "-hide_banner"]
    if needs_cover:
        cmd += ["-i", cover_path]
    cmd += ["-filter_complex", filt, "-map", "[vout]",
            "-frames:v", "1", output_png]
    return cmd


def build_render_cmd(audio_path, base_path, output_path, style="bars",
                     aspect="9:16", duration=None, ffmpeg="ffmpeg",
                     audio_codec=""):
    """Build the ffmpeg command for the main render: loop the
    static base frame, overlay the animated waveform, progress
    bar and time, and map the audio straight from the input.
    Pure — no run. Raises AudiogramError on bad style/aspect/
    duration."""
    if duration is None or duration <= 0:
        raise AudiogramError("cannot render: unknown audio duration")
    font_plain = find_font(bold=False)
    if not font_plain:
        raise AudiogramError(
            "bundled fonts not found (DejaVuSans*.ttf)")
    filt = build_filter(style, aspect, font_plain, duration)
    cmd = [ffmpeg, "-y", "-hide_banner"]
    # Loop the still base image so the video track lasts the
    # whole episode; -shortest on the output ends it at the audio.
    cmd += ["-i", audio_path,
            "-loop", "1", "-framerate", "30", "-i", base_path,
            "-filter_complex", filt,
            # Video comes from the filter; audio is mapped straight
            # from the input so -c:a copy stays legal (filtering +
            # streamcopy cannot be combined on one stream).
            "-map", "[vout]", "-map", "0:a",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-preset", "veryfast", "-crf", "23", "-r", "30"]
    if audio_copy_ok(audio_codec):
        cmd += ["-c:a", "copy"]
    else:
        cmd += ["-c:a", "aac", "-b:a", "192k"]
    cmd += ["-shortest", "-t", f"{duration:.3f}", output_path]
    return cmd


# ----------------------------------------------------------------------
# output naming
# ----------------------------------------------------------------------
def suggest_output(input_path, outdir=None, suffix="audiogram"):
    """<name>_audiogram.mp4 next to the source (or in outdir);
    _1, _2, ... when the name exists. Never overwrites."""
    name = os.path.splitext(os.path.basename(input_path))[0]
    folder = outdir or os.path.dirname(os.path.abspath(input_path))
    candidate = os.path.join(folder, f"{name}_{suffix}.mp4")
    n = 1
    while os.path.exists(candidate):
        candidate = os.path.join(folder, f"{name}_{suffix}_{n}.mp4")
        n += 1
    return candidate


# ----------------------------------------------------------------------
# running ffmpeg
# ----------------------------------------------------------------------
def run_ffmpeg(cmd, timeout=3600):
    """Run an ffmpeg command. Returns (returncode, stderr_tail)."""
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)
    err = (proc.stderr or "").strip()
    return proc.returncode, err[-2000:] if err else ""


def render_base(cover_path, output_png, title="", subtitle="",
                aspect="9:16", bg_color="0x16233d", ffmpeg=None,
                timeout=120, work_dir=None):
    """Composite the one static base frame to a PNG.
    Returns (ok, message_or_path). Title/subtitle text files
    live in work_dir (or a fresh temp dir that is deleted
    after the run)."""
    ffmpeg = ffmpeg or find_ffmpeg()
    if not ffmpeg:
        return False, "ffmpeg not found"
    own_dir = work_dir is None
    text_dir = work_dir or tempfile.mkdtemp(prefix="audiogram_text_")
    try:
        try:
            cmd = build_base_cmd(
                cover_path, output_png, title=title, subtitle=subtitle,
                aspect=aspect, bg_color=bg_color, ffmpeg=ffmpeg,
                text_dir=text_dir)
        except AudiogramError as exc:
            return False, str(exc)
        rc, tail = run_ffmpeg(cmd, timeout=timeout)
        if rc != 0 or not os.path.isfile(output_png):
            return False, f"base image failed (exit {rc}): {tail}"
    finally:
        if own_dir:
            import shutil
            shutil.rmtree(text_dir, ignore_errors=True)
    return True, output_png


def render_one(audio_path, cover_path=None, output_path=None, title="",
               subtitle="", style="bars", aspect="9:16",
               bg_color="0x16233d", outdir=None, ffmpeg=None,
               timeout=3600):
    """Render one audiogram in two steps: (1) composite the
    static base frame once, (2) loop it under the animated
    waveform. Returns (ok, message, output_path). Audio is
    copied when the codec fits MP4; if the copy fails (e.g. a
    codec the muxer rejects), it retries once with AAC.
    """
    ffmpeg = ffmpeg or find_ffmpeg()
    if not ffmpeg:
        return False, "ffmpeg not found — the app cannot render", None
    if not os.path.isfile(audio_path):
        return False, f"audio file not found: {audio_path}", None
    try:
        check_extension(audio_path, SUPPORTED_AUDIO_EXTS, "Audio file")
    except AudiogramError as exc:
        return False, str(exc), None
    if cover_path:
        try:
            check_extension(cover_path, SUPPORTED_IMAGE_EXTS,
                            "Cover image")
        except AudiogramError as exc:
            return False, str(exc), None
        if not os.path.isfile(cover_path):
            return False, f"cover image not found: {cover_path}", None
    info = probe_audio(audio_path, ffmpeg)
    if not info["ok"]:
        return False, info["error"], None
    if not title:
        title = os.path.splitext(os.path.basename(audio_path))[0]
    output_path = output_path or suggest_output(
        audio_path, outdir=outdir)
    tmpdir = tempfile.mkdtemp(prefix="audiogram_base_")
    try:
        base_png = os.path.join(tmpdir, "base.png")
        ok, msg = render_base(
            cover_path, base_png, title=title, subtitle=subtitle,
            aspect=aspect, bg_color=bg_color, ffmpeg=ffmpeg,
            work_dir=tmpdir)
        if not ok:
            return False, msg, None
        try:
            cmd = build_render_cmd(
                audio_path, base_png, output_path, style=style,
                aspect=aspect, duration=info["duration"],
                ffmpeg=ffmpeg, audio_codec=info["audio_codec"])
        except AudiogramError as exc:
            return False, str(exc), None
        rc, tail = run_ffmpeg(cmd, timeout=timeout)
        if rc != 0 or not os.path.isfile(output_path):
            # Copy failed (codec the MP4 muxer rejects): retry once
            # with AAC instead of giving up.
            if audio_copy_ok(info["audio_codec"]):
                try:
                    cmd2 = build_render_cmd(
                        audio_path, base_png, output_path, style=style,
                        aspect=aspect, duration=info["duration"],
                        ffmpeg=ffmpeg, audio_codec="wav")
                except AudiogramError as exc:
                    return False, str(exc), None
                rc, tail = run_ffmpeg(cmd2, timeout=timeout)
            if rc != 0 or not os.path.isfile(output_path):
                return False, f"ffmpeg failed (exit {rc}): {tail}", None
    finally:
        try:
            import shutil
            shutil.rmtree(tmpdir, ignore_errors=True)
        except OSError:
            pass
    out = probe_output(output_path, ffmpeg)
    if not out["ok"] or not out["has_audio"]:
        return False, "rendered file failed verification " \
                      "(no video/audio track)", output_path
    return True, f"Saved {os.path.basename(output_path)} " \
                 f"({format_time(out['duration'])}, " \
                 f"{out['width']}x{out['height']})", output_path
    if not out["ok"] or not out["has_audio"]:
        return False, "rendered file failed verification " \
                      "(no video/audio track)", output_path
    return True, f"Saved {os.path.basename(output_path)} " \
                 f"({format_time(out['duration'])}, " \
                 f"{out['width']}x{out['height']})", output_path


# ----------------------------------------------------------------------
# licence key
# ----------------------------------------------------------------------
def validate_key(key):
    key = (key or "").strip().upper()
    if not KEY_RE.match(key):
        return False
    return sum(int(ch, 16) for ch in key.split("-")[1]) % 16 == 0


# ----------------------------------------------------------------------
# free render limit (3 renders per run, in-memory counter)
# ----------------------------------------------------------------------
def free_renders_left(rendered_count):
    return max(0, FREE_RENDERS_PER_RUN - int(rendered_count))


# ----------------------------------------------------------------------
# usage counter on disk (informational only — the Free limit is
# enforced per run in the GUI; the file just records totals)
# ----------------------------------------------------------------------
def default_usage_path():
    return os.path.join(os.path.expanduser("~"), ".audiogram_usage.json")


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


def record_render(path=None, today=None):
    """Record one completed render (any tier) for the totals file."""
    today = today or date.today().isoformat()
    usage = load_usage(path)
    usage[today] = usage.get(today, 0) + 1
    save_usage(usage, path)
    return usage[today]
