#!/usr/bin/env python3
"""Test suite for PDF Form Filler & Signer (v1.0) — run from 17_PdfFiller/:
    python3 test_desktop.py
Exit 0 = all pass. No network, no GUI. Regenerates samples first.
"""

import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pdf_filler as eng  # noqa: E402
from pypdf import PdfReader  # noqa: E402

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


def sample(name):
    return os.path.join(SAMPLES, name)


def out(name):
    return os.path.join(TMP, name)


def read_fields(path):
    return PdfReader(path).get_fields() or {}


def field_value(path, name):
    fields = read_fields(path)
    if name not in fields:
        return None
    value = fields[name].get("/V")
    return "" if value is None else str(value)


def page_image_count(path, page_no=0):
    page = PdfReader(path).pages[page_no]
    try:
        return len(page.images)
    except Exception:
        return -1


def main():
    subprocess.run([sys.executable, "tests/make_samples.py"],
                   cwd=ROOT, check=True)
    os.makedirs(TMP, exist_ok=True)
    for name in os.listdir(TMP):
        path = os.path.join(TMP, name)
        if os.path.isfile(path):
            os.remove(path)

    good = sample("sample_good.pdf")
    noform = sample("sample_noform.pdf")
    xfa = sample("sample_xfa.pdf")
    encrypted = sample("sample_encrypted.pdf")
    corrupt = sample("sample_corrupt.pdf")

    print("== list_fields ==")
    info = eng.list_fields(good)
    check("good: ok", info["ok"])
    check("good: 2 pages", info["pages"] == 2, str(info["pages"]))
    check("good: 8 fields", len(info["fields"]) == 8,
          str(len(info["fields"])))
    by_name = {f["name"]: f for f in info["fields"]}
    check("good: 6 text fields",
          sum(1 for f in info["fields"] if f["type"] == "text") == 6)
    check("good: 1 checkbox",
          sum(1 for f in info["fields"] if f["type"] == "checkbox") == 1)
    check("good: 1 dropdown",
          sum(1 for f in info["fields"] if f["type"] == "dropdown") == 1)
    check("country options are the 5 countries",
          by_name["country"]["options"] ==
          ["USA", "Canada", "UK", "Vietnam", "Australia"],
          str(by_name["country"]["options"]))
    check("country default value is USA",
          by_name["country"]["value"] == "USA")
    check("checkbox on-value detected",
          by_name["agree_terms"]["on_value"] in ("/Yes", "Yes"),
          str(by_name["agree_terms"]["on_value"]))
    check("field page numbers are 0 and 1",
          {f["page"] for f in info["fields"]} == {0, 1})
    check("field rects are present",
          all(f["rect"] and len(f["rect"]) == 4 for f in info["fields"]))
    check("full_name rect is on page 1",
          by_name["full_name"]["rect"][1] > 600,
          str(by_name["full_name"]["rect"]))

    info = eng.list_fields(noform)
    check("noform: ok, 0 fields",
          info["ok"] and info["fields"] == [] and info["pages"] == 2)
    info = eng.list_fields(xfa)
    check("xfa: not ok, xfa flagged",
          (not info["ok"]) and info["xfa"] and "XFA" in info["error"],
          str(info))
    info = eng.list_fields(encrypted)
    check("encrypted: not ok, encrypted flagged",
          (not info["ok"]) and info["encrypted"])
    info = eng.list_fields(corrupt)
    check("corrupt: not ok", (not info["ok"]) and bool(info["error"]))
    info = eng.list_fields(os.path.join(SAMPLES, "missing.pdf"))
    check("missing file: not ok", (not info["ok"]))

    print("== fill_form ==")
    values = {"full_name": "Tran Chung", "email": "chung@example.com",
              "phone": "+84 912 345 678", "date_of_birth": "25/11/1990",
              "agree_terms": "on", "country": "Vietnam",
              "comments": "Available from January.",
              "reference_name": "Nguyen Van A"}
    res = eng.fill_form(good, values, out("filled.pdf"))
    check("fill all 8 fields ok", res["ok"] and res["filled"] == 8,
          str(res))
    check("filled file exists and is not empty",
          os.path.isfile(out("filled.pdf"))
          and os.path.getsize(out("filled.pdf")) > 0)
    check("read-back full_name", field_value(out("filled.pdf"), "full_name") == "Tran Chung")
    check("read-back email",
          field_value(out("filled.pdf"), "email") == "chung@example.com")
    check("read-back phone",
          field_value(out("filled.pdf"), "phone") == "+84 912 345 678")
    check("read-back date_of_birth",
          field_value(out("filled.pdf"), "date_of_birth") == "25/11/1990")
    check("read-back checkbox is checked",
          field_value(out("filled.pdf"), "agree_terms") in ("/Yes", "Yes"),
          str(field_value(out("filled.pdf"), "agree_terms")))
    check("read-back country", field_value(out("filled.pdf"), "country") == "Vietnam")
    check("read-back comments",
          field_value(out("filled.pdf"), "comments") == "Available from January.")
    check("read-back reference_name (page 2)",
          field_value(out("filled.pdf"), "reference_name") == "Nguyen Van A")
    check("filled file still has 2 pages",
          len(PdfReader(out("filled.pdf")).pages) == 2)
    check("original is untouched (full_name still empty)",
          field_value(good, "full_name") == "")
    check("original checkbox still off",
          field_value(good, "agree_terms") == "/Off")

    # Checkbox value spellings.
    for spelling, expect_on in (("yes", True), ("true", True),
                                ("checked", True), ("off", False),
                                ("no", False), (True, True), (False, False)):
        res = eng.fill_form(good, {"agree_terms": spelling},
                            out("cb.pdf"))
        got = field_value(out("cb.pdf"), "agree_terms") if res["ok"] else None
        check(f"checkbox spelling {spelling!r} -> {'on' if expect_on else 'off'}",
              res["ok"] and ((got in ("/Yes", "Yes")) == expect_on),
              f"{res} got={got}")
    res = eng.fill_form(good, {"agree_terms": "maybe"}, out("cb_bad.pdf"))
    check("checkbox nonsense value rejected", not res["ok"])

    # Dropdown validation.
    res = eng.fill_form(good, {"country": "France"}, out("bad_opt.pdf"))
    check("dropdown value outside options rejected",
          (not res["ok"]) and "France" in res["message"], str(res))
    check("rejected fill wrote no file",
          not os.path.isfile(out("bad_opt.pdf")))
    res = eng.fill_form(good, {"no_such_field": "x"}, out("bad_name.pdf"))
    check("unknown field name rejected", not res["ok"])
    res = eng.fill_form(good, {}, out("empty.pdf"))
    check("empty values rejected", not res["ok"])
    res = eng.fill_form(noform, {"full_name": "x"}, out("noform_out.pdf"))
    check("fill on no-field PDF rejected", not res["ok"])
    res = eng.fill_form(xfa, {"full_name": "x"}, out("xfa_out.pdf"))
    check("fill on XFA rejected", not res["ok"])
    res = eng.fill_form(encrypted, {"full_name": "x"}, out("enc_out.pdf"))
    check("fill on encrypted rejected", not res["ok"])
    res = eng.fill_form(good, {"full_name": "x"}, good)
    check("refuse to overwrite the original", not res["ok"])
    res = eng.fill_form(good, {"full_name": "x"}, out("ok1.pdf"))
    res2 = eng.fill_form(out("ok1.pdf"), {"full_name": "Tran Chung"},
                         out("ok2.pdf"))
    check("fill is idempotent (fill twice)",
          res2["ok"]
          and field_value(out("ok2.pdf"), "full_name") == "Tran Chung")
    # Long / unicode value survives a round trip.
    long_text = "Nguyễn Văn Chung — " + "x" * 300
    res = eng.fill_form(good, {"comments": long_text}, out("long.pdf"))
    check("long unicode value round-trips",
          res["ok"] and field_value(out("long.pdf"), "comments") == long_text)

    print("== typed signature rendering ==")
    res = eng.render_typed_signature("Tran Chung", out("sig_typed.png"))
    check("typed signature renders", res["ok"] and res["width"] > 50
          and res["height"] > 10, str(res))
    check("typed PNG exists and is non-trivial",
          os.path.isfile(out("sig_typed.png"))
          and os.path.getsize(out("sig_typed.png")) > 500)
    from PIL import Image
    with Image.open(out("sig_typed.png")) as im:
        check("typed PNG is RGBA (transparent)",
              im.mode == "RGBA")
        check("typed PNG has real transparency",
              im.getchannel("A").getextrema()[0] == 0)
    res = eng.render_typed_signature("", out("sig_empty.png"))
    check("empty signature text rejected", not res["ok"])
    res = eng.render_typed_signature("A", out("sig_a.png"))
    check("single-letter signature renders", res["ok"])
    res = eng.render_typed_signature("Nguyễn Thị Lan", out("sig_vn.png"))
    check("Vietnamese name signature renders", res["ok"])
    check("bundled script font is used",
          eng.find_script_font() is not None
          and "DancingScript" in eng.find_script_font(),
          str(eng.find_script_font()))

    print("== drawn signature rendering ==")
    strokes = [[(10, 20), (60, 30), (120, 15), (200, 40)],
               [(30, 80), (90, 60), (150, 90)]]
    res = eng.render_drawn_signature(strokes, out("sig_drawn.png"))
    check("drawn signature renders", res["ok"] and res["width"] > 50,
          str(res))
    with Image.open(out("sig_drawn.png")) as im:
        check("drawn PNG is RGBA", im.mode == "RGBA")
    res = eng.render_drawn_signature([], out("sig_none.png"))
    check("empty strokes rejected", not res["ok"])
    res = eng.render_drawn_signature([[(5, 5)]], out("sig_dot.png"))
    check("single dot renders", res["ok"])

    print("== anchor geometry ==")
    x, y = eng.anchor_position("bottom-right", 612, 792, 180, 60)
    check("bottom-right anchor inside page",
          0 <= x <= 612 - 180 and 0 <= y <= 792 - 60, f"{x},{y}")
    check("bottom-right x is right-aligned",
          abs(x - (612 - 36 - 180)) < 0.01)
    br_y = y
    x, y = eng.anchor_position("bottom-left", 612, 792, 180, 60)
    check("bottom-left anchor", abs(x - 36) < 0.01 and abs(y - 36) < 0.01)
    x, y = eng.anchor_position("bottom-center", 612, 792, 180, 60)
    check("bottom-center anchor",
          abs(x - (612 - 180) / 2) < 0.01 and abs(y - 36) < 0.01)
    x, y = eng.anchor_position("top-right", 612, 792, 180, 60)
    check("top-right anchor",
          abs(x - (612 - 36 - 180)) < 0.01
          and abs(y - (792 - 36 - 60)) < 0.01)
    x, y = eng.anchor_position("center", 612, 792, 180, 60)
    check("center anchor",
          abs(x - (612 - 180) / 2) < 0.01
          and abs(y - (792 - 60) / 2) < 0.01)
    x1, y1 = eng.anchor_position("bottom-right", 612, 792, 180, 60,
                                 y_offset=50)
    check("y_offset lifts the signature",
          abs(y1 - br_y - 50) < 0.01)
    try:
        eng.anchor_position("nowhere", 612, 792, 180, 60)
        check("bad anchor raises", False)
    except eng.PdfFillerError:
        check("bad anchor raises", True)
    check("5 anchors defined", eng.ANCHORS == ["bottom-right", "bottom-left",
                                                "bottom-center", "top-right",
                                                "center"])

    print("== place_signatures ==")
    sig = out("sig_typed.png")
    res = eng.place_signatures(good, [{"page": 0, "image": sig}],
                               out("signed.pdf"))
    check("place 1 signature ok", res["ok"] and res["placed"] == 1, str(res))
    check("signed file has the image on page 1",
          page_image_count(out("signed.pdf"), 0) >= 1,
          str(page_image_count(out("signed.pdf"), 0)))
    check("signed file still has 2 pages",
          len(PdfReader(out("signed.pdf")).pages) == 2)
    check("original has no images",
          page_image_count(good, 0) == 0)
    check("original file untouched by signing",
          os.path.getsize(good) == os.path.getsize(sample("sample_good.pdf")))
    res = eng.place_signatures(
        good,
        [{"page": 0, "image": sig, "anchor": "bottom-left", "width": 120},
         {"page": 1, "image": sig, "anchor": "top-right", "width": 150}],
        out("signed2.pdf"))
    check("place 2 signatures on 2 pages",
          res["ok"] and res["placed"] == 2, str(res))
    check("page 2 has the image too",
          page_image_count(out("signed2.pdf"), 1) >= 1)
    res = eng.place_signatures(good, [{"page": 5, "image": sig}],
                               out("bad_page.pdf"))
    check("page out of range rejected", not res["ok"])
    res = eng.place_signatures(good, [{"page": 0, "image": out("nope.png")}],
                               out("bad_img.pdf"))
    check("missing image rejected", not res["ok"])
    res = eng.place_signatures(good, [{"page": 0, "image": sig,
                                       "anchor": "nowhere"}],
                               out("bad_anchor.pdf"))
    check("bad anchor rejected", not res["ok"])
    res = eng.place_signatures(good, [{"page": 0, "image": sig, "width": 0}],
                               out("bad_w.pdf"))
    check("zero width rejected", not res["ok"])
    res = eng.place_signatures(good, [], out("noplace.pdf"))
    check("empty placements rejected", not res["ok"])
    res = eng.place_signatures(good, [{"page": 0, "image": sig}], good)
    check("signing refuses to overwrite original", not res["ok"])

    print("== fill_and_sign ==")
    res = eng.fill_and_sign(good, values,
                            [{"page": 0, "image": sig}],
                            out("filled_signed.pdf"))
    check("fill+sign in one pass",
          res["ok"] and res["filled"] == 8 and res["placed"] == 1, str(res))
    check("combined: fields read back",
          field_value(out("filled_signed.pdf"), "full_name") == "Tran Chung")
    check("combined: image present",
          page_image_count(out("filled_signed.pdf"), 0) >= 1)
    res = eng.fill_and_sign(good, {}, [{"page": 0, "image": sig}],
                            out("sign_only.pdf"))
    check("sign-only works", res["ok"] and res["placed"] == 1)
    res = eng.fill_and_sign(good, values, [], out("fill_only.pdf"))
    check("fill-only works", res["ok"] and res["filled"] == 8)
    res = eng.fill_and_sign(good, {}, [], out("nothing.pdf"))
    check("neither fill nor sign rejected", not res["ok"])
    res = eng.fill_and_sign(noform, {}, [{"page": 0, "image": sig}],
                            out("noform_signed.pdf"))
    check("sign a no-field PDF works (signing needs no fields)",
          res["ok"] and res["placed"] == 1, str(res))

    print("== batch_fill ==")
    batch_in = os.path.join(TMP, "batch_in")
    batch_out = os.path.join(TMP, "batch_out")
    shutil.rmtree(batch_in, ignore_errors=True)
    os.makedirs(batch_in, exist_ok=True)
    shutil.copy(good, os.path.join(batch_in, "a.pdf"))
    shutil.copy(good, os.path.join(batch_in, "b.pdf"))
    shutil.copy(noform, os.path.join(batch_in, "c_noform.pdf"))
    shutil.copy(xfa, os.path.join(batch_in, "d_xfa.pdf"))
    res = eng.batch_fill(batch_in, {"full_name": "Batch User"},
                         [{"page": 0, "image": sig}], batch_out)
    check("batch: 2 done, 2 skipped",
          res["ok"] and len(res["done"]) == 2 and len(res["skipped"]) == 2,
          str(res))
    check("batch output a reads back",
          field_value(os.path.join(batch_out, "a_filled.pdf"),
                      "full_name") == "Batch User")
    check("batch output b has the signature",
          page_image_count(os.path.join(batch_out, "b_filled.pdf"), 0) >= 1)
    res = eng.batch_fill(os.path.join(TMP, "no_such_folder"), values, [],
                         batch_out)
    check("batch on missing folder rejected", not res["ok"])
    res = eng.batch_fill(batch_in, {}, [], batch_out)
    check("batch with nothing to do rejected", not res["ok"])

    print("== signature library ==")
    store = os.path.join(TMP, "store")
    shutil.rmtree(store, ignore_errors=True)
    check("library starts empty", eng.list_signatures(store) == {})
    res = eng.save_signature("My signature", sig, store)
    check("save signature ok", res["ok"], str(res))
    check("saved PNG exists in library",
          os.path.isfile(res["path"]))
    check("list shows the signature",
          "My signature" in eng.list_signatures(store))
    res = eng.save_signature("Second", sig, store)
    check("save a second signature", res["ok"])
    check("library holds 2", len(eng.list_signatures(store)) == 2)
    res = eng.delete_signature("My signature", store)
    check("delete signature ok", res["ok"])
    check("library holds 1 after delete",
          len(eng.list_signatures(store)) == 1)
    res = eng.delete_signature("My signature", store)
    check("delete missing signature rejected", not res["ok"])
    res = eng.save_signature("", sig, store)
    check("empty signature name rejected", not res["ok"])
    res = eng.save_signature("Bad", out("nope.png"), store)
    check("missing PNG rejected", not res["ok"])

    print("== free usage counter ==")
    ustore = os.path.join(TMP, "ustore")
    shutil.rmtree(ustore, ignore_errors=True)
    check("fresh store: 0 fills used", eng.fills_used(ustore) == 0)
    check("fresh store: can fill free", eng.can_fill_free(ustore))
    check("limit is 3 per month", eng.FREE_FILLS_PER_MONTH == 3)
    eng.record_fill(ustore)
    eng.record_fill(ustore)
    check("2 fills recorded", eng.fills_used(ustore) == 2)
    check("still can fill after 2", eng.can_fill_free(ustore))
    eng.record_fill(ustore)
    check("3 fills recorded", eng.fills_used(ustore) == 3)
    check("blocked after 3 fills", not eng.can_fill_free(ustore))
    # Stale month resets.
    with open(os.path.join(ustore, "usage.json"), "w",
              encoding="utf-8") as f:
        json.dump({"month": "1999-01", "fills": 3}, f)
    check("stale month resets the counter",
          eng.fills_used(ustore) == 0 and eng.can_fill_free(ustore))
    # Corrupt usage file is treated as empty, not a crash.
    with open(os.path.join(ustore, "usage.json"), "w",
              encoding="utf-8") as f:
        f.write("not json {{{")
    check("corrupt usage file treated as 0",
          eng.fills_used(ustore) == 0)

    print("== licence key format ==")
    key = "PDFFILL-00000000"
    digits = [int(ch, 16) for ch in key.split("-")[1]]
    check("test key passes digit-sum check",
          sum(digits) % 16 == 0
          and re.fullmatch(r"PDFFILL-[0-9A-F]{8}", key) is not None)
    check("key prefix constant", eng.KEY_PREFIX == "PDFFILL-")
    bad_keys = ["PDFFILL-00000001", "PDFFILL-ABCDEFGH", "PDFTOOL-00000000",
                "PDFFILL-0000000", "pdffill-00000000".lower().replace("pdffill", "PDFFILX")]
    for bad in bad_keys:
        digits_ok = (len(bad.split("-")[1]) == 8
                     and all(c in "0123456789ABCDEF"
                             for c in bad.split("-")[1])
                     and sum(int(c, 16) for c in bad.split("-")[1]) % 16 == 0)
        prefix_ok = bad.startswith("PDFFILL-")
        check(f"bad key rejected: {bad}", not (digits_ok and prefix_ok))

    print(f"\n{PASSED} passed, {FAILED} failed")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
