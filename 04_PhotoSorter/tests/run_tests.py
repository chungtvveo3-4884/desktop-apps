"""Test suite for Photo Sorter + Duplicate Cleaner core engine.

Prints PASS/FAIL per case and exits 0 only if all pass.
Run from the work dir:  python3 tests/run_tests.py
Regenerates the test photo set first (needs Pillow), then the mixed
file set for the v2 "All file types" mode.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(HERE)
PHOTOS = os.path.join(HERE, "photos")
FILES = os.path.join(HERE, "files")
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
    subprocess.run([sys.executable, os.path.join(HERE, "gen_files.py")],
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

    # --- v2: All file types mode ----------------------------------------
    check("core.VERSION is 1.1.0", core.VERSION == "1.1.0", core.VERSION)
    check("default scan mode is images",
          core.scan([PHOTOS])["mode"] == core.MODE_IMAGES)

    all_result = core.scan([FILES], mode=core.MODE_ALL)
    check("all-mode scan finds 15 files", len(all_result["files"]) == 15,
          "found %d" % len(all_result["files"]))
    check("all-mode reports mode 'all'",
          all_result["mode"] == core.MODE_ALL)

    all_exact_sets = [set(os.path.basename(i["path"]) for i in g)
                      for g in all_result["exact"]]
    check("all-mode: exactly 4 exact groups", len(all_result["exact"]) == 4,
          "groups=%d %s" % (len(all_result["exact"]), all_exact_sets))
    check("exact group PDF pair",
          {"report.pdf", "report_copy.pdf"} in all_exact_sets,
          str(all_exact_sets))
    check("exact group DOCX pair",
          {"notes.docx", "notes_copy.docx"} in all_exact_sets,
          str(all_exact_sets))
    check("exact group ZIP pair",
          {"data.zip", "data_copy.zip"} in all_exact_sets,
          str(all_exact_sets))
    check("exact group MP3 pair",
          {"song.mp3", "song_copy.mp3"} in all_exact_sets,
          str(all_exact_sets))

    all_sim_sets = [set(os.path.basename(i["path"]) for i in g)
                    for g in all_result["similar"]]
    check("all-mode: exactly 1 similar group (images still dHash)",
          len(all_result["similar"]) == 1, str(all_sim_sets))
    check("similar group is base + small + lowq (base has no exact twin here)",
          {"base.jpg", "base_small.jpg", "base_lowq.jpg"} in all_sim_sets,
          str(all_sim_sets))

    poss_sets = [set(i["path"] for i in g) for g in all_result["possible"]]
    check("all-mode: exactly 1 possible group",
          len(all_result["possible"]) == 1, str(poss_sets))
    check("possible group is the two budget.xlsx (same name + size)",
          len(poss_sets) == 1 and all(
              os.path.basename(p) == "budget.xlsx" for p in poss_sets[0])
          and len(poss_sets[0]) == 2, str(poss_sets))
    exact_paths = {i["path"] for g in all_result["exact"] for i in g}
    check("exact members never appear in possible groups",
          not any(exact_paths & s for s in poss_sets))

    # images-only mode on the mixed folder sees only the 3 photos
    img_result = core.scan([FILES], mode=core.MODE_IMAGES)
    check("images-mode on mixed folder finds only 3 images",
          len(img_result["files"]) == 3, "found %d" % len(img_result["files"]))
    check("images-mode: 0 exact, 1 similar, 0 possible",
          len(img_result["exact"]) == 0
          and len(img_result["similar"]) == 1
          and len(img_result.get("possible", [])) == 0,
          "exact=%d similar=%d possible=%d" % (
              len(img_result["exact"]), len(img_result["similar"]),
              len(img_result.get("possible", []))))

    # all-mode on the pure-photo folder: no false "possible" groups
    photos_all = core.scan([PHOTOS], mode=core.MODE_ALL)
    check("all-mode on photo folder: possible == 0",
          len(photos_all.get("possible", [])) == 0,
          str(photos_all.get("possible", [])))

    # file type labels
    check("file_type labels",
          core.file_type("a.pdf") == "PDF"
          and core.file_type("a.docx") == "Document"
          and core.file_type("a.zip") == "Archive"
          and core.file_type("a.mp3") == "Audio"
          and core.file_type("a.mp4") == "Video"
          and core.file_type("a.jpg") == "Image"
          and core.file_type("a.xyz") == "Other")

    # sort: non-images by mtime, images still by EXIF
    by_name = {os.path.basename(i["path"]): i for i in all_result["files"]}
    with tempfile.TemporaryDirectory() as tmp:
        dest = os.path.join(tmp, "sorted")
        plan = core.sort_plan([by_name["memo.txt"]], dest)
        check("sort non-image by mtime -> 2023/08",
              len(plan) == 1
              and plan[0][1] == os.path.join(dest, "2023", "08", "memo.txt"),
              str(plan))
        plan = core.sort_plan([by_name["clip.mp4"]], dest)
        check("sort non-image by mtime -> 2024/01",
              len(plan) == 1
              and plan[0][1] == os.path.join(dest, "2024", "01", "clip.mp4"),
              str(plan))
        plan = core.sort_plan([by_name["memo.txt"], by_name["clip.mp4"]],
                              dest)
        n = core.apply_sort_plan(plan)
        check("apply_sort_plan moves non-images into YYYY/MM",
              n == 2
              and os.path.exists(os.path.join(dest, "2023", "08", "memo.txt"))
              and os.path.exists(os.path.join(dest, "2024", "01", "clip.mp4"))
              and not os.path.exists(by_name["memo.txt"]["path"]),
              "moved=%d" % n)
    exif_all = [i for i in photos_all["files"]
                if os.path.basename(i["path"]) == "exif_dated.jpg"][0]
    check("all-mode: EXIF date still wins for images (2021-05-17)",
          exif_all["date"].year == 2021 and exif_all["date"].month == 5
          and exif_all["date"].day == 17, str(exif_all["date"]))

    # safe delete + undo still work for non-image files
    with tempfile.TemporaryDirectory() as tmp:
        app_dir = os.path.join(tmp, "app")
        os.makedirs(app_dir)
        victim = os.path.join(tmp, "victim.pdf")
        shutil.copyfile(os.path.join(FILES, "report.pdf"), victim)
        core.safe_delete([victim], app_dir)
        check("delete moves a PDF to _trash",
              not os.path.exists(victim)
              and len(os.listdir(os.path.join(app_dir, "_trash"))) == 1)
        restored, missing = core.undo_last(app_dir)
        check("undo restores the PDF",
              restored == [victim] and os.path.exists(victim) and not missing)

    # reports carry mode + possible groups + file_type column
    with tempfile.TemporaryDirectory() as tmp:
        txt = os.path.join(tmp, "report.txt")
        csvp = os.path.join(tmp, "report.csv")
        core.export_report_txt(txt, all_result)
        core.export_report_csv(csvp, all_result)
        body = open(txt).read()
        check("TXT report mentions mode all + possible groups",
              "Mode: all" in body and "Possible duplicate groups: 1" in body)
        check("CSV report has file_type column",
              open(csvp).readline().strip().split(",")[4] == "file_type")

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
