#!/usr/bin/env python3
"""Test suite for Amazon Listing QA Checker (v1.0) — run from 08_AmazonQA/:
    python3 test_desktop.py
Exit 0 = all pass. No network, no GUI. Regenerates samples first.
"""

import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import amazon_qa  # noqa: E402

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


def listing(**overrides):
    base = {"title": "Northvale Insulated Water Bottle, 32 oz",
            "brand": "Northvale", "highlights": "",
            "bullets": ["Stainless Steel Body: 18/8 steel finish",
                        "Capacity: Holds 32 oz; marked at every 8 oz",
                        "Leak-Proof Lid: Twist cap seals tight"],
            "description": "Insulated stainless steel water bottle.",
            "search_terms": "hydration flask gym",
            "media": False}
    base.update(overrides)
    return base


def main():
    subprocess.run([sys.executable, "tests/make_samples.py"],
                   cwd=ROOT, check=True)
    print("== parse / render ==")
    good = amazon_qa.parse_listing(read("sample_good.txt"))
    check("good title parsed", good["title"].startswith("Northvale"))
    check("good brand parsed", good["brand"] == "Northvale")
    check("good bullets parsed (5)", len(good["bullets"]) == 5,
          f"got {len(good['bullets'])}")
    check("good search terms parsed",
          good["search_terms"] == "hydration flask gym school hiking thermos")
    check("good media flag parsed", good["media"] is False)
    check("parse/render round-trip",
          amazon_qa.parse_listing(amazon_qa.render_listing(good)) == good)
    bad = amazon_qa.parse_listing(read("sample_bad.txt"))
    check("bad bullets parsed (9 incl. empty)",
          len(bad["bullets"]) == 9, f"got {len(bad['bullets'])}")
    check("bad title length is 96", len(bad["title"]) == 96,
          f"got {len(bad['title'])}")

    print("== checks on good listing ==")
    rows = amazon_qa.check_listing(good)
    check("good listing: 30 rows", len(rows) == 30, f"got {len(rows)}")
    check("good listing: all PASS",
          all(r["status"] == "PASS" for r in rows),
          str([(r["code"], r["status"]) for r in rows
               if r["status"] != "PASS"]))

    print("== checks on bad listing ==")
    rows = amazon_qa.check_listing(bad)
    # A11/A21 are PASS on the bad sample (enough bullets, short
    # description) — they are covered by targeted tests below.
    for code in ["A01", "A03", "A04", "A12", "A13", "A14", "A15",
                 "A16", "A17", "A22", "A23", "A25"]:
        check(f"bad listing: {code} FAIL", status(rows, code) == "FAIL",
              f"got {status(rows, code)}")
    for code in ["A05", "A06", "A07", "A09", "A10", "A18", "A19",
                 "A20", "A26", "A27", "A28"]:
        check(f"bad listing: {code} WARN", status(rows, code) == "WARN",
              f"got {status(rows, code)}")
    for code in ["A02", "A08", "A11", "A21", "A24", "A29", "A30"]:
        check(f"bad listing: {code} PASS (discriminates)",
              status(rows, code) == "PASS", f"got {status(rows, code)}")

    print("== targeted checks ==")
    rows = amazon_qa.check_listing(listing(
        description="Plain text with a stray </b> closing tag."))
    check("closing tag only: A23 FAIL", status(rows, "A23") == "FAIL")
    fixed_c, _ = amazon_qa.fix_listing(
        listing(description="Visit us <b>today</b> for details."),
        full=True)
    check("fix strips opening and closing tags",
          "<b>" not in fixed_c["description"]
          and "</b>" not in fixed_c["description"])
    rows = amazon_qa.check_listing(listing(
        title="X" * 201, media=True))
    check("media listing: A01 skipped (PASS)", status(rows, "A01") == "PASS")
    check("201-char title: A02 FAIL", status(rows, "A02") == "FAIL")
    rows = amazon_qa.check_listing(listing(
        title="Northvale Water Bottle for Two Kids, 32 oz"))
    check("spelled-out number: A08 WARN", status(rows, "A08") == "WARN")
    rows = amazon_qa.check_listing(listing(bullets=[
        "Stainless Steel Body: 18/8 steel finish",
        "Capacity: Holds 32 oz; marked at every 8 oz"]))
    check("2 bullets: A11 FAIL", status(rows, "A11") == "FAIL")
    rows = amazon_qa.check_listing(listing(description="x" * 2001))
    check("2001-char description: A21 FAIL",
          status(rows, "A21") == "FAIL")
    rows = amazon_qa.check_listing(listing(description=""))
    check("empty description: A24 WARN", status(rows, "A24") == "WARN")
    rows = amazon_qa.check_listing(listing(brand="B" * 51))
    check("51-char brand: A29 WARN", status(rows, "A29") == "WARN")
    rows = amazon_qa.check_listing(listing(brand=""))
    check("empty brand: A30 WARN", status(rows, "A30") == "WARN")
    check("empty brand: A07 skipped (PASS)",
          status(rows, "A07") == "PASS")
    check("UTF-8 byte count: café is 5 bytes",
          len("café".encode("utf-8")) == 5)
    rows = amazon_qa.check_listing(listing(
        search_terms="a" * 249))
    check("249-byte search terms: A25 PASS",
          status(rows, "A25") == "PASS")
    rows = amazon_qa.check_listing(listing(
        search_terms="a" * 250))
    check("250-byte search terms: A25 FAIL",
          status(rows, "A25") == "FAIL")
    rows = amazon_qa.check_listing(listing(
        title="Northvale Bottle Bottle Bottle"))
    check("singular/plural counted as one word: A04 FAIL",
          status(rows, "A04") == "FAIL")
    rows = amazon_qa.check_listing(listing(
        title="Northvale Bottles Bottle Bottle"))
    check("bottles + bottle mix: A04 FAIL",
          status(rows, "A04") == "FAIL")

    print("== full auto-fix ==")
    fixed, applied = amazon_qa.fix_listing(bad, full=True)
    rows = amazon_qa.check_listing(fixed)
    for code in ["A01", "A03", "A04", "A05", "A09", "A10", "A13",
                 "A14", "A15", "A16", "A17", "A18", "A19", "A20",
                 "A22", "A23", "A25", "A26", "A27", "A28"]:
        check(f"fixed listing: {code} PASS",
              status(rows, code) == "PASS",
              f"got {status(rows, code)}: "
              f"{[r for r in rows if r['code'] == code][0]['messages'][:1]}")
    check("fixed title is 75 chars or fewer",
          len(fixed["title"]) <= 75, f"got {len(fixed['title'])}")
    check("fixed title has no banned characters",
          not any(ch in fixed["title"]
                  for ch in amazon_qa.BANNED_TITLE_CHARS))
    check("fixed search terms under 250 bytes",
          len(fixed["search_terms"].encode("utf-8")) < 250)
    check("fixed bullets have no banned characters or emoji",
          not any(ch in b for b in fixed["bullets"]
                  for ch in amazon_qa.BANNED_BULLET_CHARS)
          and not any(amazon_qa.EMOJI_RE.search(b)
                      for b in fixed["bullets"]))
    check("fixed bullets: no duplicates",
          len({" ".join(amazon_qa.words_of(b)) for b in fixed["bullets"]})
          == len(fixed["bullets"]))
    check("fix reports what it did", len(applied) >= 5, str(applied))
    check("fix is idempotent",
          amazon_qa.fix_listing(fixed, full=True)[0] == fixed)
    # Human-judgment issues stay reported after the fix.
    check("promo terms still reported after fix (needs a human)",
          status(rows, "A06") == "WARN")
    check("brand-first title still reported after fix (needs a human)",
          status(rows, "A07") == "WARN")
    check("short bullets still reported after fix (needs a human)",
          status(rows, "A12") == "FAIL")

    print("== basic fix (Free) ==")
    fixed_b, _ = amazon_qa.fix_listing(bad, full=False)
    rows_b = amazon_qa.check_listing(fixed_b)
    check("basic fix: A03 banned chars removed",
          status(rows_b, "A03") == "PASS")
    check("basic fix: A01 title NOT trimmed (Pro only)",
          status(rows_b, "A01") == "FAIL")
    check("basic fix: A25 search terms NOT cleaned (Pro only)",
          status(rows_b, "A25") == "FAIL")
    check("basic fix: empty bullets dropped",
          all(b.strip() for b in fixed_b["bullets"]))

    print("== free/pro check sets ==")
    check("free set is A01-A10",
          amazon_qa.FREE_CHECKS == [f"A{i:02d}" for i in range(1, 11)])
    check("30 checks defined", len(amazon_qa.ALL_CHECKS) == 30)

    print("== licence key format ==")
    key = "AMAZONQA-00000000"
    digits = [int(ch, 16) for ch in key.split("-")[1]]
    check("test key passes digit-sum check",
          sum(digits) % 16 == 0
          and re.fullmatch(r"AMAZONQA-[0-9A-F]{8}", key) is not None)

    print(f"\n{PASSED} passed, {FAILED} failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
