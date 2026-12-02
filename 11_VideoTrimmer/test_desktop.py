#!/usr/bin/env python3
"""Test suite for Simple Lossless Video Trimmer (v1.0) — run from
11_VideoTrimmer/:
    python3 test_desktop.py
Exit 0 = all pass. No network, no GUI. Regenerates samples first.
Real ffmpeg tests run when ffmpeg is on PATH (it is on this VM,
8.1.2); if ffmpeg is missing, the real-run section is skipped and
counted, never faked.
"""

import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import video_trim  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(ROOT, "samples")

PASSED = 0
FAILED = 0
SKIPPED = 0


def check(name, condition, detail=""):
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  PASS {name}")
    else:
        FAILED += 1
        print(f"  FAIL {name} {detail}")


def skip(name):
    global SKIPPED
    SKIPPED += 1
    print(f"  SKIP {name} (ffmpeg not available)")


def expect_error(name, fn, *args):
    try:
        fn(*args)
    except ValueError:
        check(name, True)
        return
    check(name, False, "no ValueError raised")


def probe_duration(path):
    """Duration via ffprobe (independent of video_trim.probe_video)."""
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", path],
        capture_output=True, text=True)
    return float(proc.stdout.strip())


def has_stream(path, kind):
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", kind,
         "-show_entries", "stream=codec_type",
         "-of", "csv=p=0", path],
        capture_output=True, text=True)
    return kind in proc.stdout


