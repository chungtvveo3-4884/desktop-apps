#!/usr/bin/env python3
"""Test suite for SRT Subtitle Fixer (v1.0) — run from 07_SRTFixer/:
    python3 test_desktop.py
Exit 0 = all pass. No network, no GUI. Regenerates samples first.
"""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import srt_fixer  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(ROOT, "samples")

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


def read(name):
    with open(os.path.join(SAMPLES, name), encoding="utf-8") as fh:
        return fh.read()


def status(rows, code):
    for row in rows:
        if row["code"] == code:
            return row["status"]
    return None


def main():
    subprocess.run([sys.executable, "tests/make_samples.py"],
                   cwd=ROOT, check=True)
    print("== parse ==")
    cues, malformed = srt_fixer.parse_srt(read("sample_good.srt"))
    check("good file parses to 3 cues", len(cues) == 3, f"got {len(cues)}")
    check("good file has no malformed blocks", malformed == [])
    cues, malformed = srt_fixer.parse_srt(read("sample_malformed.srt"))
    check("malformed file keeps 2 valid cues", len(cues) == 2,
          f"got {len(cues)}")
    check("malformed file reports 1 bad block", len(malformed) == 1,
          f"got {len(malformed)}")
    cues, malformed = srt_fixer.parse_srt(read("sample_empty.srt"))
    check("empty file parses to 0 cues", cues == [])
    cues, malformed = srt_fixer.parse_srt(read("sample_good.vtt"))
    check("WebVTT file parses to 2 cues", len(cues) == 2,
          f"got {len(cues)}")
    check("VTT cue times are in ms", cues and cues[0]["start"] == 1000)
    check("timestamps round-trip",
          srt_fixer.ms_to_ts(3723004) == "01:02:03,004")
    check("timestamp parse accepts dot separator",
          srt_fixer.parse_ts("00:01:02.003") == 62003)
    check("timestamp parse accepts comma separator",
          srt_fixer.parse_ts("00:01:02,003") == 62003)
    check("timestamp parse rejects garbage",
          srt_fixer.parse_ts("not a time") is None)

    print("== checks on good file ==")
    rows = srt_fixer.check_srt(read("sample_good.srt"))
    check("good file: 12 rows", len(rows) == 12, f"got {len(rows)}")
    check("good file: all PASS",
          all(r["status"] == "PASS" for r in rows),
          str([(r["code"], r["status"]) for r in rows if r["status"] != "PASS"]))
    rows = srt_fixer.check_srt(read("sample_good.vtt"))
    check("good VTT: all PASS",
          all(r["status"] == "PASS" for r in rows))

    print("== checks on bad file ==")
    rows = srt_fixer.check_srt(read("sample_bad.srt"))
    check("S01 malformed: PASS on well-formed file",
          status(rows, "S01") == "PASS")
    check("S02 overlap: FAIL", status(rows, "S02") == "FAIL")
    check("S03 long line: WARN", status(rows, "S03") == "WARN")
    check("S04 too many lines: WARN", status(rows, "S04") == "WARN")
    check("S05 reading speed: WARN", status(rows, "S05") == "WARN")
    check("S06 too short: WARN", status(rows, "S06") == "WARN")
    check("S07 too long: WARN", status(rows, "S07") == "WARN")
    check("S08 small gap: WARN", status(rows, "S08") == "WARN")
    check("S09 empty cue: WARN", status(rows, "S09") == "WARN")
    check("S10 duplicate text: WARN", status(rows, "S10") == "WARN")
    check("S11 formatting tags: WARN", status(rows, "S11") == "WARN")
    check("S12 has cues: PASS", status(rows, "S12") == "PASS")
    rows = srt_fixer.check_srt(read("sample_malformed.srt"))
    check("malformed file: S01 FAIL", status(rows, "S01") == "FAIL")
    rows = srt_fixer.check_srt(read("sample_empty.srt"))
    check("empty file: S12 FAIL", status(rows, "S12") == "FAIL")

    print("== full auto-fix ==")
    fixed, applied = srt_fixer.fix_srt(read("sample_bad.srt"), full=True)
    rows = srt_fixer.check_srt(fixed)
    failing = [(r["code"], r["status"]) for r in rows
               if r["status"] in ("FAIL", "WARN")]
    check("fixed file: all checks PASS", failing == [], str(failing))
    fixed_cues, _ = srt_fixer.parse_srt(fixed)
    check("fixed file: cues renumbered 1..N",
          [c["num"] for c in fixed_cues] == list(range(1, len(fixed_cues) + 1)))
    check("fixed file: no empty cues",
          all(" ".join(c["lines"]).strip() for c in fixed_cues))
    check("fixed file: no overlaps",
          all(fixed_cues[i + 1]["start"] >= fixed_cues[i]["end"] + 80
              for i in range(len(fixed_cues) - 1)))
    check("fixed file: no line over 42 chars",
          all(len(ln) <= 42 for c in fixed_cues for ln in c["lines"]))
    check("fixed file: max 2 lines per cue",
          all(len(c["lines"]) <= 2 for c in fixed_cues))
    check("fixed file: no formatting tags left",
          not srt_fixer.TAG_RE.search(fixed))
    check("fix reports what it did", len(applied) >= 4, str(applied))
    check("fix is idempotent",
          srt_fixer.fix_srt(fixed, full=True)[0] == fixed)
    fixed2, _ = srt_fixer.fix_srt(read("sample_malformed.srt"), full=True)
    rows2 = srt_fixer.check_srt(fixed2)
    check("malformed file fixed cleanly",
          status(rows2, "S01") == "PASS" and status(rows2, "S12") == "PASS")
    fixed3, _ = srt_fixer.fix_srt(read("sample_empty.srt"), full=True)
    check("empty file fixes to empty", fixed3 == "")

    print("== basic fix (Free) ==")
    fixed_b, applied_b = srt_fixer.fix_srt(read("sample_bad.srt"), full=False)
    rows_b = srt_fixer.check_srt(fixed_b)
    check("basic fix: S02 overlap fixed",
          status(rows_b, "S02") == "PASS")
    check("basic fix: S09 empty cues fixed",
          status(rows_b, "S09") == "PASS")
    check("basic fix: S03 long lines NOT fixed (Pro only)",
          status(rows_b, "S03") == "WARN")
    check("basic fix: S05 reading speed NOT fixed (Pro only)",
          status(rows_b, "S05") == "WARN")

    print("== free/pro check sets ==")
    check("free set is 4 core checks",
          srt_fixer.FREE_CHECKS == ["S01", "S02", "S09", "S12"])
    check("12 checks defined", len(srt_fixer.ALL_CHECKS) == 12)

    print("== licence key format ==")
    import re
    key = "SRTFIXER-00000000"
    digits = [int(ch, 16) for ch in key.split("-")[1]]
    check("test key passes digit-sum check",
          sum(digits) % 16 == 0 and re.fullmatch(r"SRTFIXER-[0-9A-F]{8}",
                                                 key) is not None)

    print(f"\n{PASSED} passed, {FAILED} failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
