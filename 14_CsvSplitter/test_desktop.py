#!/usr/bin/env python3
"""Test suite for CSV Splitter & Cleaner (v1.0) — run from
14_CsvSplitter/:
    python3 test_desktop.py
Exit 0 = all pass. No network, no GUI. Regenerates samples first.
"""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import csv_splitter as cs  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(ROOT, "samples")
TMP = os.path.join(ROOT, "tests", "tmp_out")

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


def read_bytes(name):
    with open(os.path.join(SAMPLES, name), "rb") as fh:
        return fh.read()


def status(report, code):
    for row in report["checks"]:
        if row["code"] == code:
            return row["status"]
    return None


def rows_from_text(text, delim=","):
    return cs.parse_text(text, delim)


def main():
    subprocess.run([sys.executable, "tests/make_samples.py"],
                   cwd=ROOT, check=True)
    os.makedirs(TMP, exist_ok=True)

    # ---------------------------------------------------------- keys
    print("keys")
    check("test key valid", cs.validate_key("CSVSPLIT-00000000"))
    check("valid key checksum", cs.validate_key("CSVSPLIT-0000002E"))
    check("bad checksum rejected", not cs.validate_key("CSVSPLIT-00000001"))
    check("wrong prefix rejected", not cs.validate_key("AMAZONQA-00000000"))
    check("short key rejected", not cs.validate_key("CSVSPLIT-0000000"))
    check("lowercase accepted", cs.validate_key("csvsplit-00000000"))
    check("non-hex rejected", not cs.validate_key("CSVSPLIT-0000000G"))

    # ------------------------------------------------------ encoding
    print("encoding")
    text, enc, bom = cs.decode_bytes(b"a,b\n1,2\n")
    check("plain utf-8", enc == "utf-8" and not bom and text == "a,b\n1,2\n")
    text, enc, bom = cs.decode_bytes(b"\xef\xbb\xbfa,b\n1,2\n")
    check("BOM detected + stripped",
          enc == "utf-8-sig" and bom and text == "a,b\n1,2\n")
    text, enc, bom = cs.decode_bytes("café,naïve\n".encode("cp1252"))
    check("cp1252 fallback", enc == "windows-1252" and "café" in text)
    try:
        cs.analyze_bytes(b"")
        check("empty file raises", False)
    except ValueError:
        check("empty file raises", True)
    try:
        cs.analyze_bytes(b"   \n  \n")
        check("whitespace-only file raises", False)
    except ValueError:
        check("whitespace-only file raises", True)

    # ------------------------------------------------------ mojibake
    print("mojibake")
    check("mojibake repaired",
          cs.repair_mojibake("CÃ  phÃª") == "Cà phê")
    check("double-encoded word",
          cs.repair_mojibake("sÃ¡ch") == "sách")
    check("clean text untouched",
          cs.repair_mojibake("Áo thun trắng") == "Áo thun trắng")
    check("cp1252 café untouched",
          cs.repair_mojibake("café") == "café")
    check("french Âge untouched",
          cs.repair_mojibake("Âge") == "Âge")
    check("no markers untouched",
          cs.repair_mojibake("plain text 123") == "plain text 123")

    # ------------------------------------------------------ delimiter
    print("delimiter")
    check("comma detected",
          cs.detect_delimiter("a,b,c\n1,2,3\n") == ",")
    check("semicolon detected",
          cs.detect_delimiter("a;b;c\n1;2;3\n") == ";")
    check("tab detected",
          cs.detect_delimiter("a\tb\tc\n1\t2\t3\n") == "\t")
    check("pipe detected",
          cs.detect_delimiter("a|b|c\n1|2|3\n") == "|")
    check("single column falls back to comma",
          cs.detect_delimiter("Title\nWidget\n") == ",")
    tsv = "Title\tPrice\nWidget\t9.99\n"
    check("TSV parses",
          cs.parse_text(tsv, "\t") == [["Title", "Price"],
                                       ["Widget", "9.99"]])
    quoted = 'Title,Note\n"Widget, deluxe","says ""hi"""\n'
    check("quoted commas + quotes parse",
          cs.parse_text(quoted, ",") == [["Title", "Note"],
                                         ["Widget, deluxe", 'says "hi"']])

    # -------------------------------------------------- header utils
    print("headers")
    check("case-insensitive column find",
          cs.find_column(["Handle", "TITLE", "Price"], "title") == 1)
    check("missing column is None",
          cs.find_column(["A", "B"], "SKU") is None)
    check("SKU auto-detect",
          cs.find_sku_column(["Handle", "SKU", "Price"]) == 1)
    check("variant SKU auto-detect",
          cs.find_sku_column(["Handle", "Variant SKU"]) == 1)
    check("no SKU column is None",
          cs.find_sku_column(["Handle", "Title"]) is None)
    check("explicit key column wins",
          cs.find_sku_column(["Handle", "Code"], "Code") == 1)

    # -------------------------------------------------------- cleaning
    print("cleaning")
    rows = [["Handle", " Title ", "Price"],
            [" a ", "  Widget   deluxe ", " 9.99 "],
            ["b", "Gadget", "5.00"]]
    cleaned, stats = cs.clean_rows(rows)
    check("header stripped",
          cleaned[0] == ["Handle", "Title", "Price"])
    check("cells stripped + collapsed",
          cleaned[1] == ["a", "Widget deluxe", "9.99"])

    rows = [["A", "B"], ["", ""], ["1", "2"], ["", ""], ["3", "4"]]
    cleaned, stats = cs.clean_rows(rows)
    check("empty rows dropped",
          len(cleaned) == 3 and stats["empty_rows_removed"] == 2,
          str(cleaned))

    rows = [["A", "B", ""], ["1", "2", ""], ["3", "4", ""]]
    cleaned, stats = cs.clean_rows(rows)
    check("empty column dropped",
          cleaned[0] == ["A", "B"] and stats["empty_cols_removed"] == 1,
          str(cleaned))
    rows = [["A", "B"], ["1", "", ], ["3", "", ]]
    cleaned, stats = cs.clean_rows(rows)
    check("named empty column kept",
          cleaned[0] == ["A", "B"] and stats["empty_cols_removed"] == 0)

    rows = [["SKU", "Title"], ["S-1", "One"], ["S-1", "One dup"],
            ["S-2", "Two"], ["", "No SKU"], ["", "No SKU 2"]]
    cleaned, stats = cs.clean_rows(rows)
    check("dedupe by SKU keeps first",
          len(cleaned) == 5 and cleaned[1][1] == "One"
          and stats["duplicates_removed"] == 1, str(cleaned))
    check("empty-SKU rows never deduped",
          sum(1 for r in cleaned[1:] if r[0] == "") == 2)
    rows = [["A", "B"], ["1", "2"], ["1", "2"], ["3", "4"]]
    cleaned, stats = cs.clean_rows(rows, key_column=None)
    check("whole-row dedupe without SKU column",
          len(cleaned) == 3 and stats["duplicates_removed"] == 1)
    cleaned, stats = cs.clean_rows(rows, dedupe=False)
    check("dedupe off keeps duplicates", len(cleaned) == 4)

    rows = [["A", "B", "C"], ["1", "2"], ["3", "4", "5", "6"]]
    cleaned, stats = cs.clean_rows(rows)
    check("short row padded",
          cleaned[1] == ["1", "2", ""] and stats["short_rows_padded"] == 1)
    check("long row trimmed",
          cleaned[2] == ["3", "4", "5"] and stats["long_rows_trimmed"] == 1)

    rows = [["SKU", "Title"], ["S-1", "CÃ  phÃª"], ["S-2", "cafÃ©"]]
    cleaned, stats = cs.clean_rows(rows)
    check("mojibake fixed in clean",
          cleaned[1][1] == "Cà phê" and cleaned[2][1] == "café"
          and stats["mojibake_fixed"] == 2, str(cleaned))

    rows = [["Title", "Title", ""], ["a", "b", "c"]]
    cleaned, stats = cs.clean_rows(rows)
    check("duplicate header renamed",
          cleaned[0][1] == "Title_2", str(cleaned[0]))
    check("empty header renamed Column_N",
          cleaned[0][2] == "Column_3", str(cleaned[0]))

    rows = [["SKU", "Title"], ["S-1", "One"], ["S-1", "One"]]
    once, _ = cs.clean_rows(rows)
    twice, _ = cs.clean_rows(once)
    check("clean is idempotent", once == twice)

    rows = [["SKU", "Price", "Description"],
            ["S-1", "12.99", "A  nice   widget,  red"]]
    cleaned, _ = cs.clean_rows(rows)
    check("cell content preserved apart from whitespace",
          cleaned[1][1] == "12.99"
          and cleaned[1][2] == "A nice widget, red", str(cleaned[1]))

    # --------------------------------------------------------- checks
    print("checks — good sample (Shopify preset)")
    good = cs.analyze_bytes(read_bytes("sample_good.csv"), "Shopify", True)
    check("good: 8 rows in", good["rows_in"] == 8, str(good["rows_in"]))
    check("good: utf-8, comma",
          good["encoding"] == "utf-8" and good["delimiter"] == ",")
    for code in cs.ALL_CHECKS:
        check(f"good: {code} PASS", status(good, code) == "PASS",
              str(status(good, code)))

    print("checks — bad sample (Generic preset, Free)")
    bad = cs.analyze_bytes(read_bytes("sample_bad.csv"), "Generic", False)
    check("bad: 320 rows in", bad["rows_in"] == 320, str(bad["rows_in"]))
    check("bad: BOM encoding", bad["encoding"] == "utf-8-sig")
    check("bad: C01 WARN", status(bad, "C01") == "WARN")
    check("bad: C02 WARN", status(bad, "C02") == "WARN")
    check("bad: C03 FAIL", status(bad, "C03") == "FAIL")
    check("bad: C04 PASS (Generic has no required columns)",
          status(bad, "C04") == "PASS")
    check("bad: C05 WARN", status(bad, "C05") == "WARN")
    check("bad: C06 WARN", status(bad, "C06") == "WARN")
    check("bad: C07 WARN", status(bad, "C07") == "WARN")
    check("bad: C08 WARN (1 empty header cell)",
          status(bad, "C08") == "WARN")
    check("bad: C09 WARN (320 > 250)", status(bad, "C09") == "WARN")
    check("bad: C10 PASS (no required columns in Generic)",
          status(bad, "C10") == "PASS")
    check("bad: C11 FAIL", status(bad, "C11") == "FAIL")
    check("bad: C12 PASS (comma)", status(bad, "C12") == "PASS")

    print("checks — bad sample (Shopify preset, Pro)")
    bad_shop = cs.analyze_bytes(read_bytes("sample_bad.csv"),
                                "Shopify", True)
    check("bad/shopify: C04 FAIL (Vendor missing)",
          status(bad_shop, "C04") == "FAIL")
    check("bad/shopify: C10 WARN (empty Title cell)",
          status(bad_shop, "C10") == "WARN")
    check("bad/shopify: C09 PASS (320 <= 1000)",
          status(bad_shop, "C09") == "PASS")

    print("checks — targeted")
    rep = cs.analyze_bytes(
        "Title,Price\nWidget,9.99\n".encode(), "Etsy", True)
    check("etsy: missing quantity FAIL",
          status(rep, "C04") == "FAIL")
    rep = cs.analyze_bytes(
        "title,price,quantity\nWidget,9.99,5\n".encode(), "Etsy", True)
    check("etsy: lowercase headers match",
          status(rep, "C04") == "PASS")
    rep = cs.analyze_bytes(
        "SKU,Title,Price\nS-1,Widget,9.99\n".encode(), "Amazon", True)
    check("amazon: required columns PASS",
          status(rep, "C04") == "PASS")
    rep = cs.analyze_bytes(
        "A;B\n1;2\n".encode(), "Generic", True)
    check("semicolon: C12 INFO",
          status(rep, "C12") == "INFO" and rep["delimiter"] == ";")

    # --------------------------------------------------------- splitting
    print("splitting")
    rows = [["H"]] + [["r%d" % i] for i in range(5)]
    paths = cs.split_rows(rows, 2, TMP, "t5")
    check("5 rows / 2 -> 3 chunks", len(paths) == 3, str(paths))
    with open(paths[0], encoding="utf-8") as fh:
        check("chunk 1 has header + 2 rows",
              fh.read().splitlines() == ["H", "r0", "r1"])
    with open(paths[2], encoding="utf-8") as fh:
        check("chunk 3 has header + 1 row",
              fh.read().splitlines() == ["H", "r4"])
    check("0 data rows -> no files",
          cs.split_rows([["H"]], 10, TMP, "t0") == [])
    # Round-trip: reassembled chunks equal the cleaned data.
    rows = [["SKU", "Title"]] + [["S-%d" % i, "Item %d" % i]
                                  for i in range(7)]
    paths = cs.split_rows(rows, 3, TMP, "rt")
    back = []
    for p in paths:
        with open(p, encoding="utf-8", newline="") as fh:
            part = list(__import__("csv").reader(fh))
        back.extend(part[1:])
    check("round-trip reassembly",
          back == rows[1:], "%d vs %d" % (len(back), len(rows) - 1))

    # -------------------------------------------------- full pipeline
    print("pipeline")
    result, err = cs.process_bytes(read_bytes("sample_bad.csv"),
                                   "Generic", False,
                                   out_dir=os.path.join(TMP, "free"),
                                   base_name="bad")
    check("free pipeline: no error", err is None, str(err))
    check("free pipeline: 320 in, 319 out (1 empty row dropped, "
          "no dedupe in Free)",
          result["rows_in"] == 320 and result["rows_out"] == 319,
          "%s/%s" % (result["rows_in"], result["rows_out"]))
    check("free pipeline: no dedupe (dupes stay for Pro)",
          result["stats"]["duplicates_removed"] == 0,
          str(result["stats"]))
    check("free pipeline: 2 chunks written",
          len(result["chunks"]) == 2, str(result["chunks"]))
    check("free pipeline: C03 FAIL remains (no dedupe in Free)",
          status(result, "C03") == "FAIL",
          str(status(result, "C03")))

    result, err = cs.process_bytes(read_bytes("sample_bad.csv"),
                                   "Shopify", True, chunk_size=250,
                                   out_dir=os.path.join(TMP, "pro"),
                                   base_name="bad")
    check("pro pipeline: no error", err is None, str(err))
    check("pro pipeline: 317 out",
          result["rows_out"] == 317, str(result["rows_out"]))
    check("pro pipeline: 2 dupes removed",
          result["stats"]["duplicates_removed"] == 2,
          str(result["stats"]))
    check("pro pipeline: 1 empty row removed",
          result["stats"]["empty_rows_removed"] == 1)
    check("pro pipeline: 1 empty column removed",
          result["stats"]["empty_cols_removed"] == 1)
    check("pro pipeline: 1 mojibake cell fixed",
          result["stats"]["mojibake_fixed"] == 1,
          str(result["stats"]))
    check("pro pipeline: 2 chunks written",
          len(result["chunks"]) == 2, str(result["chunks"]))
    check("pro pipeline: C03 PASS after clean",
          status(result, "C03") == "PASS")
    check("pro pipeline: C08 PASS after clean (empty column dropped)",
          status(result, "C08") == "PASS")
    check("pro pipeline: C04 FAIL remains (Vendor missing)",
          status(result, "C04") == "FAIL")
    check("pro pipeline: C10 WARN remains (empty Title)",
          status(result, "C10") == "WARN")
    check("pro pipeline: C09 PASS (split done)",
          status(result, "C09") == "PASS")
    c09 = [r for r in result["checks"] if r["code"] == "C09"][0]
    check("pro pipeline: C09 names the real chunk size (250)",
          "250 rows" in c09["messages"][0], str(c09["messages"]))
    check("pro pipeline: report renders",
          "Rows in: 320" in cs.render_report(result)
          and "Chunk files written: 2" in cs.render_report(result))

    # Free limits
    big = ("H1,H2\n" + "a,b\n" * 501).encode()
    result, err = cs.process_bytes(big, "Generic", False)
    check("free: 501 rows blocked",
          result is None and err is not None and "500" in err, str(err))
    result, err = cs.process_bytes(big, "Generic", True)
    check("pro: 501 rows allowed",
          err is None and result["rows_in"] == 501, str(err))
    small = b"H1,H2\n1,2\n"
    result, err = cs.process_bytes(small, "Shopify", False)
    check("free: Shopify preset blocked",
          result is None and "Pro-only" in (err or ""), str(err))
    result, err = cs.process_bytes(small, "Generic", False)
    check("free: Generic preset allowed", err is None, str(err))

    # Chunk files are UTF-8 without BOM and re-parse cleanly.
    result, err = cs.process_bytes(read_bytes("sample_good.csv"),
                                   "Shopify", True,
                                   out_dir=os.path.join(TMP, "good"),
                                   base_name="good")
    with open(result["chunks"][0], "rb") as fh:
        raw = fh.read()
    check("chunk file is UTF-8, no BOM",
          not raw.startswith(b"\xef\xbb\xbf")
          and raw.decode("utf-8").startswith("Handle,Title"))
    reparsed = cs.analyze_bytes(raw, "Shopify", True)
    check("chunk re-parses all-PASS",
          all(r["status"] == "PASS" for r in reparsed["checks"]))

    print(f"\n{PASSED} passed, {FAILED} failed.")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
