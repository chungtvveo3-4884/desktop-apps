#!/usr/bin/env python3
"""Test suite for Podcast Audiogram Maker (v1.0) — run from
26_PodcastAudiogram/:
    python3 test_desktop.py
Exit 0 = all pass. No network, no GUI. Regenerates samples first.
Every render assertion runs REAL ffmpeg on generated audio and
checks the real MP4 output (1080x1920 or 1080x1080 video track,
audio track, duration within +-0.2s); nothing is mocked.
"""

import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import audiogram  # noqa: E402
import tests.make_samples as make_samples  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(ROOT, "samples")
TMP = tempfile.mkdtemp(prefix="audiogram_test_")

PASSED = 0
FAILED = 0


def check(name, condition, detail=""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  PASS {name}")
    else:
        FAILED += 1
        print(f"  FAIL {name} {detail}")


def wave_bright_frac(video_path, x, y, w, h, t):
    """Fraction of pixels brighter than 128 in the waveform region
    of one frame (cropped to grey rawvideo, measured in pure
    Python). Regression check for the 08/12 bug where the
    waveform rendered dim/invisible (default draw=scale)."""
    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", str(t),
           "-i", video_path, "-frames:v", "1", "-vf",
           f"crop={w}:{h}:{x}:{y},format=gray",
           "-f", "rawvideo", "-"]
    proc = subprocess.run(cmd, capture_output=True)
    raw = proc.stdout
    if len(raw) < w * h:
        return -1.0
    bright = sum(1 for b in raw[:w * h] if b > 128)
    return bright / (w * h)


def bar_right_edge(video_path, y, t):
    """Rightmost bright column of the progress-bar band at time
    t (x from 0..1080, band y..y+11). Regression check for the
    08/12 bug where the drawbox fill stayed full width from t=0
    (drawbox w-expression does not track frame time)."""
    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", str(t),
           "-i", video_path, "-frames:v", "1", "-vf",
           f"crop=1080:12:0:{y},format=gray",
           "-f", "rawvideo", "-"]
    proc = subprocess.run(cmd, capture_output=True)
    raw = proc.stdout
    if len(raw) < 1080 * 12:
        return -1
    edge = -1
    for x in range(1080):
        col_bright = any(raw[r * 1080 + x] > 200 for r in range(12))
        if col_bright:
            edge = x
    return edge


