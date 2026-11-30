#!/usr/bin/env python3
"""Headless build tests for the Show Notes QA Checker Desktop Edition.

Run:  python3 test_build.py
All tests run without a display (no Tk window is created).
Exit 0 = all passed.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

failures = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not cond:
        failures.append(name)


def run_engine(args):
    return subprocess.run([sys.executable, os.path.join(HERE, "show_notes_qa.py")] + args,
                          capture_output=True, text=True)


# --- 1. Engine on the bundled samples (must match v1.0 numbers) ---
good = run_engine(["sample_good.txt"])
check("engine good sample: exit 0", good.returncode == 0, f"exit {good.returncode}")
check("engine good sample: CLEAN", "CLEAN" in good.stdout)

bad = run_engine(["sample_bad.txt"])
check("engine bad sample: exit 1", bad.returncode == 1, f"exit {bad.returncode}")
check("engine bad sample: 5 errors", "5 error(s)" in bad.stdout, bad.stdout.splitlines()[1] if bad.stdout else "")
check("engine bad sample: 6 warnings", "6 warning(s)" in bad.stdout)

empty_path = os.path.join(HERE, "_empty_test.txt")
with open(empty_path, "w", encoding="utf-8") as f:
    f.write("")
empty = run_engine(["_empty_test.txt"])
os.unlink(empty_path)
check("engine empty file: exit 1", empty.returncode == 1, f"exit {empty.returncode}")
check("engine empty file: T01 error", "T01" in empty.stdout)

# --- 2. app.py imports without a display ---
try:
    import app  # noqa: F401
    check("app.py imports headless", True)
except Exception as e:
    check("app.py imports headless", False, repr(e))

# --- 3. Free/Pro gate ---
check("free edition = 8 checks", len(app.active_checks(False)) == 8,
      str(app.active_checks(False)))
check("pro edition = 16 checks", len(app.active_checks(True)) == 16)
check("free checks are the core 8",
      app.active_checks(False) == ["T01", "T02", "T03", "T04", "T07", "L01", "S01", "S02"])
check("valid test key SHOWNOTES-00000000",
      app.validate_key("SHOWNOTES-00000000"))
check("valid key is case-insensitive",
      app.validate_key("shownotes-00000000"))
check("invalid key rejected (bad checksum)",
      not app.validate_key("SHOWNOTES-00000001"))
check("invalid key rejected (bad format)",
      not app.validate_key("SHOWNOTES-XYZ") and not app.validate_key("PRO-00000000")
      and not app.validate_key(""))

# --- 4. run_checks() on the samples, both editions ---
with open(os.path.join(HERE, "sample_good.txt"), encoding="utf-8") as f:
    good_text = f.read()
with open(os.path.join(HERE, "sample_bad.txt"), encoding="utf-8") as f:
    bad_text = f.read()

rows, passed, total = app.run_checks(good_text, pro=True)
check("pro good sample: 16/16", (passed, total) == (16, 16), f"{passed}/{total}")
rows, passed, total = app.run_checks(good_text, pro=False)
check("free good sample: 8/8", (passed, total) == (8, 8), f"{passed}/{total}")

rows, passed, total = app.run_checks(bad_text, pro=True)
fails = [r for r in rows if r["status"] == "FAIL"]
warns = [r for r in rows if r["status"] == "WARN"]
check("pro bad sample: 7/16 passed", (passed, total) == (7, 16), f"{passed}/{total}")
check("pro bad sample: 4 FAIL rows (T02,T03,T04,L01)",
      len(fails) == 4, str([r["code"] for r in fails]))
check("pro bad sample: 5 WARN rows (T08,L02,L03,S01,S02)",
      len(warns) == 5, str([r["code"] for r in warns]))
check("pro bad sample: no rows for codes with no findings beyond registry",
      len(rows) == 16)

rows, passed, total = app.run_checks(bad_text, pro=False)
check("free bad sample: 2/8 passed", (passed, total) == (2, 8), f"{passed}/{total}")
check("free bad sample: only 8 rows", len(rows) == 8)

# --- 5. Reports render ---
rows, passed, total = app.run_checks(bad_text, pro=True)
txt = app.report_text(bad_text, rows, passed, total, True)
html = app.report_html(bad_text, rows, passed, total, True)
check("TXT report contains score + FAIL", "7/16" in txt and "FAIL" in txt)
check("HTML report is standalone", html.startswith("<!DOCTYPE html>") and "7/16" in html)

print()
if failures:
    print(f"{len(failures)} TEST(S) FAILED: {failures}")
    sys.exit(1)
print("ALL TESTS PASSED")
