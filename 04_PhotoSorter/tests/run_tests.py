"""Test suite for Photo Sorter + Duplicate Cleaner core engine.

Prints PASS/FAIL per case and exits 0 only if all pass.
Run from the work dir:  python3 tests/run_tests.py
Regenerates the test photo set first (needs Pillow).
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(HERE)
PHOTOS = os.path.join(HERE, "photos")
sys.path.insert(0, WORK)

import core  # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append(ok)
    print("%s %s%s" % ("PASS" if ok else "FAIL", name,
                       (" — " + detail) if detail else ""))


def main():
    subprocess.run([sys.executable, os.path.join(HERE, "gen_images.py")],
                   check=True, capture_output=True)

    # --- scan -----------------------------------------------------------
    result = core.scan([PHOTOS])
    exact = result["exact"]
    similar = result["similar"]
    files = result["files"]
    check("scan finds 8 files", len(files) == 8, "found %d" % len(files))

    # exact group of 2: base.jpg + base_copy.jpg
    exact_sets = [set(os.path.basename(i["path"]) for i in g) for g in exact]
    check("exactly 1 exact group", len(exact) == 1,
          "groups=%d" % len(exact))
    check("exact group is base + base_copy",
          {"base.jpg", "base_copy.jpg"} in exact_sets,
          str(exact_sets))

    # similar group: resized + recompressed copies (original is in exact group)
    sim_sets = [set(os.path.basename(i["path"]) for i in g) for g in similar]
    check("exactly 1 similar group", len(similar) == 1,
          "groups=%d %s" % (len(similar), sim_sets))
    check("similar group has resized + recompressed",
          {"base_small.jpg", "base_lowq.jpg"} in sim_sets,
          str(sim_sets))

    # uniques must not appear in any group
    grouped = set().union(*exact_sets, *sim_sets) if exact_sets or sim_sets else set()
    check("uniques not grouped",
          not ({"unique1.jpg", "unique2.jpg", "unique3.png"} & grouped),
          "grouped=%s" % sorted(grouped))
    check("EXIF photo not grouped",
          "exif_dated.jpg" not in grouped)

    # --- auto-select ----------------------------------------------------
    keeper, dups = core.auto_select(exact[0])
    check("auto-select keeps one, marks other as duplicate",
          keeper is not None and len(dups) == 1)

    # --- EXIF sort preview ----------------------------------------------
    exif_info = [i for i in files
                 if os.path.basename(i["path"]) == "exif_dated.jpg"][0]
    check("EXIF date read as 2021-05-17",
          exif_info["date"].year == 2021 and exif_info["date"].month == 5
          and exif_info["date"].day == 17,
          str(exif_info["date"]))
    with tempfile.TemporaryDirectory() as tmp:
        dest = os.path.join(tmp, "sorted")
        plan = core.sort_plan([exif_info], dest)
        expected = os.path.join(dest, "2021", "05", "exif_dated.jpg")
        check("sort preview targets YYYY/MM folder",
              len(plan) == 1 and plan[0][1] == expected,
              str(plan))

    # --- safe delete + undo ---------------------------------------------
    with tempfile.TemporaryDirectory() as tmp:
        app_dir = os.path.join(tmp, "app")
        os.makedirs(app_dir)
        victim = os.path.join(tmp, "victim.jpg")
        shutil.copyfile(os.path.join(PHOTOS, "unique1.jpg"), victim)
        core.safe_delete([victim], app_dir)
        trash = os.path.join(app_dir, "_trash")
        check("delete moves file to _trash (not removed)",
              not os.path.exists(victim)
              and len(os.listdir(trash)) == 1,
              "trash=%s" % os.listdir(trash))
        restored, missing = core.undo_last(app_dir)
        check("undo restores the file",
              restored == [victim] and os.path.exists(victim) and not missing,
              "restored=%s missing=%s" % (restored, missing))
        restored2, _ = core.undo_last(app_dir)
        check("second undo is a no-op (empty log)",
              restored2 == [])

    # --- licence --------------------------------------------------------
    # find a valid key: brute-force the 8th hex digit so the checksum holds
    body = "ABCDEF0"
    for d in "0123456789abcdef":
        cand = "PHOTOSORTER-" + body + d
        if core.licence_is_valid(cand):
            valid_key = cand
            break
    check("licence: valid key accepted", core.licence_is_valid(valid_key),
          valid_key)
    check("licence: wrong checksum rejected",
          not core.licence_is_valid("PHOTOSORTER-ABCDEF01"))
    check("licence: wrong prefix rejected",
          not core.licence_is_valid("OTHER-ABCDEF00"))
    check("licence: short key rejected",
          not core.licence_is_valid("PHOTOSORTER-ABC"))
    check("licence: non-hex rejected",
          not core.licence_is_valid("PHOTOSORTER-ZZZZZZZZ"))

    # --- report export --------------------------------------------------
    with tempfile.TemporaryDirectory() as tmp:
        txt = os.path.join(tmp, "report.txt")
        csvp = os.path.join(tmp, "report.csv")
        core.export_report_txt(txt, result)
        core.export_report_csv(csvp, result)
        check("TXT report written and mentions groups",
              os.path.getsize(txt) > 0
              and "Exact duplicate groups: 1" in open(txt).read())
        check("CSV report has header + rows",
              os.path.getsize(csvp) > 0
              and open(csvp).read().count("\n") >= 5)

    # --- app imports headless -------------------------------------------
    proc = subprocess.run(
        [sys.executable, "-c", "import app; print('import ok')"],
        cwd=WORK, capture_output=True, text=True)
    check("app.py imports without a display",
          proc.returncode == 0 and "import ok" in proc.stdout,
          (proc.stderr or "").strip()[-200:])

    print("\n%d/%d tests passed" % (sum(RESULTS), len(RESULTS)))
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
