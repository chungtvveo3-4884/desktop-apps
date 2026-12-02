#!/usr/bin/env python3
"""Test suite for the Offline PDF Toolkit (v1.0).

Generates the sample PDFs first (tests/make_samples.py), then checks
every engine operation and QA check. Plain asserts, no test framework.

Run:  python3 test_desktop.py
Exit 0 = all pass.
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tests"))

import pdf_toolkit as eng  # noqa: E402

SAMPLES = os.path.join(HERE, "samples")
TMP = os.path.join(HERE, "tests", "tmp_out")

PASSED = 0


def check(cond, label):
    global PASSED
    assert cond, f"FAIL: {label}"
    PASSED += 1
    print(f"  ok: {label}")


def fresh_tmp():
    import shutil
    shutil.rmtree(TMP, ignore_errors=True)
    os.makedirs(TMP, exist_ok=True)


def main():
    print("== generating samples ==")
    subprocess.run([sys.executable, os.path.join(HERE, "tests",
                                                 "make_samples.py")],
                   check=True)
    fresh_tmp()
    good = os.path.join(SAMPLES, "sample_good.pdf")
    mixed = os.path.join(SAMPLES, "sample_mixed.pdf")
    bad = os.path.join(SAMPLES, "sample_bad.pdf")
    big = os.path.join(SAMPLES, "sample_big.pdf")
    enc = os.path.join(SAMPLES, "sample_encrypted.pdf")
    corrupt = os.path.join(SAMPLES, "sample_corrupt.pdf")

    print("== pdf_info ==")
    info = eng.pdf_info(good)
    check(info["ok"] and info["pages"] == 4, "good: 4 pages")
    check(info["has_text"] is True, "good: has extractable text")
    check(info["uniform_size"] is True, "good: uniform page size")
    check(info["title"] == "Good Sample PDF", "good: title read")
    check(info["author"] == "QA Bot", "good: author read")
    check(info["blank_pages"] == 0, "good: no blank pages")
    check(info["version"] == "1.4", "good: version 1.4")

    info = eng.pdf_info(mixed)
    check(info["pages"] == 5, "mixed: 5 pages")
    check(info["blank_pages"] == 1, "mixed: 1 blank page")
    check(info["uniform_size"] is False, "mixed: sizes differ")
    check(info["author"] == "", "mixed: no author")

    info = eng.pdf_info(bad)
    check(info["has_text"] is False, "bad: no extractable text")
    check(info["blank_pages"] == 3, "bad: 3 blank pages")

    info = eng.pdf_info(enc)
    check(info["ok"] and info["encrypted"] is True, "encrypted: flagged")
    check(info["pages"] is None, "encrypted: pages unknown")

    info = eng.pdf_info(corrupt)
    check(info["ok"] is False, "corrupt: not ok")

    print("== check_pdf (QA checks) ==")
    rows = {r["code"]: r for r in eng.check_pdf(good)}
    check(all(r["status"] == "PASS" for r in rows.values()),
          "good: all 10 checks PASS")
    rows = {r["code"]: r for r in eng.check_pdf(bad)}
    check(rows["P03"]["status"] == "WARN", "bad: P03 no text WARN")
    check(rows["P04"]["status"] == "WARN", "bad: P04 no title WARN")
    check(rows["P06"]["status"] == "WARN", "bad: P06 blank pages WARN")
    check(rows["P10"]["status"] == "WARN", "bad: P10 no author WARN")
    rows = {r["code"]: r for r in eng.check_pdf(mixed)}
    check(rows["P05"]["status"] == "WARN", "mixed: P05 size WARN")
    check(rows["P06"]["status"] == "WARN", "mixed: P06 blank WARN")
    rows = {r["code"]: r for r in eng.check_pdf(enc)}
    check(rows["P02"]["status"] == "FAIL", "encrypted: P02 FAIL")
    rows = {r["code"]: r for r in eng.check_pdf(corrupt)}
    check(rows["P01"]["status"] == "FAIL", "corrupt: P01 FAIL")
    rows = {r["code"]: r for r in eng.check_pdf(big)}
    check(rows["P07"]["status"] == "INFO", "big: P07 >10MB INFO")

    print("== parse_page_spec ==")
    check(eng.parse_page_spec("1-3,5", 5) == [0, 1, 2, 4], "spec 1-3,5")
    check(eng.parse_page_spec(" 2 ", 5) == [1], "spec single page")
    try:
        eng.parse_page_spec("0-2", 5)
        check(False, "spec 0-2 rejected")
    except eng.PdfToolkitError:
        check(True, "spec 0-2 rejected")
    try:
        eng.parse_page_spec("1-9", 5)
        check(False, "spec 1-9 rejected")
    except eng.PdfToolkitError:
        check(True, "spec 1-9 rejected")
    try:
        eng.parse_page_spec("abc", 5)
        check(False, "spec abc rejected")
    except eng.PdfToolkitError:
        check(True, "spec abc rejected")

    print("== merge ==")
    out = os.path.join(TMP, "merged.pdf")
    res = eng.merge_pdfs([good, mixed], out)
    check(res["ok"] and res["pages"] == 9, "merge good+mixed = 9 pages")
    check(eng.pdf_info(out)["pages"] == 9, "merged file has 9 pages")
    res = eng.merge_pdfs([good, enc], out)
    check(res["ok"] and res["pages"] == 4, "merge skips encrypted file")
    check("Skipped" in res["message"], "merge reports skipped file")
    res = eng.merge_pdfs([], out)
    check(res["ok"] is False, "merge with no files fails")
    res = eng.merge_pdfs([corrupt], out)
    check(res["ok"] is False, "merge of corrupt file fails")

    print("== split ==")
    res = eng.split_pdf(good, os.path.join(TMP, "split_each"), "each")
    check(res["ok"] and len(res["files"]) == 4, "split each page = 4 files")
    check(eng.pdf_info(res["files"][0])["pages"] == 1,
          "split each: 1 page per file")
    res = eng.split_pdf(good, os.path.join(TMP, "split_range"), "range",
                        spec="2-3")
    check(res["ok"] and len(res["files"]) == 1, "split range = 1 file")
    check(eng.pdf_info(res["files"][0])["pages"] == 2,
          "split range 2-3 = 2 pages")
    res = eng.split_pdf(mixed, os.path.join(TMP, "split_every"), "every",
                        every=2)
    check(res["ok"] and len(res["files"]) == 3,
          "split every 2 of 5 pages = 3 files")
    res = eng.split_pdf(good, os.path.join(TMP, "x"), "range", spec="1-9")
    check(res["ok"] is False, "split bad range fails")
    res = eng.split_pdf(enc, os.path.join(TMP, "x"), "each")
    check(res["ok"] is False, "split encrypted fails")

    print("== optimize ==")
    out = os.path.join(TMP, "optimized.pdf")
    res = eng.optimize_pdf(mixed, out)
    check(res["ok"], "optimize mixed ok")
    check(eng.pdf_info(out)["pages"] == 5, "optimized keeps 5 pages")
    check(res["before"] > 0 and res["after"] > 0,
          "optimize reports before/after sizes")
    # Note: a hand-minimal sample can rebuild slightly LARGER (pypdf adds
    # its own producer objects); real-world PDFs with dead objects shrink.
    # The honest guarantee is validity + same pages + metadata stripped.
    check(eng.pdf_info(out)["title"] == "",
          "optimize strips metadata")
    res = eng.optimize_pdf(enc, out)
    check(res["ok"] is False, "optimize encrypted fails")

    print("== extract text ==")
    out = os.path.join(TMP, "extracted.txt")
    res = eng.extract_text(good, out)
    check(res["ok"] and res["pages"] == 4, "extract good: 4 pages")
    with open(out, encoding="utf-8") as f:
        content = f.read()
    check("Good sample, page 1" in content, "extracted text is correct")
    check("--- page 4 ---" in content, "extract marks every page")
    res = eng.extract_text(bad, out)
    check(res["ok"] and res["empty_pages"] == 3,
          "extract bad: 3 empty pages counted")
    res = eng.extract_text(enc, out)
    check(res["ok"] is False, "extract encrypted fails")

    print("== rotate ==")
    out = os.path.join(TMP, "rotated.pdf")
    res = eng.rotate_pdf(good, out, 90)
    check(res["ok"] and res["pages"] == 4, "rotate 90 all pages")
    from pypdf import PdfReader
    page = PdfReader(out).pages[0]
    check(page.get("/Rotate", 0) in (90, "90"), "rotated page reports 90")
    res = eng.rotate_pdf(good, out, 180, pages="2")
    check(res["ok"] and res["pages"] == 1, "rotate page 2 only")
    res = eng.rotate_pdf(good, out, 45)
    check(res["ok"] is False, "rotate 45 rejected")
    res = eng.rotate_pdf(enc, out, 90)
    check(res["ok"] is False, "rotate encrypted fails")

    print("== licence keys ==")
    import app as appmod
    check(appmod.validate_key("PDFTOOL-00000000"), "test key valid")
    check(appmod.validate_key("pdftool-00000000"), "lowercase key valid")
    check(not appmod.validate_key("PDFTOOL-00000001"),
          "bad checksum rejected")
    check(not appmod.validate_key("PDFTOOL-XYZ"), "bad format rejected")
    check(not appmod.validate_key(""), "empty key rejected")
    check("merge" in eng.FREE_OPS and "optimize" not in eng.FREE_OPS,
          "Free ops = merge/split/info only")
    check("optimize" in eng.PRO_OPS and "batch" in eng.PRO_OPS,
          "Pro ops include optimize + batch")

    print(f"\nALL {PASSED} TESTS PASSED")


if __name__ == "__main__":
    main()
