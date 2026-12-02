#!/usr/bin/env python3
"""Test suite for eBay Listing QA Checker (v1.0) — run from 09_EbayQA/:
    python3 test_desktop.py
Exit 0 = all pass. No network, no GUI. Regenerates samples first.
"""

import copy
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ebay_qa  # noqa: E402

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


def base_listing():
    """A compliant listing (parsed from the good sample)."""
    return ebay_qa.parse_listing(read("sample_good.txt"))


def listing(**overrides):
    base = base_listing()
    base.update(overrides)
    return copy.deepcopy(base)


def main():
    subprocess.run([sys.executable, "tests/make_samples.py"],
                   cwd=ROOT, check=True)
    print("== parse / render ==")
    good = ebay_qa.parse_listing(read("sample_good.txt"))
    check("good title parsed (78 chars)",
          len(good["title"]) == 78, f"got {len(good['title'])}")
    check("good brand parsed", good["brand"] == "Nike")
    check("good category parsed",
          good["category"] == "Men's Shoes > Athletic Shoes")
    check("good specifics parsed (9)",
          len(good["specifics"]) == 9, f"got {len(good['specifics'])}")
    check("good specifics include Brand specific",
          ("Brand", "Nike") in good["specifics"])
    check("good description parsed (4 lines)",
          good["description"].count("\n") == 3)
    check("good photos parsed", good["photos"] == 8)
    check("good photo px parsed", good["photo_px"] == 1600)
    check("good price parsed", good["price"] == "89.99")
    check("good returns/handling parsed",
          good["returns_set"] and good["handling_set"])
    check("parse/render round-trip (good)",
          ebay_qa.parse_listing(ebay_qa.render_listing(good)) == good)
    bad = ebay_qa.parse_listing(read("sample_bad.txt"))
    check("bad title length is 103", len(bad["title"]) == 103,
          f"got {len(bad['title'])}")
    check("bad subtitle length is 62", len(bad["subtitle"]) == 62,
          f"got {len(bad['subtitle'])}")
    check("bad description is 588 chars, one line",
          len(bad["description"]) == 588
          and bad["description"].count("\n") == 0,
          f"got {len(bad['description'])} chars")
    check("bad specifics parsed (4)",
          len(bad["specifics"]) == 4, f"got {len(bad['specifics'])}")
    check("parse/render round-trip (bad)",
          ebay_qa.parse_listing(ebay_qa.render_listing(bad)) == bad)

    print("== checks on good listing ==")
    rows = ebay_qa.check_listing(good)
    check("good listing: 30 rows", len(rows) == 30, f"got {len(rows)}")
    check("good listing: all PASS",
          all(r["status"] == "PASS" for r in rows),
          str([(r["code"], r["status"]) for r in rows
               if r["status"] != "PASS"]))

    print("== checks on bad listing ==")
    rows = ebay_qa.check_listing(bad)
    for code in ["E01", "E04", "E06", "E09", "E11", "E15", "E21",
                 "E22", "E26", "E27", "E30"]:
        check(f"bad listing: {code} FAIL", status(rows, code) == "FAIL",
              f"got {status(rows, code)}")
    for code in ["E05", "E07", "E10", "E12", "E14", "E20", "E23",
                 "E25", "E28", "E29"]:
        check(f"bad listing: {code} WARN", status(rows, code) == "WARN",
              f"got {status(rows, code)}")
    for code in ["E02", "E03", "E08", "E13", "E16", "E17", "E18",
                 "E19", "E24"]:
        check(f"bad listing: {code} PASS (discriminates)",
              status(rows, code) == "PASS", f"got {status(rows, code)}")

    print("== targeted checks: title ==")
    rows = ebay_qa.check_listing(listing(title=""))
    check("empty title: E02 FAIL", status(rows, "E02") == "FAIL")
    check("empty title: E03 skipped (PASS)",
          status(rows, "E03") == "PASS")
    rows = ebay_qa.check_listing(listing(title="Nike Shoes"))
    check("10-char title: E03 WARN", status(rows, "E03") == "WARN")
    check("10-char title: E01 PASS", status(rows, "E01") == "PASS")
    rows = ebay_qa.check_listing(listing(title="N" * 80))
    check("80-char title: E01 PASS", status(rows, "E01") == "PASS")
    rows = ebay_qa.check_listing(listing(title="N" * 81))
    check("81-char title: E01 FAIL", status(rows, "E01") == "FAIL")
    rows = ebay_qa.check_listing(listing(
        title="Nike Shoes? Really"))
    check("question mark: E04 FAIL", status(rows, "E04") == "FAIL")
    rows = ebay_qa.check_listing(listing(
        title="NIKE AIR FORCE 1 SNEAKERS"))
    check("all caps: E05 WARN", status(rows, "E05") == "WARN")
    rows = ebay_qa.check_listing(listing(
        title="Nike ★ Shoes ★ New"))
    check("star symbols: E06 FAIL", status(rows, "E06") == "FAIL")
    rows = ebay_qa.check_listing(listing(
        title="Nike Shoes 😀 New"))
    check("emoji: E06 FAIL", status(rows, "E06") == "FAIL")
    rows = ebay_qa.check_listing(listing(
        title="Nike Sneaker Sneakers Sneaker"))
    check("singular/plural counted as one word: E07 WARN",
          status(rows, "E07") == "WARN")
    rows = ebay_qa.check_listing(listing(
        title="Nike Sneaker Sneakers"))
    check("word twice: E07 PASS", status(rows, "E07") == "PASS")
    rows = ebay_qa.check_listing(listing(
        title="Air Force 1 Nike Sneakers"))
    check("brand not first: E08 WARN", status(rows, "E08") == "WARN")
    rows = ebay_qa.check_listing(listing(brand=""))
    check("empty brand: E08 skipped (PASS)",
          status(rows, "E08") == "PASS")
    for phrase in ["vs.", "cheaper than", "beats", "outperforms"]:
        rows = ebay_qa.check_listing(listing(
            title=f"Nike Shoes {phrase} Adidas"))
        check(f"comparison '{phrase}': E09 FAIL",
              status(rows, "E09") == "FAIL")
    rows = ebay_qa.check_listing(listing(
        title="Nike Shoes for Toyota Camry"))
    check("vehicle make in title: E10 WARN",
          status(rows, "E10") == "WARN")
    rows = ebay_qa.check_listing(listing(
        title="Nike Shoes BMW M3"))
    check("BMW in title: E10 WARN", status(rows, "E10") == "WARN")

    print("== targeted checks: subtitle ==")
    rows = ebay_qa.check_listing(listing(subtitle="S" * 55))
    check("55-char subtitle: E11 PASS", status(rows, "E11") == "PASS")
    rows = ebay_qa.check_listing(listing(subtitle="S" * 56))
    check("56-char subtitle: E11 FAIL", status(rows, "E11") == "FAIL")
    rows = ebay_qa.check_listing(listing(
        subtitle="Nike Force 1 Red Blue"))
    check("60% overlap exactly: E12 PASS (needs > 60%)",
          status(rows, "E12") == "PASS")
    rows = ebay_qa.check_listing(listing(subtitle="Nike Force 1 Red"))
    check("75% overlap: E12 WARN", status(rows, "E12") == "WARN")
    rows = ebay_qa.check_listing(listing(
        subtitle="Brand new in box, fast shipping"))
    check("different words: E12 PASS", status(rows, "E12") == "PASS")

    print("== targeted checks: specifics ==")
    rows = ebay_qa.check_listing(listing(specifics=[]))
    check("no specifics: E13 FAIL", status(rows, "E13") == "FAIL")
    check("no specifics: E14 skipped (PASS)",
          status(rows, "E14") == "PASS")
    rows = ebay_qa.check_listing(listing(specifics=[
        ("Brand", "Nike"), ("Color", "White"), ("Size", "10")]))
    check("3 filled specifics: E14 WARN",
          status(rows, "E14") == "WARN")
    rows = ebay_qa.check_listing(listing(specifics=[
        ("Brand", "Nike"), ("Color", "White"), ("Size", "10"),
        ("Material", "Leather")]))
    check("4 filled specifics: E14 PASS",
          status(rows, "E14") == "PASS")
    for value in ["", "N/A", "TBD", "unknown", "-"]:
        rows = ebay_qa.check_listing(listing(specifics=[
            ("Brand", "Nike"), ("Color", value), ("Size", "10"),
            ("Material", "Leather")]))
        check(f"placeholder '{value}': E15 FAIL",
              status(rows, "E15") == "FAIL")
    rows = ebay_qa.check_listing(listing(specifics=[
        ("Brand", "Nike"), ("Color", "Does not apply"),
        ("Size", "10"), ("Material", "Leather")]))
    check("'Does not apply' for a non-identifier: E15 FAIL",
          status(rows, "E15") == "FAIL")
    rows = ebay_qa.check_listing(listing(specifics=[
        ("Brand", "Nike"), ("UPC", "Does not apply"),
        ("Size", "10"), ("Material", "Leather")]))
    check("'Does not apply' for UPC: E15 PASS",
          status(rows, "E15") == "PASS")
    check("'Does not apply' for UPC: E17 PASS",
          status(rows, "E17") == "PASS")
    rows = ebay_qa.check_listing(listing(specifics=[
        ("Color", "White"), ("Size", "10"), ("Material", "Leather"),
        ("Condition", "New")]))
    check("Brand specific missing: E16 FAIL",
          status(rows, "E16") == "FAIL")
    rows = ebay_qa.check_listing(listing(specifics=[
        ("Color", "White"), ("Size", "10"), ("Material", "Leather"),
        ("Condition", "New")], brand=""))
    check("brand field empty: E16 skipped (PASS)",
          status(rows, "E16") == "PASS")
    rows = ebay_qa.check_listing(listing(specifics=[
        ("Brand", "Nike"), ("Color", "White"), ("Size", "10"),
        ("Material", "Leather")]))
    check("no identifier at all: E17 WARN",
          status(rows, "E17") == "WARN")
    rows = ebay_qa.check_listing(listing(specifics=[
        ("Brand", "Nike"), ("UPC", "N/A"), ("Size", "10"),
        ("Material", "Leather")]))
    check("UPC 'N/A': E17 WARN + E15 FAIL",
          status(rows, "E17") == "WARN"
          and status(rows, "E15") == "FAIL")
    rows = ebay_qa.check_listing(listing(specifics=[
        ("Brand", "Nike"), ("UPC", "123456789012"), ("Size", "10"),
        ("Material", "Leather")]))
    check("real UPC: E17 PASS", status(rows, "E17") == "PASS")
    rows = ebay_qa.check_listing(listing(category=""))
    check("empty category: E18 FAIL", status(rows, "E18") == "FAIL")

    print("== targeted checks: description ==")
    rows = ebay_qa.check_listing(listing(description=""))
    check("empty description: E19 FAIL",
          status(rows, "E19") == "FAIL")
    rows = ebay_qa.check_listing(listing(description="x" * 501))
    check("0 breaks, 501 chars: E20 WARN",
          status(rows, "E20") == "WARN")
    rows = ebay_qa.check_listing(listing(description="x" * 500))
    check("0 breaks, 500 chars: E20 PASS",
          status(rows, "E20") == "PASS")
    rows = ebay_qa.check_listing(listing(
        description="Line one.\nLine two.\nLine three.\n" + "x" * 600))
    check("3 breaks, 600 chars: E20 PASS",
          status(rows, "E20") == "PASS")
    rows = ebay_qa.check_listing(listing(
        description="Call 555-123-4567 for details."))
    check("phone in description: E21 FAIL",
          status(rows, "E21") == "FAIL")
    rows = ebay_qa.check_listing(listing(
        description="Email me at seller@example.com."))
    check("email in description: E21 FAIL",
          status(rows, "E21") == "FAIL")
    rows = ebay_qa.check_listing(listing(
        description="See https://example.com for photos."))
    check("URL in description: E21 FAIL",
          status(rows, "E21") == "FAIL")
    for tag in ["<script>alert(1)</script>",
                "<iframe src='x'></iframe>", "<form></form>"]:
        rows = ebay_qa.check_listing(listing(description=f"Hi {tag}"))
        check(f"{tag[:8]}... in description: E22 FAIL",
              status(rows, "E22") == "FAIL")
    rows = ebay_qa.check_listing(listing(
        description="Bold <b>text</b> here."))
    check("plain <b> tag: E22 PASS (only script/iframe/form)",
          status(rows, "E22") == "PASS")
    rows = ebay_qa.check_listing(listing(
        description="Fits Toyota Camry 2019."))
    check("vehicle make in description: E23 WARN",
          status(rows, "E23") == "WARN")

    print("== targeted checks: photos / terms / price ==")
    rows = ebay_qa.check_listing(listing(photos=0))
    check("0 photos: E24 FAIL", status(rows, "E24") == "FAIL")
    check("0 photos: E25 skipped (PASS)",
          status(rows, "E25") == "PASS")
    check("0 photos: E26 skipped (PASS)",
          status(rows, "E26") == "PASS")
    check("0 photos: E27 skipped (PASS)",
          status(rows, "E27") == "PASS")
    rows = ebay_qa.check_listing(listing(photos=2))
    check("2 photos: E25 WARN", status(rows, "E25") == "WARN")
    rows = ebay_qa.check_listing(listing(photos=3))
    check("3 photos: E25 PASS", status(rows, "E25") == "PASS")
    rows = ebay_qa.check_listing(listing(photo_px=499))
    check("499 px: E26 FAIL", status(rows, "E26") == "FAIL")
    rows = ebay_qa.check_listing(listing(photo_px=500))
    check("500 px: E26 PASS", status(rows, "E26") == "PASS")
    rows = ebay_qa.check_listing(listing(photo_text=True))
    check("photo text: E27 FAIL", status(rows, "E27") == "FAIL")
    rows = ebay_qa.check_listing(listing(photo_bg_white=False))
    check("non-white background only: E27 WARN",
          status(rows, "E27") == "WARN")
    check("non-white background only: severity WARNING",
          [r for r in rows if r["code"] == "E27"][0]["severity"]
          == "WARNING")
    rows = ebay_qa.check_listing(listing(photo_text=True,
                                         photo_bg_white=False))
    check("text + non-white background: E27 FAIL",
          status(rows, "E27") == "FAIL")
    rows = ebay_qa.check_listing(listing(returns_set=False))
    check("no return policy: E28 WARN",
          status(rows, "E28") == "WARN")
    rows = ebay_qa.check_listing(listing(handling_set=False))
    check("no handling time: E29 WARN",
          status(rows, "E29") == "WARN")
    for bad_price in ["", "0", "$0", "-5", "abc"]:
        rows = ebay_qa.check_listing(listing(price=bad_price))
        check(f"price '{bad_price}': E30 FAIL",
              status(rows, "E30") == "FAIL")
    rows = ebay_qa.check_listing(listing(price="$89.99"))
    check("price '$89.99': E30 PASS", status(rows, "E30") == "PASS")

    print("== full auto-fix ==")
    fixed, applied = ebay_qa.fix_listing(bad, full=True)
    rows = ebay_qa.check_listing(fixed)
    for code in ["E01", "E04", "E05", "E06", "E07", "E09", "E11",
                 "E15", "E20", "E21", "E22"]:
        check(f"fixed listing: {code} PASS",
              status(rows, code) == "PASS",
              f"got {status(rows, code)}: "
              f"{[r for r in rows if r['code'] == code][0]['messages'][:1]}")
    check("fixed title is 80 chars or fewer",
          len(fixed["title"]) <= 80, f"got {len(fixed['title'])}")
    check("fixed title has no '?'",
          "?" not in fixed["title"])
    check("fixed title has no decorative symbols",
          not any(ch in fixed["title"]
                  for ch in ebay_qa.DECORATIVE_CHARS)
          and not ebay_qa.EMOJI_RE.search(fixed["title"]))
    check("fixed subtitle is 55 chars or fewer",
          len(fixed["subtitle"]) <= 55,
          f"got {len(fixed['subtitle'])}")
    check("fixed description has no URL/phone/script",
          not ebay_qa.URL_RE.search(fixed["description"])
          and not ebay_qa.PHONE_RE.search(fixed["description"])
          and "<script" not in fixed["description"].lower())
    check("fixed description has 3+ line breaks",
          fixed["description"].count("\n") >= 3,
          f"got {fixed['description'].count(chr(10))}")
    check("fixed specifics keep UPC 'Does not apply'",
          ("UPC", "Does not apply") in fixed["specifics"])
    check("fixed specifics have no placeholders",
          not any(ebay_qa.is_placeholder(k, v)
                  for k, v in fixed["specifics"]))
    check("fix reports what it did", len(applied) >= 5, str(applied))
    check("fix is idempotent",
          ebay_qa.fix_listing(fixed, full=True)[0] == fixed)
    # Human-judgment issues stay reported after the fix.
    remaining = [(r["code"], r["status"]) for r in rows
                 if r["status"] != "PASS"]
    check("10 issues remain after fix (need a human)",
          len(remaining) == 10, str(remaining))
    for code in ["E10", "E12", "E14", "E23", "E25", "E26", "E27",
                 "E28", "E29", "E30"]:
        check(f"{code} still reported after fix (needs a human)",
              status(rows, code) != "PASS",
              f"got {status(rows, code)}")
    # Fixer adds a missing Brand specific instead of inventing words.
    no_brand = listing(specifics=[
        ("Color", "White"), ("Size", "10"), ("Material", "Leather"),
        ("Condition", "New")])
    fixed_nb, _ = ebay_qa.fix_listing(no_brand, full=True)
    check("fixer adds missing Brand specific",
          ("Brand", "Nike") in fixed_nb["specifics"])
    check("Brand specific added: E16 PASS",
          status(ebay_qa.check_listing(fixed_nb), "E16") == "PASS")

    print("== basic fix (Free) ==")
    fixed_b, _ = ebay_qa.fix_listing(bad, full=False)
    rows_b = ebay_qa.check_listing(fixed_b)
    check("basic fix: E04 '?' removed",
          status(rows_b, "E04") == "PASS")
    check("basic fix: E06 symbols removed",
          status(rows_b, "E06") == "PASS")
    check("basic fix: E15 placeholders dropped",
          status(rows_b, "E15") == "PASS")
    check("basic fix: E01 title NOT trimmed (Pro only)",
          status(rows_b, "E01") == "FAIL")
    check("basic fix: E07 repeats NOT dropped (Pro only)",
          status(rows_b, "E07") == "WARN")
    check("basic fix: E11 subtitle NOT trimmed (Pro only)",
          status(rows_b, "E11") == "FAIL")
    check("basic fix: E20 wall NOT split (Pro only)",
          status(rows_b, "E20") == "WARN")
    check("basic fix: E21/E22 NOT cleaned (Pro only)",
          status(rows_b, "E21") == "FAIL"
          and status(rows_b, "E22") == "FAIL")

    print("== free/pro check sets ==")
    check("free set is E01-E10",
          ebay_qa.FREE_CHECKS == [f"E{i:02d}" for i in range(1, 11)])
    check("30 checks defined", len(ebay_qa.ALL_CHECKS) == 30)

    print("== licence key format ==")
    key = "EBAYQA-00000000"
    digits = [int(ch, 16) for ch in key.split("-")[1]]
    check("test key passes digit-sum check",
          sum(digits) % 16 == 0
          and re.fullmatch(r"EBAYQA-[0-9A-F]{8}", key) is not None)

    print(f"\n{PASSED} passed, {FAILED} failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