def main():
    make_samples.main()
    ep1 = os.path.join(SAMPLES, "sample_ep1.mp3")
    ep2 = os.path.join(SAMPLES, "sample_ep2.wav")
    cover = os.path.join(SAMPLES, "sample_cover.png")
    bad = os.path.join(SAMPLES, "sample_bad.txt")

    # --- probing ------------------------------------------------------
    info = audiogram.probe_audio(ep1)
    check("probe mp3 ok", info["ok"] and info["audio_codec"] == "mp3")
    check("probe mp3 duration 6.0s",
          abs(info["duration"] - 6.0) < 0.2, str(info["duration"]))
    check("probe mp3 stereo", info["channels"] == "stereo")
    info2 = audiogram.probe_audio(ep2)
    check("probe wav ok", info2["ok"]
          and info2["audio_codec"] == "pcm_s16le")
    check("probe wav duration 3.0s",
          abs(info2["duration"] - 3.0) < 0.2, str(info2["duration"]))
    badinfo = audiogram.probe_audio(bad)
    check("probe txt rejected", not badinfo["ok"])
    check("probe missing file rejected",
          not audiogram.probe_audio(
              os.path.join(SAMPLES, "nope.mp3"))["ok"])
    cinfo = audiogram.probe_image(cover)
    check("probe cover ok", cinfo["ok"] and cinfo["width"] == 1200
          and cinfo["height"] == 1200, str(cinfo))
    check("probe cover txt rejected",
          not audiogram.probe_image(bad)["ok"])
    check("ffmpeg found", bool(audiogram.find_ffmpeg()))
    check("fonts found", bool(audiogram.find_font(True))
          and bool(audiogram.find_font(False)))

    # --- title wrapping / escaping ------------------------------------
    lines = audiogram.wrap_title("Ep 12 — The Last Train", 56)
    check("wrap short title 1 line", lines == ["Ep 12 — The Last Train"],
          str(lines))
    long_title = ("The Locked Study: A Collector Dies Behind A Locked "
                  "Door And Nobody Heard A Sound")
    lines = audiogram.wrap_title(long_title, 56)
    check("wrap long title max 2 lines", 1 <= len(lines) <= 2,
          str(lines))
    check("wrap long title has ellipsis",
          lines[-1].endswith("\u2026"), str(lines))
    check("wrap empty title", audiogram.wrap_title("", 56) == [])
    check("escape colon",
          audiogram.escape_drawtext("a:b") == "a\\:b")
    check("escape quote",
          audiogram.escape_drawtext("it's") == "it\\'s")
    check("escape backslash",
          audiogram.escape_drawtext("a\\b") == "a\\\\b")
    check("escape percent",
          audiogram.escape_drawtext("100%") == "100\\%")

    # --- licence keys ---------------------------------------------------
    check("key AUDI-00000000 valid",
          audiogram.validate_key("AUDI-00000000"))
    check("key AUDI-11111119 valid (digit sum 16)",
          audiogram.validate_key("AUDI-11111119"))
    check("key AUDI-0000000F rejected (digit sum 15)",
          not audiogram.validate_key("AUDI-0000000F"))
    check("key lowercase accepted",
          audiogram.validate_key("audi-00000000"))
    check("empty key rejected", not audiogram.validate_key(""))
    check("wrong prefix rejected",
          not audiogram.validate_key("VIDTRIM-00000000"))
    check("short key rejected",
          not audiogram.validate_key("AUDI-0000000"))

    # --- free limit -----------------------------------------------------
    check("free renders left 3 at 0",
          audiogram.free_renders_left(0) == 3)
    check("free renders left 1 at 2",
          audiogram.free_renders_left(2) == 1)
    check("free renders left 0 at 3",
          audiogram.free_renders_left(3) == 0)
    check("free renders left never negative",
          audiogram.free_renders_left(9) == 0)

    # --- audio copy rules ----------------------------------------------
    check("mp3 copies", audiogram.audio_copy_ok("mp3"))
    check("aac copies", audiogram.audio_copy_ok("aac"))
    check("wav re-encodes", not audiogram.audio_copy_ok("pcm_s16le"))
    check("flac re-encodes", not audiogram.audio_copy_ok("flac"))
    check("empty codec re-encodes", not audiogram.audio_copy_ok(""))

    # --- output naming ---------------------------------------------------
    out = audiogram.suggest_output(ep1, outdir=TMP)
    check("suggest output name",
          os.path.basename(out) == "sample_ep1_audiogram.mp4", out)
    open(out, "w").close()
    out2 = audiogram.suggest_output(ep1, outdir=TMP)
    check("suggest output no overwrite",
          os.path.basename(out2) == "sample_ep1_audiogram_1.mp4", out2)

    # --- base frame filter (pure) ---------------------------------------
    text_dir = tempfile.mkdtemp(prefix="audiogram_text_test_")
    bfilt, needs = audiogram.build_base_filter(
        cover, "Ep 12", "Midnight Case Files", "9:16", "0x16233d",
        audiogram.find_font(True), audiogram.find_font(False),
        text_dir)
    check("base filter needs cover input", needs)
    check("base filter uses textfile (not text=)",
          "textfile=" in bfilt and "expansion=none" in bfilt)
    check("base filter darkens cover", "colorchannelmixer=aa=0.45"
          in bfilt)
    with open(os.path.join(text_dir, "title_0.txt"),
              encoding="utf-8") as fh:
        check("base filter title file content",
              fh.read() == "Ep 12")
    with open(os.path.join(text_dir, "subtitle.txt"),
              encoding="utf-8") as fh:
        check("base filter subtitle file content",
              fh.read() == "Midnight Case Files")
    bfilt2, needs2 = audiogram.build_base_filter(
        None, "T", "", "1:1", "0x1c1c1c",
        audiogram.find_font(True), audiogram.find_font(False),
        text_dir)
    check("base filter no cover input", not needs2)
    check("base filter 1:1 size", "s=1080x1080" in bfilt2)
    try:
        audiogram.build_base_filter(cover, "T", "", "4:3", "0x16233d",
                                    "f", "f", text_dir)
        check("base filter bad aspect rejected", False)
    except audiogram.AudiogramError:
        check("base filter bad aspect rejected", True)
    ok, msg = audiogram.render_base(
        cover, os.path.join(TMP, "base.png"),
        title="Ep 12", subtitle="Midnight Case Files", aspect="9:16")
    check("render base frame ok", ok, msg)
    if ok:
        binfo = audiogram.probe_image(os.path.join(TMP, "base.png"))
        check("base frame is 1080x1920", binfo["ok"]
              and binfo["width"] == 1080 and binfo["height"] == 1920,
              str(binfo))

    # --- filter graph (pure) ---------------------------------------------
    filt = audiogram.build_filter(
        "bars", "9:16", audiogram.find_font(False), 6.0)
    check("filter has showwaves bars",
          "showwaves" in filt and "mode=line" in filt)
    check("filter has draw=full (white bars, not dim grey)",
          "draw=full" in filt)
    check("filter has scale=sqrt (quiet audio still shows)",
          "scale=sqrt" in filt)
    check("filter has progress bar", "drawbox" in filt)
    check("filter progress uses enable steps (not w=t)",
          "between(t," in filt)
    check("filter has running time", "pts" in filt)
    filt2 = audiogram.build_filter(
        "wave", "1:1", audiogram.find_font(False), 3.0)
    check("filter wave mode p2p", "mode=p2p" in filt2)
    check("filter 1:1 size", "s=980x180" in filt2)
    try:
        audiogram.build_filter("circle", "9:16",
                               audiogram.find_font(False), 3.0)
        check("filter bad style rejected", False)
    except audiogram.AudiogramError:
        check("filter bad style rejected", True)
    try:
        audiogram.build_filter("bars", "4:3",
                               audiogram.find_font(False), 3.0)
        check("filter bad aspect rejected", False)
    except audiogram.AudiogramError:
        check("filter bad aspect rejected", True)

    # --- REAL renders -----------------------------------------------------
    ok, msg, out = audiogram.render_one(
        ep1, cover_path=cover, title="Ep 12 \u2014 The Last Train",
        subtitle="Midnight Case Files", style="bars", aspect="9:16",
        outdir=TMP)
    check("render mp3+cover 9:16 bars", ok, msg)
    if out:
        probe = audiogram.probe_output(out)
        check("rendered 1080x1920", probe["width"] == 1080
              and probe["height"] == 1920, str(probe))
        check("rendered h264", probe["video_codec"] == "h264",
              probe["video_codec"])
        check("rendered has audio", probe["has_audio"])
        check("rendered audio copied (mp3)",
              probe["audio_codec"] == "mp3", probe["audio_codec"])
        check("rendered duration 6.0s +-0.2",
              abs(probe["duration"] - 6.0) < 0.2,
              str(probe["duration"]))
        check("rendered file non-trivial",
              os.path.getsize(out) > 20000, str(os.path.getsize(out)))
        # Regression: the waveform must actually be VISIBLE in the
        # rendered video (08/12: default draw=scale made it dim /
        # invisible). Wave region 9:16: x=50, y=1200, 980x380.
        frac = wave_bright_frac(out, 50, 1200, 980, 380, 3.0)
        check("waveform visible in render (bars bright >2%)",
              frac > 0.02, f"bright_frac={frac:.4f}")
        # Regression: the progress bar must GROW with time (08/12:
        # drawbox w='980*t/D' stayed full width from t=0).
        # Bar band 9:16: y=1660. At 1.5s of 6s expect ~25%
        # (edge ~295); at 4.5s expect ~75% (edge ~785).
        edge_early = bar_right_edge(out, 1660, 1.5)
        edge_late = bar_right_edge(out, 1660, 4.5)
        check("progress bar grows with time",
              150 < edge_early < 450 < edge_late < 950,
              f"edge@1.5s={edge_early} edge@4.5s={edge_late}")

    ok, msg, out = audiogram.render_one(
        ep2, cover_path=None,
        title="Short test with a very long title that should wrap "
              "onto two lines and then get cut off",
        style="wave", aspect="1:1", outdir=TMP)
    check("render wav no-cover 1:1 wave", ok, msg)
    if out:
        probe = audiogram.probe_output(out)
        check("rendered 1080x1080", probe["width"] == 1080
              and probe["height"] == 1080, str(probe))
        check("rendered wav audio is aac",
              probe["audio_codec"] == "aac", probe["audio_codec"])
        check("rendered wav duration 3.0s +-0.2",
              abs(probe["duration"] - 3.0) < 0.2,
              str(probe["duration"]))
        # Wave style is a thin line — lower bar than bars.
        frac = wave_bright_frac(out, 50, 750, 980, 180, 1.5)
        check("waveform visible in render (wave bright >0.5%)",
              frac > 0.005, f"bright_frac={frac:.4f}")

    ok, msg, out = audiogram.render_one(
        ep1, cover_path=cover,
        title="Colon: test 100% & 'quotes' \\ backslash",
        style="center", aspect="9:16", outdir=TMP)
    check("render tricky title center style", ok, msg)
    if out:
        probe = audiogram.probe_output(out)
        check("tricky title output valid",
              probe["ok"] and probe["width"] == 1080
              and probe["height"] == 1920, str(probe))

    ok, msg, out = audiogram.render_one(bad, outdir=TMP)
    check("render txt rejected", not ok and out is None, msg)
    ok, msg, out = audiogram.render_one(
        os.path.join(SAMPLES, "nope.mp3"), outdir=TMP)
    check("render missing file rejected", not ok, msg)

    # --- render_one with explicit output path -----------------------------
    explicit = os.path.join(TMP, "custom_name.mp4")
    ok, msg, out = audiogram.render_one(
        ep2, cover_path=cover, title="Custom", style="bars",
        aspect="9:16", output_path=explicit)
    check("render explicit output path", ok and out == explicit, msg)

    print(f"\n{PASSED} passed, {FAILED} failed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
