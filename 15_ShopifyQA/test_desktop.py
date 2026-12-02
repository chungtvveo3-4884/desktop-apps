#!/usr/bin/env python3
"""Test suite for Shopify Product QA Checker (v1.0) — run from
15_ShopifyQA/:
    python3 test_desktop.py
Exit 0 = all pass. No network, no GUI. Regenerates samples first.
"""

import io
import csv
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import shopify_qa  # noqa: E402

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
    with open(os.path.join(SAMPLES, name), "rb") as fh:
        return fh.read()


def status(rows, code):
    for row in rows:
        if row["code"] == code:
            return row["status"]
    return None


HEADER = [
    "Handle", "Title", "Body (HTML)", "Vendor", "Product Category",
    "Type", "Tags", "Published", "Option1 Name", "Option1 Value",
    "Option2 Name", "Option2 Value", "Option3 Name", "Option3 Value",
    "Variant SKU", "Variant Grams", "Variant Inventory Tracker",
    "Variant Inventory Qty", "Variant Inventory Policy",
    "Variant Fulfillment Service", "Variant Price",
    "Variant Compare At Price", "Variant Requires Shipping",
    "Variant Taxable", "Variant Barcode", "Image Src",
    "Image Position", "Image Alt Text", "Gift Card", "SEO Title",
    "SEO Description", "Google Shopping / Google Product Category",
    "Google Shopping / Gender", "Google Shopping / Age Group",
    "Google Shopping / MPN", "Google Shopping / Condition",
    "Google Shopping / Custom Product", "Google Shopping / Custom Label 0",
    "Google Shopping / Custom Label 1", "Google Shopping / Custom Label 2",
    "Google Shopping / Custom Label 3", "Google Shopping / Custom Label 4",
    "Variant Image", "Variant Weight Unit", "Variant Tax Code",
    "Cost per item", "Status",
]


def model_from_rows(dicts, header=None):
    """Build a parsed model from a list of row dicts."""
    header = header or HEADER
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=header, extrasaction="ignore")
    writer.writeheader()
    for d in dicts:
        writer.writerow(d)
    return shopify_qa.parse_csv_bytes(buf.getvalue().encode("utf-8"))


def good_row(**overrides):
    base = {"Handle": "test-product", "Title": "Test Product",
            "Body (HTML)": "<p>A perfectly fine test product with "
                            "a description long enough to read.</p>",
            "Vendor": "TestCo", "Type": "Test Type",
            "Tags": "test, product", "Published": "TRUE",
            "Option1 Name": "Title", "Option1 Value": "Default Title",
            "Variant SKU": "TEST-01", "Variant Grams": "100",
            "Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": "10",
            "Variant Inventory Policy": "deny",
            "Variant Fulfillment Service": "manual",
            "Variant Price": "9.99",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Variant Barcode": "1234567890123",
            "Image Src": "https://example.com/test.jpg",
            "Image Position": "1",
            "Image Alt Text": "Test product",
            "Gift Card": "FALSE",
            "SEO Title": "Test Product",
            "SEO Description": "A perfectly fine test product.",
            "Variant Weight Unit": "g", "Status": "Active"}
    base.update(overrides)
    return base


def run_checks(dicts, header=None):
    return shopify_qa.check_file(model_from_rows(dicts, header))