def main():
    subprocess.run([sys.executable, "tests/make_samples.py"],
                   cwd=ROOT, check=True)

    print("== parse_time / format_time ==")
    check("parse '90' == 90", video_trim.parse_time("90") == 90.0)
    check("parse '90.5' == 90.5", video_trim.parse_time("90.5") == 90.5)
    check("parse '1:30' == 90", video_trim.parse_time("1:30") == 90.0)
    check("parse '0:05.25' == 5.25",
          video_trim.parse_time("0:05.25") == 5.25)
    check("parse '1:02:03.5' == 3723.5",
          video_trim.parse_time("1:02:03.5") == 3723.5)
    check("parse '0:00' == 0", video_trim.parse_time("0:00") == 0.0)
    check("parse '90:00' == 5400 (long minutes allowed)",
          video_trim.parse_time("90:00") == 5400.0)
    expect_error("parse 'abc' raises", video_trim.parse_time, "abc")
    expect_error("parse '' raises", video_trim.parse_time, "")
    expect_error("parse '-5' raises", video_trim.parse_time, "-5")
    expect_error("parse '1:60' raises", video_trim.parse_time, "1:60")
    expect_error("parse '1:02:60' raises",
                 video_trim.parse_time, "1:02:60")
    expect_error("parse '1:2:3:4' raises",
                 video_trim.parse_time, "1:2:3:4")
    expect_error("parse '1.5:30' raises",
                 video_trim.parse_time, "1.5:30")
    check("format 90 -> '1:30.0'",
          video_trim.format_time(90) == "1:30.0")
    check("format 3723.5 -> '1:02:03.5'",
          video_trim.format_time(3723.5) == "1:02:03.5")
    check("format 5.25 -> '0:05.2'",
          video_trim.format_time(5.25) == "0:05.2")
    check("format/parse round-trip",
          abs(video_trim.parse_time(
              video_trim.format_time(3723.5)) - 3723.5) < 0.05)
    check("format_clock 90.5 -> '00:01:30.500'",
          video_trim.format_clock(90.5) == "00:01:30.500")

    print("== validate_range ==")
    check("range 2-8 of 10s ok",
          video_trim.validate_range(2.0, 8.0, 10.0) == "")
    check("range without duration ok",
          video_trim.validate_range(2.0, 8.0) == "")
    check("end <= start rejected",
          "after" in video_trim.validate_range(8.0, 2.0, 10.0))
    check("end == start rejected",
          video_trim.validate_range(5.0, 5.0, 10.0) != "")
    check("negative start rejected",
          video_trim.validate_range(-1.0, 5.0, 10.0) != "")
    check("start past end of video rejected",
          video_trim.validate_range(10.0, 12.0, 10.0) != "")
    check("end past duration rejected",
          video_trim.validate_range(2.0, 12.0, 10.0) != "")
    check("end == duration ok",
          video_trim.validate_range(2.0, 10.0, 10.0) == "")

    print("== command builders ==")
    cmd = video_trim.build_trim_cmd("in.mp4", 2.0, 8.0, "out.mp4")
    check("trim cmd exact",
          cmd == ["ffmpeg", "-y", "-hide_banner",
                  "-ss", "00:00:02.000", "-to", "00:00:08.000",
                  "-i", "in.mp4", "-c", "copy", "out.mp4"],
          f"got {cmd}")
    check("trim cmd has -c copy (no re-encode)",
          "-c" in cmd and "copy" in cmd)
    check("trim cmd -ss before -i (keyframe seek)",
          cmd.index("-ss") < cmd.index("-i"))
    mcmd = video_trim.build_merge_cmd("list.txt", "merged.mp4")
    check("merge cmd uses concat demuxer",
          mcmd == ["ffmpeg", "-y", "-hide_banner",
                   "-f", "concat", "-safe", "0", "-i", "list.txt",
                   "-c", "copy", "merged.mp4"], f"got {mcmd}")
    check("concat list format",
          video_trim.concat_list_text(["a.mp4", "b.mp4"])
          == "file 'a.mp4'\nfile 'b.mp4'\n")
    check("concat list escapes single quote",
          "file 'it'\\''s.mp4'" in
          video_trim.concat_list_text(["it's.mp4"]))
    check("concat list handles spaces",
          video_trim.concat_list_text(["my clip.mp4"])
          == "file 'my clip.mp4'\n")
    acmd = video_trim.build_extract_audio_cmd("in.mp4", "out.m4a")
    check("extract audio cmd",
          acmd == ["ffmpeg", "-y", "-hide_banner",
                   "-i", "in.mp4", "-vn", "-c:a", "copy", "out.m4a"],
          f"got {acmd}")
    check("audio ext aac -> .m4a",
          video_trim.audio_output_ext("aac") == ".m4a")
    check("audio ext mp3 -> .mp3",
          video_trim.audio_output_ext("mp3") == ".mp3")
    check("audio ext opus -> .mka (any codec, no re-encode)",
          video_trim.audio_output_ext("opus") == ".mka")

    print("== output naming ==")
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "clip.mp4")
        open(src, "w").close()
        check("suggest inserts _trim",
              video_trim.suggest_output(src, "trim")
              == os.path.join(tmp, "clip_trim.mp4"))
        open(os.path.join(tmp, "clip_trim.mp4"), "w").close()
        check("suggest avoids collision with _1",
              video_trim.suggest_output(src, "trim")
              == os.path.join(tmp, "clip_trim_1.mp4"))
        check("suggest honours ext override",
              video_trim.suggest_output(src, "audio", ext=".m4a")
              == os.path.join(tmp, "clip_audio.m4a"))

    print("== licence key ==")
    check("test key VIDTRIM-00000000 valid",
          video_trim.validate_key("VIDTRIM-00000000"))
    check("key lowercase accepted",
          video_trim.validate_key("vidtrim-00000000"))
    check("key bad checksum rejected",
          not video_trim.validate_key("VIDTRIM-00000001"))
    check("key bad prefix rejected",
          not video_trim.validate_key("AMAZONQA-00000000"))
    check("key short rejected",
          not video_trim.validate_key("VIDTRIM-0000000"))
    check("key empty rejected", not video_trim.validate_key(""))
    check("key with spaces trimmed+valid",
          video_trim.validate_key("  VIDTRIM-00000000  "))

    print("== free daily limit ==")
    with tempfile.TemporaryDirectory() as tmp:
        usage = os.path.join(tmp, "usage.json")
        check("fresh day: 3 left",
              video_trim.free_trims_left(usage, "2026-12-02") == 3)
        check("record 1st trim",
              video_trim.record_free_trim(usage, "2026-12-02"))
        check("record 2nd trim",
              video_trim.record_free_trim(usage, "2026-12-02"))
        check("1 left after 2 trims",
              video_trim.free_trims_left(usage, "2026-12-02") == 1)
        check("record 3rd trim",
              video_trim.record_free_trim(usage, "2026-12-02"))
        check("0 left after 3 trims",
              video_trim.free_trims_left(usage, "2026-12-02") == 0)
        check("4th trim refused",
              not video_trim.record_free_trim(usage, "2026-12-02"))
        check("next day resets to 3",
              video_trim.free_trims_left(usage, "2026-12-03") == 3)
        with open(usage, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        check("corrupt usage file treated as fresh",
              video_trim.free_trims_left(usage, "2026-12-02") == 3)

    print("== find_ffmpeg ==")
    ffmpeg = video_trim.find_ffmpeg()
    if ffmpeg:
        check("find_ffmpeg returns existing binary",
              os.path.isfile(ffmpeg), f"got {ffmpeg!r}")
    else:
        skip("find_ffmpeg returns existing binary")

    # Regression (packaging bug found 02/12): the bundled ffmpeg.exe lives
    # next to the installed exe, i.e. dirname(sys.executable) under
    # PyInstaller onefile — find_ffmpeg must search that directory.
    fake_dir = tempfile.mkdtemp(prefix="exe-dir-")
    fake_ff = os.path.join(fake_dir, "ffmpeg")
    with open(fake_ff, "w") as fh:
        fh.write("#!/bin/sh\nexit 0\n")
    os.chmod(fake_ff, 0o755)
    old_exe, old_path, old_cwd = (sys.executable,
                                  os.environ.get("PATH", ""), os.getcwd())
    empty_cwd = tempfile.mkdtemp(prefix="empty-cwd-")
    try:
        sys.executable = os.path.join(fake_dir, "VideoTrimmer.exe")
        os.environ["PATH"] = ""
        os.chdir(empty_cwd)
        check("find_ffmpeg finds ffmpeg next to sys.executable",
              video_trim.find_ffmpeg() == fake_ff,
              video_trim.find_ffmpeg())
    finally:
        sys.executable = old_exe
        os.environ["PATH"] = old_path
        os.chdir(old_cwd)

    print("== real ffmpeg runs ==")
    sample = os.path.join(SAMPLES, "sample.mp4")
    corrupt = os.path.join(SAMPLES, "corrupt.mp4")
    if not ffmpeg:
        skip("probe sample duration ~10s")
        skip("probe sample resolution 640x360")
        skip("probe sample has audio")
        skip("probe corrupt file fails")
        skip("real trim 2-8s produces ~6s clip")
        skip("real trim keeps video+audio streams")
        skip("real extract audio has audio only")
        skip("real merge of two trims ~8s")
        skip("run_trim rejects bad range without running ffmpeg")
    else:
        info = video_trim.probe_video(sample, ffmpeg)
        check("probe sample ok", info["ok"], info.get("error", ""))
        check("probe sample duration ~10s",
              abs(info["duration"] - 10.0) < 0.3,
              f"got {info['duration']}")
        check("probe sample resolution 640x360",
              info["width"] == 640 and info["height"] == 360,
              f"got {info['width']}x{info['height']}")
        check("probe sample video codec h264",
              info["video_codec"] == "h264", info["video_codec"])
        check("probe sample has audio",
              info["has_audio"] and info["audio_codec"] == "aac",
              info["audio_codec"])
        bad = video_trim.probe_video(corrupt, ffmpeg)
        check("probe corrupt file fails (ok=False)",
              not bad["ok"])
        check("probe missing file fails",
              not video_trim.probe_video(
                  os.path.join(SAMPLES, "nope.mp4"), ffmpeg)["ok"])
        with tempfile.TemporaryDirectory() as tmp:
            out1 = os.path.join(tmp, "trim1.mp4")
            ok, msg = video_trim.run_trim(sample, 2.0, 8.0, out1, ffmpeg)
            check("real trim 2-8s succeeds", ok, msg)
            dur = probe_duration(out1)
            check("real trim output ~6s (keyframe snap tolerance 1s)",
                  abs(dur - 6.0) < 1.0, f"got {dur:.2f}s")
            check("real trim keeps video stream", has_stream(out1, "v"))
            check("real trim keeps audio stream", has_stream(out1, "a"))
            out2 = os.path.join(tmp, "trim2.mp4")
            ok, msg = video_trim.run_trim(sample, 0.0, 2.0, out2, ffmpeg)
            check("real trim 0-2s succeeds", ok, msg)
            aud = os.path.join(tmp, "audio.m4a")
            ok, msg = video_trim.run_extract_audio(sample, aud, ffmpeg)
            check("real extract audio succeeds", ok, msg)
            check("extracted audio has audio stream",
                  has_stream(aud, "a"))
            check("extracted audio has NO video stream",
                  not has_stream(aud, "v"))
            merged = os.path.join(tmp, "merged.mp4")
            ok, msg = video_trim.run_merge([out1, out2], merged, ffmpeg)
            check("real merge of two trims succeeds", ok, msg)
            mdur = probe_duration(merged)
            check("real merge duration ~8s (6+2, tolerance 1s)",
                  abs(mdur - 8.0) < 1.0, f"got {mdur:.2f}s")
            ok, msg = video_trim.run_trim(sample, 8.0, 2.0,
                                          os.path.join(tmp, "x.mp4"),
                                          ffmpeg)
            check("run_trim rejects bad range without running ffmpeg",
                  not ok and "after" in msg, msg)
            ok, msg = video_trim.run_merge([out1],
                                           os.path.join(tmp, "y.mp4"),
                                           ffmpeg)
            check("run_merge refuses <2 segments",
                  not ok and "at least 2" in msg, msg)

    print(f"\n{PASSED} passed, {FAILED} failed, {SKIPPED} skipped")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
