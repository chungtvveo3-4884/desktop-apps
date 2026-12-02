#!/usr/bin/env python3
"""Test suite for Podcast Loudness Fixer (v1.0) — run from 12_LoudnessFixer/:
    python3 test_desktop.py
Exit 0 = all pass. No network, no GUI. Regenerates samples first.
Every loudness assertion runs REAL ffmpeg (loudnorm dual-pass) on
generated tones; nothing is mocked. Tolerance is +-0.5 LUFS, the
same tolerance the app promises in its report.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import loudness  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(ROOT, "samples")
TMP = tempfile.mkdtemp(prefix="loudness_test_")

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


def tone(path, freq=440, duration=3.0, channels=2, level_db=-6.0,
         codec="pcm_s16le", extra=None):
    cmd = ["ffmpeg", "-y", "-f", "lavfi",
           "-i", f"sine=frequency={freq}:duration={duration}",
           "-af", f"volume={level_db}dB",
           "-ac", str(channels), "-c:a", codec]
    if extra:
        cmd += extra
    cmd.append(path)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr[-500:]
    return path


def tagged_mp3(path, artist="Test Artist", title="Test Title"):
    cmd = ["ffmpeg", "-y", "-f", "lavfi",
           "-i", "sine=frequency=440:duration=2",
           "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k",
           "-metadata", f"artist={artist}",
           "-metadata", f"title={title}", path]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr[-500:]
    return path


def main():
    subprocess.run([sys.executable, "tests/make_samples.py"],
                   cwd=ROOT, check=True)

    print("== ffmpeg present ==")
    ffmpeg = loudness.find_ffmpeg()
    check("ffmpeg found", ffmpeg is not None, str(ffmpeg))
    proc = subprocess.run([ffmpeg, "-version"], capture_output=True,
                          text=True)
    check("ffmpeg version 8.x",
          proc.stdout.splitlines()[0].startswith("ffmpeg version 8."),
          proc.stdout.splitlines()[0][:40])
    check("ffprobe found", loudness.find_ffprobe() is not None)

    # Regression (packaging bug found 02/12): the bundled ffmpeg.exe lives
    # next to the installed exe, i.e. dirname(sys.executable) under
    # PyInstaller onefile — _bundled must search that directory.
    fake_dir = tempfile.mkdtemp(prefix="exe-dir-")
    fake_ff = os.path.join(fake_dir, "ffmpeg")
    with open(fake_ff, "w") as fh:
        fh.write("#!/bin/sh\nexit 0\n")
    os.chmod(fake_ff, 0o755)
    old_exe = sys.executable
    old_ff = os.environ.pop("LOUDNESS_FIXER_FFMPEG", None)
    old_fp = os.environ.pop("LOUDNESS_FIXER_FFPROBE", None)
    old_cwd = os.getcwd()
    empty_cwd = tempfile.mkdtemp(prefix="empty-cwd-")
    try:
        sys.executable = os.path.join(fake_dir, "LoudnessFixer.exe")
        os.chdir(empty_cwd)
        check("find_ffmpeg finds ffmpeg next to sys.executable",
              loudness.find_ffmpeg() == fake_ff,
              str(loudness.find_ffmpeg()))
    finally:
        sys.executable = old_exe
        if old_ff is not None:
            os.environ["LOUDNESS_FIXER_FFMPEG"] = old_ff
        if old_fp is not None:
            os.environ["LOUDNESS_FIXER_FFPROBE"] = old_fp
        os.chdir(old_cwd)

    print("== probe ==")
    good = os.path.join(SAMPLES, "sample_good.wav")
    info = loudness.probe_audio(good)
    check("good: stereo (2 ch)", info["channels"] == 2,
          str(info["channels"]))
    check("good: duration ~3.0s", abs(info["duration"] - 3.0) < 0.2,
          str(info["duration"]))
    check("good: codec pcm_s16le", info["codec"] == "pcm_s16le",
          info["codec"])
    mono = os.path.join(SAMPLES, "sample_mono.wav")
    info_m = loudness.probe_audio(mono)
    check("mono sample: 1 channel", info_m["channels"] == 1)
    check("mono sample: duration ~2.0s",
          abs(info_m["duration"] - 2.0) < 0.2, str(info_m["duration"]))
    bad_mp3 = os.path.join(SAMPLES, "sample_bad_loud.mp3")
    check("bad mp3: codec mp3",
          loudness.probe_audio(bad_mp3)["codec"] == "mp3")

    print("== measure ==")
    m_good = loudness.measure_loudness(good)
    check("good measures -16.0 +- 0.5 LUFS",
          abs(m_good["integrated"] + 16.0) <= 0.5,
          str(m_good["integrated"]))
    check("good true peak under -1 dBTP",
          m_good["true_peak"] <= -1.0, str(m_good["true_peak"]))
    check("good LRA is a number >= 0",
          isinstance(m_good["lra"], float) and m_good["lra"] >= 0,
          str(m_good["lra"]))
    m_loud = loudness.measure_loudness(bad_mp3)
    check("bad loud measures about -9 LUFS",
          abs(m_loud["integrated"] + 9.0) <= 1.0,
          str(m_loud["integrated"]))
    m_quiet = loudness.measure_loudness(
        os.path.join(SAMPLES, "sample_bad_quiet.wav"))
    check("bad quiet measures about -30 LUFS",
          abs(m_quiet["integrated"] + 30.0) <= 1.0,
          str(m_quiet["integrated"]))
    m_mono = loudness.measure_loudness(mono)
    check("mono measures about -12 LUFS",
          abs(m_mono["integrated"] + 12.0) <= 1.0,
          str(m_mono["integrated"]))

    print("== assess / targets ==")
    check("good at -16: IN SPEC",
          loudness.assess_loudness(m_good, -16.0)[0] == "IN SPEC")
    check("bad loud at -16: TOO LOUD",
          loudness.assess_loudness(m_loud, -16.0)[0] == "TOO LOUD")
    check("bad quiet at -16: TOO QUIET",
          loudness.assess_loudness(m_quiet, -16.0)[0] == "TOO QUIET")
    check("mono -12 at mono target -19: TOO LOUD",
          loudness.assess_loudness(m_mono, -19.0)[0] == "TOO LOUD")
    check("mono -12 at -12: IN SPEC",
          loudness.assess_loudness(m_mono, -12.0)[0] == "IN SPEC")
    check("default target mono is -19",
          loudness.default_target(1) == -19.0)
    check("default target stereo is -16",
          loudness.default_target(2) == -16.0)
    check("peak over -1 dBTP: PEAK TOO HIGH",
          loudness.assess_loudness(
              {"integrated": -16.0, "true_peak": -0.2, "lra": 5.0},
              -16.0)[0] == "PEAK TOO HIGH")

    print("== normalize stereo MP3 (loud -> -16) ==")
    src_size = os.path.getsize(bad_mp3)
    out_mp3 = os.path.join(TMP, "loud_fixed.mp3")
    res = loudness.normalize_file(bad_mp3, out_mp3, target_lufs=-16.0)
    check("mp3 output exists", os.path.isfile(out_mp3))
    check("mp3 after is -16.0 +- 0.5 LUFS",
          abs(res["after"]["integrated"] + 16.0) <= 0.5,
          str(res["after"]["integrated"]))
    check("mp3 after true peak <= -0.9 dBTP",
          res["after"]["true_peak"] <= -0.9,
          str(res["after"]["true_peak"]))
    check("mp3 duration preserved",
          abs(res["duration"] - 3.0) < 0.2, str(res["duration"]))
    check("mp3 source file untouched",
          os.path.getsize(bad_mp3) == src_size)
    check("mp3 output is a real mp3",
          loudness.probe_audio(out_mp3)["codec"] == "mp3")

    print("== normalize quiet WAV -> -16 ==")
    quiet = os.path.join(SAMPLES, "sample_bad_quiet.wav")
    out_wav = os.path.join(TMP, "quiet_fixed.wav")
    res = loudness.normalize_file(quiet, out_wav, target_lufs=-16.0)
    check("wav after is -16.0 +- 0.5 LUFS",
          abs(res["after"]["integrated"] + 16.0) <= 0.5,
          str(res["after"]["integrated"]))
    check("wav after true peak <= -0.9 dBTP",
          res["after"]["true_peak"] <= -0.9,
          str(res["after"]["true_peak"]))

    print("== normalize mono with default target (-19) ==")
    out_mono = os.path.join(TMP, "mono_fixed.wav")
    res = loudness.normalize_file(mono, out_mono)
    check("mono target auto-picked -19",
          res["target"] == -19.0, str(res["target"]))
    check("mono after is -19.0 +- 0.5 LUFS",
          abs(res["after"]["integrated"] + 19.0) <= 0.5,
          str(res["after"]["integrated"]))

    print("== custom target -14 (Pro) ==")
    res = loudness.normalize_file(
        quiet, os.path.join(TMP, "quiet_14.wav"), target_lufs=-14.0)
    check("custom -14: after is -14.0 +- 0.5 LUFS",
          abs(res["after"]["integrated"] + 14.0) <= 0.5,
          str(res["after"]["integrated"]))

    print("== already-correct file stays in spec ==")
    res = loudness.normalize_file(
        good, os.path.join(TMP, "good_again.wav"), target_lufs=-16.0)
    check("re-normalized good file is -16.0 +- 0.5 LUFS",
          abs(res["after"]["integrated"] + 16.0) <= 0.5,
          str(res["after"]["integrated"]))

    print("== M4A round-trip ==")
    m4a_src = tone(os.path.join(TMP, "test.m4a"), codec="aac",
                   extra=["-b:a", "192k"])
    check("m4a probe codec aac",
          loudness.probe_audio(m4a_src)["codec"] == "aac")
    res = loudness.normalize_file(
        m4a_src, os.path.join(TMP, "test_fixed.m4a"), target_lufs=-16.0)
    check("m4a after is -16.0 +- 0.5 LUFS",
          abs(res["after"]["integrated"] + 16.0) <= 0.5,
          str(res["after"]["integrated"]))
    check("m4a output codec aac",
          loudness.probe_audio(res["output"])["codec"] == "aac")

    print("== format conversion follows destination ext ==")
    res = loudness.normalize_file(
        quiet, os.path.join(TMP, "quiet_as.mp3"), target_lufs=-16.0)
    check("wav -> mp3 output is mp3",
          loudness.probe_audio(res["output"])["codec"] == "mp3")
    check("wav -> mp3 after is -16.0 +- 0.5 LUFS",
          abs(res["after"]["integrated"] + 16.0) <= 0.5,
          str(res["after"]["integrated"]))

    print("== metadata: Free drops, Pro keeps ==")
    tagged = tagged_mp3(os.path.join(TMP, "tagged.mp3"))
    check("source has artist tag",
          loudness.probe_audio(tagged)["tags"].get("artist")
          == "Test Artist")
    res = loudness.normalize_file(
        tagged, os.path.join(TMP, "tagged_free.mp3"),
        target_lufs=-16.0, keep_metadata=False)
    check("Free output drops artist tag",
          "artist" not in loudness.probe_audio(res["output"])["tags"])
    res = loudness.normalize_file(
        tagged, os.path.join(TMP, "tagged_pro.mp3"),
        target_lufs=-16.0, keep_metadata=True)
    check("Pro output keeps artist tag",
          loudness.probe_audio(res["output"])["tags"].get("artist")
          == "Test Artist",
          str(loudness.probe_audio(res["output"])["tags"]))

    print("== errors ==")
    bad_txt = os.path.join(TMP, "not_audio.txt")
    with open(bad_txt, "w", encoding="utf-8") as fh:
        fh.write("this is not audio\n")
    for fn, args in ((loudness.probe_audio, (bad_txt,)),
                     (loudness.measure_loudness, (bad_txt,)),
                     (loudness.normalize_file, (bad_txt,))):
        try:
            fn(*args)
            check(f"{fn.__name__} rejects a text file", False)
        except loudness.LoudnessError:
            check(f"{fn.__name__} rejects a text file", True)
    try:
        loudness.check_extension(os.path.join(TMP, "x.flac"))
        check("unsupported .flac rejected", False)
    except loudness.LoudnessError:
        check("unsupported .flac rejected", True)
    try:
        loudness.normalize_file(os.path.join(TMP, "missing.mp3"))
        check("missing file rejected", False)
    except loudness.LoudnessError:
        check("missing file rejected", True)
    try:
        loudness.normalize_file(good, good)
        check("output == input rejected", False)
    except loudness.LoudnessError:
        check("output == input rejected", True)

    print("== helpers ==")
    check("output_name adds _fixed",
          loudness.output_name("/a/b/song.mp3") == "/a/b/song_fixed.mp3")
    check("free limit is 3 files", loudness.FREE_LIMIT == 3)
    check("test key is valid",
          loudness.validate_key("LOUDNESS-00000000"))
    check("key LOUDNESS-1000000F is valid (digit sum 16)",
          loudness.validate_key("LOUDNESS-1000000F"))
    check("key LOUDNESS-00000001 is invalid (digit sum 1)",
          not loudness.validate_key("LOUDNESS-00000001"))
    check("lowercase key accepted",
          loudness.validate_key("loudness-00000000"))
    check("wrong prefix rejected",
          not loudness.validate_key("AMAZONQA-00000000"))
    check("short key rejected",
          not loudness.validate_key("LOUDNESS-0000000"))

    print("== GUI demo regression (Xvfb) ==")
    # Regression test for a real bug found by screenshot review:
    # after Normalize, the Before column showed the AFTER values
    # (normalize_all overwrote entry["measured"]). The demo "pro"
    # run must show Before = original (-9 / -30) and After = -16.
    xvfb_bin = shutil.which("Xvfb")
    if xvfb_bin is None:
        print("  SKIP Xvfb not installed on this machine")
    else:
        sock = "/tmp/.X11-unix/X95"
        own_xvfb = not os.path.exists(sock)
        xvfb = None
        if own_xvfb:
            xvfb = subprocess.Popen(
                [xvfb_bin, ":95", "-screen", "0", "1280x800x24"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for _ in range(50):
                if os.path.exists(sock):
                    break
                time.sleep(0.2)
        try:
            code = (
                "import os, sys; sys.path.insert(0, os.getcwd());"
                "import app;"
                "a = app.App(demo='pro'); a.update_idletasks();"
                "rows = [a.tree.item(i)['values'] for i in "
                "a.tree.get_children()];"
                "print('ROWS:' + repr(rows)); a.destroy()"
            )
            env = dict(os.environ, DISPLAY=":95")
            proc = subprocess.run(
                [sys.executable, "-c", code], cwd=ROOT, env=env,
                capture_output=True, text=True, timeout=180)
            rows = None
            for line in (proc.stdout or "").splitlines():
                if line.startswith("ROWS:"):
                    rows = eval(line[5:])  # noqa: S307 - test only
            check("pro demo shows 2 rows", isinstance(rows, list)
                  and len(rows) == 2, str(rows)[:200])
            if rows:
                before = [float(r[3]) for r in rows]
                after = [float(r[6]) for r in rows]
                check("Before column keeps original values (-9/-30)",
                      abs(before[0] + 9.0) <= 1.0
                      and abs(before[1] + 30.0) <= 1.0,
                      str(before))
                check("After column shows normalized -16",
                      all(abs(v + 16.0) <= 0.5 for v in after),
                      str(after))
                check("both rows IN SPEC after normalize",
                      all(r[7] == "IN SPEC" for r in rows),
                      str([r[7] for r in rows]))
        finally:
            if xvfb is not None:
                xvfb.terminate()
                try:
                    xvfb.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    xvfb.kill()

    print(f"\n{PASSED} passed, {FAILED} failed")
    return 0 if FAILED == 0 else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