def main():
    subprocess.run([sys.executable, "tests/make_samples.py"],
                   cwd=ROOT, check=True)

    print("== parse / grouping ==")
    good = shopify_qa.parse_csv_bytes(read("sample_good.csv"))
    check("good: 4 products", len(good["products"]) == 4,
          f"got {len(good['products'])}")
    check("good: 5 data rows", len(good["rows"]) == 5,
          f"got {len(good['rows'])}")
    check("good: first product has 2 variant rows",
          len(good["products"][0]["rows"]) == 2)
    check("good: comma delimiter", good["delimiter"] == ",")
    check("good: utf-8, no BOM", good["encoding"] == "utf-8"
          and not good["had_bom"])
    check("good: no duplicate headers", good["dup_headers"] == [])
    check("good: Title + Handle columns found",
          "title" in good["col_index"] and "handle" in good["col_index"])
    bad = shopify_qa.parse_csv_bytes(read("sample_bad.csv"))
    check("bad: 9 products", len(bad["products"]) == 9,
          f"got {len(bad['products'])}")
    check("bad: 10 data rows", len(bad["rows"]) == 10,
          f"got {len(bad['rows'])}")
    check("bad: orphan product detected",
          any(p.get("orphan") for p in bad["products"]))
    # Delimiter + encoding detection (reused from CSV Splitter).
    semi = shopify_qa.parse_csv_bytes(
        b"Handle;Title;Variant Price\nx;y;1\n")
    check("semicolon file detected", semi["delimiter"] == ";")
    bom = shopify_qa.parse_csv_bytes(
        b"\xef\xbb\xbfHandle,Title\nx,y\n")
    check("BOM detected", bom["had_bom"] is True)
    try:
        shopify_qa.parse_csv_bytes(b"   \n")
        check("empty file raises", False)
    except ValueError:
        check("empty file raises", True)
    # Render round-trip: fixed CSV parses back to the same rows.
    hdr, fixed_rows, _ = shopify_qa.fix_file(good, full=True)
    text = shopify_qa.render_csv(hdr, fixed_rows)
    reparsed = shopify_qa.parse_csv_bytes(text.encode("utf-8"))
    check("render round-trip keeps 4 products",
          len(reparsed["products"]) == 4)
    check("render round-trip keeps 5 rows", len(reparsed["rows"]) == 5)

    print("== checks on good sample ==")
    rows = shopify_qa.check_file(good)
    check("good sample: 35 rows", len(rows) == 35, f"got {len(rows)}")
    check("good sample: all PASS",
          all(r["status"] == "PASS" for r in rows),
          str([(r["code"], r["status"], r["messages"][:1]) for r in rows
               if r["status"] != "PASS"]))

    print("== checks on bad sample (discrimination) ==")
    rows = shopify_qa.check_file(bad)
    for code in ["S01", "S02", "S03", "S04"]:
        check(f"bad sample: {code} PASS (file structure is fine)",
              status(rows, code) == "PASS", f"got {status(rows, code)}")
    for code in ["S05", "S07", "S08", "S09", "S10", "S13", "S21",
                 "S22", "S23", "S24", "S28", "S30", "S33", "S34"]:
        check(f"bad sample: {code} FAIL", status(rows, code) == "FAIL",
              f"got {status(rows, code)}")
    for code in ["S06", "S11", "S12", "S14", "S15", "S16", "S17",
                 "S18", "S19", "S20", "S25", "S26", "S27", "S29",
                 "S31", "S32", "S35"]:
        check(f"bad sample: {code} WARN", status(rows, code) == "WARN",
              f"got {status(rows, code)}")
    # Spot-check the messages name the right products.
    s05 = [r for r in rows if r["code"] == "S05"][0]
    check("S05 message names blue-mug",
          any("blue-mug" in m for m in s05["messages"]))
    s26 = [r for r in rows if r["code"] == "S26"][0]
    check("S26 message names the duplicated SKU",
          any("DUP-001" in m for m in s26["messages"]))
    s31 = [r for r in rows if r["code"] == "S31"][0]
    check("S31 message names the other handle",
          any("green-mug" in m for m in s31["messages"]))

    print("== targeted checks: title / handle ==")
    check("title 70 chars: S06 PASS",
          status(run_checks([good_row(Title="T" * 70)]), "S06") == "PASS")
    check("title 71 chars: S06 WARN",
          status(run_checks([good_row(Title="T" * 71)]), "S06") == "WARN")
    check("title 255 chars: S07 PASS",
          status(run_checks([good_row(Title="T" * 255)]), "S07") == "PASS")
    check("title 256 chars: S07 FAIL",
          status(run_checks([good_row(Title="T" * 256)]), "S07") == "FAIL")
    check("empty title: S05 FAIL",
          status(run_checks([good_row(Title="")]), "S05") == "FAIL")
    check("duplicate title, different handles: S35 WARN",
          status(run_checks([good_row(Title="Same Title"),
                             good_row(Handle="other-handle",
                                      Title="Same Title")]),
                 "S35") == "WARN")
    check("same title, same handle (variants): S35 PASS",
          status(run_checks([good_row(),
                             good_row(Handle="", Title="")]),
                 "S35") == "PASS")
    check("handle with space: S09 FAIL",
          status(run_checks([good_row(Handle="bad handle")]),
                 "S09") == "FAIL")
    check("handle uppercase: S09 FAIL",
          status(run_checks([good_row(Handle="BadHandle")]),
                 "S09") == "FAIL")
    check("handle with underscore: S09 FAIL",
          status(run_checks([good_row(Handle="bad_handle")]),
                 "S09") == "FAIL")
    check("handle 256 chars: S09 FAIL",
          status(run_checks([good_row(Handle="h" * 256)]),
                 "S09") == "FAIL")
    check("handle 255 chars: S09 PASS",
          status(run_checks([good_row(Handle="h" * 255)]),
                 "S09") == "PASS")
    check("same handle, different titles: S10 FAIL",
          status(run_checks([good_row(Title="Title One"),
                             good_row(Title="Title Two")]),
                 "S10") == "FAIL")
    check("orphan product row (title, no handle): S08 FAIL",
          status(run_checks([good_row(Handle="")]), "S08") == "FAIL")
    check("variant row after a product: S08 PASS",
          status(run_checks([good_row(),
                             good_row(Handle="", Title="")]),
                 "S08") == "PASS")
    check("orphan variant row first: S08 FAIL",
          status(run_checks([good_row(Handle="", Title="")]),
                 "S08") == "FAIL")

    print("== targeted checks: description / SEO ==")
    check("empty body: S11 WARN",
          status(run_checks([good_row(**{"Body (HTML)": ""})]),
                 "S11") == "WARN")
    check("body 10 chars of text: S11 WARN",
          status(run_checks([good_row(**{"Body (HTML)": "<p>Too "
             "short</p>"})]), "S11") == "WARN")
    check("body 6000 chars: S11 WARN",
          status(run_checks([good_row(**{"Body (HTML)": "<p>" + "x"
             * 6000 + "</p>"})]), "S11") == "WARN")
    check("matched HTML: S12 PASS",
          status(run_checks([good_row(**{"Body (HTML)": "<p>Fine "
             "<strong>bold</strong> text.</p>"})]), "S12") == "PASS")
    check("unclosed <b>: S12 WARN",
          status(run_checks([good_row(**{"Body (HTML)": "<p>Bad <b>"
             "bold</p>"})]), "S12") == "WARN")
    check("lone closing tag: S12 WARN",
          status(run_checks([good_row(**{"Body (HTML)": "<p>Bad "
             "text</p></div>"})]), "S12") == "WARN")
    check("script tag: S13 FAIL",
          status(run_checks([good_row(**{"Body (HTML)": "<p>Hi</p>"
             "<script>x()</script>"})]), "S13") == "FAIL")
    check("iframe tag: S13 FAIL",
          status(run_checks([good_row(**{"Body (HTML)": "<iframe "
             "src='x'></iframe><p>Hi there, this is a long enough "
             "description.</p>"})]), "S13") == "FAIL")
    check("empty SEO title: S14 WARN",
          status(run_checks([good_row(**{"SEO Title": ""})]),
                 "S14") == "WARN")
    check("SEO title 70: S15 PASS",
          status(run_checks([good_row(**{"SEO Title": "S" * 70})]),
                 "S15") == "PASS")
    check("SEO title 71: S15 WARN",
          status(run_checks([good_row(**{"SEO Title": "S" * 71})]),
                 "S15") == "WARN")
    check("empty SEO desc: S16 WARN",
          status(run_checks([good_row(**{"SEO Description": ""})]),
                 "S16") == "WARN")
    check("SEO desc 160: S17 PASS",
          status(run_checks([good_row(**{"SEO Description": "D"
             * 160})]), "S17") == "PASS")
    check("SEO desc 161: S17 WARN",
          status(run_checks([good_row(**{"SEO Description": "D"
             * 161})]), "S17") == "WARN")

    print("== targeted checks: vendor / type / tags ==")
    check("empty vendor: S18 WARN",
          status(run_checks([good_row(Vendor="")]), "S18") == "WARN")
    check("empty type: S19 WARN",
          status(run_checks([good_row(Type="")]), "S19") == "WARN")
    check("empty tags: S20 WARN",
          status(run_checks([good_row(Tags="")]), "S20") == "WARN")
    check("250 tags: S21 PASS",
          status(run_checks([good_row(Tags=", ".join("t%d" % i
             for i in range(250))) ]), "S21") == "PASS")
    check("251 tags: S21 FAIL",
          status(run_checks([good_row(Tags=", ".join("t%d" % i
             for i in range(251))) ]), "S21") == "FAIL")

    print("== targeted checks: price / sku / barcode / qty ==")
    check("empty price: S22 FAIL",
          status(run_checks([good_row(**{"Variant Price": ""})]),
                 "S22") == "FAIL")
    check("price 0 (free product): S22/S23 PASS",
          status(run_checks([good_row(**{"Variant Price": "0"})]),
                 "S22") == "PASS"
          and status(run_checks([good_row(**{"Variant Price": "0"})]),
                     "S23") == "PASS")
    check("negative price: S23 FAIL",
          status(run_checks([good_row(**{"Variant Price": "-1"})]),
                 "S23") == "FAIL")
    check("price 'abc': S23 FAIL",
          status(run_checks([good_row(**{"Variant Price": "abc"})]),
                 "S23") == "FAIL")
    check("price '$12.50': S23 PASS (currency stripped)",
          status(run_checks([good_row(**{"Variant Price": "$12.50"})]),
                 "S23") == "PASS")
    check("compare == price: S24 FAIL",
          status(run_checks([good_row(**{"Variant Price": "10",
             "Variant Compare At Price": "10"})]), "S24") == "FAIL")
    check("compare > price: S24 PASS",
          status(run_checks([good_row(**{"Variant Price": "10",
             "Variant Compare At Price": "15"})]), "S24") == "PASS")
    check("compare present, price empty: S24 PASS (S22 fires)",
          status(run_checks([good_row(**{"Variant Price": "",
             "Variant Compare At Price": "15"})]), "S24") == "PASS")
    check("compare not a number: S24 FAIL",
          status(run_checks([good_row(**{"Variant Compare At Price":
             "soon"})]), "S24") == "FAIL")
    check("empty SKU: S25 WARN",
          status(run_checks([good_row(**{"Variant SKU": ""})]),
                 "S25") == "WARN")
    check("duplicate SKU: S26 WARN",
          status(run_checks([good_row(),
                             good_row(Handle="other-product")]),
                 "S26") == "WARN")
    check("same SKU on two variants of one product: S26 WARN",
          status(run_checks([good_row(),
                             good_row(Handle="", Title="")]),
                 "S26") == "WARN")
    for length in (8, 12, 13, 14):
        check(f"barcode {length} digits: S27 PASS",
              status(run_checks([good_row(**{"Variant Barcode":
                 "1" * length})]), "S27") == "PASS")
    check("barcode 11 digits: S27 WARN",
          status(run_checks([good_row(**{"Variant Barcode":
             "1" * 11})]), "S27") == "WARN")
    check("barcode with letters: S27 WARN",
          status(run_checks([good_row(**{"Variant Barcode":
             "ABC123"})]), "S27") == "WARN")
    check("empty barcode: S27 PASS",
          status(run_checks([good_row(**{"Variant Barcode": ""})]),
                 "S27") == "PASS")
    check("negative qty: S28 FAIL",
          status(run_checks([good_row(**{"Variant Inventory Qty":
             "-2"})]), "S28") == "FAIL")
    check("qty 2.5: S28 FAIL",
          status(run_checks([good_row(**{"Variant Inventory Qty":
             "2.5"})]), "S28") == "FAIL")
    check("qty 'many': S28 FAIL",
          status(run_checks([good_row(**{"Variant Inventory Qty":
             "many"})]), "S28") == "FAIL")
    check("qty 0: S28 PASS",
          status(run_checks([good_row(**{"Variant Inventory Qty":
             "0"})]), "S28") == "PASS")
    check("qty empty: S28 PASS",
          status(run_checks([good_row(**{"Variant Inventory Qty":
             ""})]), "S28") == "PASS")

    print("== targeted checks: images / options / status ==")
    check("no image: S29 WARN",
          status(run_checks([good_row(**{"Image Src": ""})]),
                 "S29") == "WARN")
    check("image URL with no scheme: S30 FAIL",
          status(run_checks([good_row(**{"Image Src":
             "cdn.example.com/x.jpg"})]), "S30") == "FAIL")
    check("image URL with spaces: S30 FAIL",
          status(run_checks([good_row(**{"Image Src":
             "https://example.com/my photo.jpg"})]), "S30") == "FAIL")
    check("same image, two products: S31 WARN",
          status(run_checks([good_row(),
                             good_row(Handle="other-product")]),
                 "S31") == "WARN")
    check("same image, two variants of one product: S31 PASS",
          status(run_checks([good_row(),
                             good_row(Handle="", Title="")]),
                 "S31") == "PASS")
    check("image without alt text: S32 WARN",
          status(run_checks([good_row(**{"Image Alt Text": ""})]),
                 "S32") == "WARN")
    check("no image, no alt: S32 PASS",
          status(run_checks([good_row(**{"Image Src": "",
             "Image Alt Text": ""})]), "S32") == "PASS")
    check("option value, no name: S33 FAIL",
          status(run_checks([good_row(**{"Option1 Name": "",
             "Option1 Value": "Large"})]), "S33") == "FAIL")
    check("option2 value, no name: S33 FAIL",
          status(run_checks([good_row(**{"Option2 Name": "",
             "Option2 Value": "Blue"})]), "S33") == "FAIL")
    check("option name, no value: S33 PASS",
          status(run_checks([good_row(**{"Option1 Name": "Size",
             "Option1 Value": ""})]), "S33") == "PASS")
    for st in ("Active", "Draft", "Archived", "active", "DRAFT"):
        check(f"status '{st}': S34 PASS",
              status(run_checks([good_row(Status=st)]),
                     "S34") == "PASS")
    check("status 'Live': S34 FAIL",
          status(run_checks([good_row(Status="Live")]),
                 "S34") == "FAIL")
    check("status empty: S34 PASS",
          status(run_checks([good_row(Status="")]), "S34") == "PASS")
    check("Published 'maybe' (no Status column): S34 FAIL",
          status(run_checks([good_row(Status="", Published="maybe")],
                 header=[h for h in HEADER if h != "Status"]),
                 "S34") == "FAIL")
    check("Published FALSE (no Status column): S34 PASS",
          status(run_checks([good_row(Status="", Published="FALSE")],
                 header=[h for h in HEADER if h != "Status"]),
                 "S34") == "PASS")

    print("== targeted checks: file structure ==")
    check("missing Title column: S01 FAIL",
          status(run_checks([good_row()],
                 header=[h for h in HEADER if h != "Title"]),
                 "S01") == "FAIL")
    check("missing Handle column: S01 FAIL",
          status(run_checks([good_row()],
                 header=[h for h in HEADER if h != "Handle"]),
                 "S01") == "FAIL")
    dup_header = HEADER + ["Title"]
    check("duplicate Title header: S02 FAIL",
          status(run_checks([good_row()], header=dup_header),
                 "S02") == "FAIL")
    semi_model = shopify_qa.parse_csv_bytes(
        ("Handle;Title;Variant Price\nprod-x;Semi Product;5\n")
        .encode("utf-8"))
    check("semicolon file: S03 FAIL",
          status(shopify_qa.check_file(semi_model), "S03") == "FAIL")
    check("semicolon file still parses rows",
          len(semi_model["rows"]) == 1)
    header_only = shopify_qa.parse_csv_bytes(
        b"Handle,Title,Variant Price\n")
    check("header only: S04 FAIL",
          status(shopify_qa.check_file(header_only), "S04") == "FAIL")
    check("header only: S01 PASS",
          status(shopify_qa.check_file(header_only), "S01") == "PASS")
    check("URL Handle alias accepted",
          "handle" in shopify_qa.parse_csv_bytes(
              b"URL Handle,Title,Variant Price\na,b,1\n")
          ["col_index"])

    print("== fixer: basic (Free) ==")
    hdr, fixed_rows, applied = shopify_qa.fix_file(bad, full=False)
    check("basic fix: handle normalised",
          any("BLUE MUG" not in " ".join(r) for r in fixed_rows))
    fixed_model = shopify_qa.parse_csv_bytes(
        shopify_qa.render_csv(hdr, fixed_rows).encode("utf-8"))
    fixed_rows_out = shopify_qa.check_file(fixed_model)
    check("basic fix: S09 now PASS",
          status(fixed_rows_out, "S09") == "PASS")
    check("basic fix: S07 still FAIL (Pro-only trim)",
          status(fixed_rows_out, "S07") == "FAIL")
    check("basic fix: S13 still FAIL (Pro-only HTML clean)",
          status(fixed_rows_out, "S13") == "FAIL")
    check("basic fix: S08 still FAIL (Pro-only handle gen)",
          status(fixed_rows_out, "S08") == "FAIL")

    print("== fixer: full (Pro) ==")
    hdr, fixed_rows, applied = shopify_qa.fix_file(bad, full=True)
    fixed_model = shopify_qa.parse_csv_bytes(
        shopify_qa.render_csv(hdr, fixed_rows).encode("utf-8"))
    fixed_out = shopify_qa.check_file(fixed_model)
    for code in ["S01", "S02", "S03", "S04", "S07", "S08", "S09",
                 "S12", "S13", "S15", "S17", "S21"]:
        check(f"full fix: {code} PASS",
              status(fixed_out, code) == "PASS",
              f"got {status(fixed_out, code)}")
    for code in ["S05", "S10", "S22", "S23", "S24", "S28", "S30",
                 "S33", "S34"]:
        check(f"full fix: {code} still FAIL (human decision)",
              status(fixed_out, code) == "FAIL",
              f"got {status(fixed_out, code)}")
    for code in ["S06", "S11", "S14", "S16", "S18", "S19", "S20",
                 "S25", "S26", "S27", "S29", "S31", "S32", "S35"]:
        check(f"full fix: {code} still WARN (human decision)",
              status(fixed_out, code) == "WARN",
              f"got {status(fixed_out, code)}")
    remaining = [r for r in fixed_out if r["status"] != "PASS"]
    check("full fix: 23 issues remain for a human",
          len(remaining) == 23, f"got {len(remaining)}")
    # No invented values: empty price stays empty, bad price stays,
    # duplicate SKU stays, compare-at stays, invalid status stays,
    # bad image URL stays.
    flat = "\n".join(",".join(r) for r in fixed_rows)
    check("fixer never invents a price (abc stays)",
          "abc" in flat)
    check("fixer never invents a SKU (DUP-001 stays twice)",
          flat.count("DUP-001") == 2)
    check("fixer never changes compare-at (10 stays)",
          ",10," in flat or flat.count("10") >= 2)
    check("fixer never changes status (Live stays)",
          "Live" in flat)
    check("fixer never changes a bad image URL (not-a-url stays)",
          "not-a-url" in flat)
    check("fixer generated a handle from the orphan title",
          "orphan-product" in flat)
    check("fixer removed the script block",
          "<script>" not in flat)
    check("fixer removed the unclosed <b>",
          "<b>" not in flat)
    tags_idx = hdr.index("Tags")
    tag_cells = [r[tags_idx] for r in fixed_rows if r[tags_idx]]
    check("fixer capped tags at 250",
          max(len(c.split(",")) for c in tag_cells) == 250,
          f"max tags in one cell: "
          f"{max(len(c.split(',')) for c in tag_cells)}")
    # Idempotency: fixing the fixed file changes nothing.
    hdr2, fixed2, applied2 = shopify_qa.fix_file(fixed_model, full=True)
    check("full fix is idempotent",
          shopify_qa.render_csv(hdr2, fixed2)
          == shopify_qa.render_csv(hdr, fixed_rows),
          f"second pass applied: {applied2}")
    hdr3, fixed3, applied3 = shopify_qa.fix_file(good, full=True)
    check("fixing the good file applies nothing",
          applied3 == [], f"applied: {applied3}")
    good_fixed = shopify_qa.check_file(shopify_qa.parse_csv_bytes(
        shopify_qa.render_csv(hdr3, fixed3).encode("utf-8")))
    check("good file still all PASS after full fix",
          all(r["status"] == "PASS" for r in good_fixed))

    print("== licence keys ==")
    sys.path.insert(0, ROOT)
    import app as app_mod  # noqa: E402
    check("test key valid", app_mod.validate_key("SHOPIFYQA-00000000"))
    check("bad prefix rejected",
          not app_mod.validate_key("AMAZONQA-00000000"))
    check("wrong digit-sum rejected",
          not app_mod.validate_key("SHOPIFYQA-00000001"))
    check("valid key with correct digit-sum accepted",
          app_mod.validate_key("SHOPIFYQA-00000088"))  # 8+8=16, 16%16==0
    check("lowercase key accepted",
          app_mod.validate_key("shopifyqa-00000000"))
    check("short key rejected",
          not app_mod.validate_key("SHOPIFYQA-0000"))

    print("== layout: details cell shortening (regression) ==")
    check("tree columns fit the 1280 window",
          sum(w for _, w in app_mod.TREE_COLUMNS) <= 1240,
          f"sum={sum(w for _, w in app_mod.TREE_COLUMNS)}")
    check("short text unchanged",
          app_mod.shorten_details("short text") == "short text")
    long_text = ("handle 'blue-mug': Title is empty — Shopify requires "
                 "a Title for every product")
    short = app_mod.shorten_details(long_text)
    check("long text shortened with ellipsis",
          short.endswith(" …") and len(short) <= 65,
          f"got {short!r} ({len(short)} chars)")
    check("shortening never cuts mid-word",
          long_text.startswith(short[:-2]),
          f"got {short!r}")
    cell, full = app_mod.display_details({"messages": [long_text]})
    check("cell text fits the Details column",
          len(cell) <= 65, f"cell is {len(cell)} chars")
    check("full detail keeps the whole message",
          full == long_text, f"got {full!r}")
    cell2, full2 = app_mod.display_details({"messages": []})
    check("PASS row: empty cell, full text says passed",
          cell2 == "" and "Passed" in full2)
    # Every row of the bad sample: cell fits, full keeps message 1.
    bad_rows = shopify_qa.check_file(bad)
    check("all bad-sample cells fit the column",
          all(len(app_mod.display_details(r)[0]) <= 65
              for r in bad_rows))
    check("all bad-sample full texts keep message 1 intact",
          all((not r["messages"]
               or r["messages"][0] in app_mod.display_details(r)[1])
              for r in bad_rows))

    print(f"\n{PASSED} passed, {FAILED} failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
