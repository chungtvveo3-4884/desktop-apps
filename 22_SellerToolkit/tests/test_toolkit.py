#!/usr/bin/env python3
"""Seller Toolkit — integration tests.

Every test exercises the copied engines through the same calls the
GUI makes, plus licence gating and the shared table helpers. Run:

    python3 tests/test_toolkit.py        (needs Pillow + reportlab)
    python3 tests/run_tests.py           (same, with a summary line)

The GUI smoke test needs a display (Xvfb on Linux); it is skipped
when $DISPLAY is not set.
"""

import os
import sys
import tempfile
import unittest
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import amazon_qa
import csv_splitter
import ebay_qa
import etsy_calc
import etsy_desktop
import image_resizer
import invoice_gen
import shopify_qa

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SAMPLES = os.path.join(ROOT, "samples")


def sample(name):
    with open(os.path.join(SAMPLES, name), encoding="utf-8") as fh:
        return fh.read()


def sample_bytes(name):
    with open(os.path.join(SAMPLES, name), "rb") as fh:
        return fh.read()


def fails_warns(rows):
    return (sum(1 for r in rows if r["status"] == "FAIL"),
            sum(1 for r in rows if r["status"] == "WARN"))


class TestLicence(unittest.TestCase):
    def test_test_key_valid(self):
        import app
        self.assertTrue(app.validate_key("SELLTOOL-00000000"))

    def test_bad_checksum(self):
        import app
        self.assertFalse(app.validate_key("SELLTOOL-00000001"))

    def test_wrong_prefix(self):
        import app
        self.assertFalse(app.validate_key("AMAZONQA-00000000"))

    def test_lowercase_ok(self):
        import app
        self.assertTrue(app.validate_key("selltool-00000000"))

    def test_empty_invalid(self):
        import app
        self.assertFalse(app.validate_key(""))
        self.assertFalse(app.validate_key(None))


class TestAmazon(unittest.TestCase):
    def test_good_passes_all(self):
        rows = amazon_qa.check_listing(
            amazon_qa.parse_listing(sample("amazon_good.txt")))
        self.assertEqual(len(rows), 30)
        self.assertEqual(fails_warns(rows), (0, 0))

    def test_bad_fires(self):
        rows = amazon_qa.check_listing(
            amazon_qa.parse_listing(sample("amazon_bad.txt")))
        self.assertEqual(fails_warns(rows), (12, 11))

    def test_free_scope_is_10(self):
        self.assertEqual(len(amazon_qa.FREE_CHECKS), 10)

    def test_full_fix_leaves_3(self):
        listing = amazon_qa.parse_listing(sample("amazon_bad.txt"))
        fixed, applied = amazon_qa.fix_listing(listing, full=True)
        self.assertEqual(fails_warns(amazon_qa.check_listing(fixed)),
                         (1, 2))
        self.assertTrue(applied)

    def test_basic_fix_is_weaker(self):
        listing = amazon_qa.parse_listing(sample("amazon_bad.txt"))
        fixed, _ = amazon_qa.fix_listing(listing, full=False)
        f, w = fails_warns(amazon_qa.check_listing(fixed))
        self.assertGreater(f + w, 3)  # basic fix leaves more than full


class TestEbay(unittest.TestCase):
    def test_good_passes_all(self):
        rows = ebay_qa.check_listing(
            ebay_qa.parse_listing(sample("ebay_good.txt")))
        self.assertEqual(len(rows), 30)
        self.assertEqual(fails_warns(rows), (0, 0))

    def test_bad_fires(self):
        rows = ebay_qa.check_listing(
            ebay_qa.parse_listing(sample("ebay_bad.txt")))
        self.assertEqual(fails_warns(rows), (11, 10))

    def test_full_fix_leaves_10(self):
        listing = ebay_qa.parse_listing(sample("ebay_bad.txt"))
        fixed, applied = ebay_qa.fix_listing(listing, full=True)
        self.assertEqual(fails_warns(ebay_qa.check_listing(fixed)),
                         (3, 7))
        self.assertTrue(applied)


class TestEtsy(unittest.TestCase):
    def test_good_pro_36_pass(self):
        rows = etsy_desktop.run_checks(sample("etsy_good.txt"), pro=True)
        self.assertEqual(len(rows), 36)
        # 0 fails; 1 warning is real: tag phrase "soy candle" also
        # appears verbatim in the title (X02, wasted tag slot).
        self.assertEqual(fails_warns(rows), (0, 1))

    def test_bad_free_10_rows_5_fail(self):
        rows = etsy_desktop.run_checks(sample("etsy_bad.txt"), pro=False)
        self.assertEqual(len(rows), 10)
        self.assertEqual(fails_warns(rows), (5, 0))

    def test_total_and_free_counts(self):
        self.assertEqual(etsy_desktop.TOTAL_COUNT, 36)
        self.assertEqual(etsy_desktop.FREE_COUNT, 10)

    def test_score_counts(self):
        rows = etsy_desktop.run_checks(sample("etsy_good.txt"), pro=True)
        passed, total, errors, warnings = etsy_desktop.score(rows)
        self.assertEqual((passed, total, errors, warnings),
                         (35, 36, 0, 1))


class TestShopify(unittest.TestCase):
    def test_good_passes_all(self):
        model = shopify_qa.parse_csv_bytes(sample_bytes("shopify_good.csv"))
        rows = shopify_qa.check_file(model)
        self.assertEqual(len(rows), 35)
        self.assertEqual(fails_warns(rows), (0, 0))

    def test_bad_fires(self):
        model = shopify_qa.parse_csv_bytes(sample_bytes("shopify_bad.csv"))
        rows = shopify_qa.check_file(model)
        self.assertEqual(fails_warns(rows), (14, 17))

    def test_full_fix_leaves_23(self):
        model = shopify_qa.parse_csv_bytes(sample_bytes("shopify_bad.csv"))
        header, fixed_rows, applied = shopify_qa.fix_file(model, full=True)
        model2 = shopify_qa.parse_csv_bytes(
            shopify_qa.render_csv(header, fixed_rows).encode("utf-8"))
        self.assertEqual(fails_warns(shopify_qa.check_file(model2)),
                         (9, 14))
        self.assertTrue(applied)

    def test_free_scope_is_10(self):
        self.assertEqual(len(shopify_qa.FREE_CHECKS), 10)


class TestImageResizer(unittest.TestCase):
    def test_good_passes(self):
        info = image_resizer.analyze_image(
            os.path.join(SAMPLES, "image_good.png"))
        rows = image_resizer.check_image(info, "Amazon")
        self.assertEqual(len(rows), 10)
        self.assertEqual(fails_warns(rows), (0, 0))

    def test_bad_fires(self):
        info = image_resizer.analyze_image(
            os.path.join(SAMPLES, "image_bad.png"))
        rows = image_resizer.check_image(info, "Amazon")
        f, w = fails_warns(rows)
        self.assertGreater(f + w, 0)

    def test_export_preset_writes_jpeg(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "out.jpg")
            res = image_resizer.export_preset(
                os.path.join(SAMPLES, "image_good.png"), "Amazon", out)
            self.assertTrue(os.path.isfile(out))
            self.assertGreater(os.path.getsize(out), 0)
            # export_preset reports success by returning dimensions +
            # byte count (no "ok" key in the original engine).
            self.assertEqual(res["width"], 2000)
            self.assertGreater(res["bytes"], 0)

    def test_export_all_five_presets(self):
        with tempfile.TemporaryDirectory() as tmp:
            results = image_resizer.export_all(
                os.path.join(SAMPLES, "image_good.png"), tmp,
                image_resizer.PRESET_ORDER)
            self.assertEqual(len(results), 6)  # Etsy yields 2 files
            self.assertTrue(all(
                os.path.isfile(r["path"]) for r in results))

    def test_free_presets_and_limit(self):
        self.assertEqual(image_resizer.FREE_PRESETS, ["Amazon"])
        self.assertEqual(image_resizer.FREE_MAX_IMAGES, 3)


class TestCsvSplitter(unittest.TestCase):
    def test_good_12_checks(self):
        rep = csv_splitter.analyze_bytes(sample_bytes("csv_good.csv"),
                                         "Generic", pro=True)
        self.assertEqual(len(rep["checks"]), 12)

    def test_bad_fires(self):
        rep = csv_splitter.analyze_bytes(sample_bytes("csv_bad.csv"),
                                         "Generic", pro=True)
        self.assertEqual(fails_warns(rep["checks"]), (2, 6))

    def test_process_writes_chunks(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, error = csv_splitter.process_bytes(
                sample_bytes("csv_bad.csv"), "Generic", pro=True,
                out_dir=tmp, base_name="out")
            self.assertIsNone(error)
            self.assertTrue(result["chunks"])
            for path in result["chunks"]:
                self.assertTrue(os.path.isfile(path))

    def test_free_row_limit_blocks(self):
        header = "Title,Vendor,Type\n"
        body = "".join(f"Item {i},Vendor,Type\n" for i in range(600))
        data = (header + body).encode("utf-8")
        result, error = csv_splitter.process_bytes(data, "Generic",
                                                   pro=False)
        self.assertIsNone(result)
        self.assertIn("500", error)

    def test_free_preset_blocked(self):
        result, error = csv_splitter.process_bytes(
            sample_bytes("csv_good.csv"), "Shopify", pro=False)
        self.assertIsNone(result)
        self.assertIn("Pro-only", error)


class TestInvoice(unittest.TestCase):
    def test_sample_totals(self):
        store = invoice_gen.load_store(
            os.path.join(SAMPLES, "invoice_sample.json"))
        totals = invoice_gen.invoice_totals(store["invoices"][0])
        self.assertEqual(totals, {"subtotal": Decimal("1050.00"),
                                  "tax": Decimal("105.00"),
                                  "total": Decimal("1155.00")})

    def test_create_and_validate(self):
        store = invoice_gen.blank_store()
        cust = invoice_gen.add_customer(store, "Test Co", "t@example.com")
        inv = invoice_gen.create_invoice(store, cust["id"],
                                         currency="USD", tax_rate="10")
        item = invoice_gen.blank_item()
        item.update({"description": "Widget", "qty": "2",
                     "unit_price": "25.00", "tax_rate": "10"})
        inv["items"] = [invoice_gen.normalise_item(item, "10")]
        self.assertEqual(invoice_gen.validate_invoice(inv, store), [])
        totals = invoice_gen.invoice_totals(inv)
        self.assertEqual(totals["total"], Decimal("55.00"))

    def test_free_limit(self):
        store = invoice_gen.load_store(
            os.path.join(SAMPLES, "invoice_limit.json"))
        reached, used = invoice_gen.free_limit_reached(
            store, inv_date="2026-12-03")
        self.assertTrue(reached)
        self.assertEqual(used, 3)
        fresh = invoice_gen.blank_store()
        reached, used = invoice_gen.free_limit_reached(
            fresh, inv_date="2026-12-03")
        self.assertFalse(reached)
        self.assertEqual(used, 0)

    def test_export_pdf_valid(self):
        from pypdf import PdfReader
        store = invoice_gen.load_store(
            os.path.join(SAMPLES, "invoice_sample.json"))
        inv = store["invoices"][0]
        cust = invoice_gen.get_customer(store, inv["customer_id"])
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "INV-0001.pdf")
            invoice_gen.export_pdf(inv, cust,
                                   store.get("business", {}), path,
                                   template="modern")
            reader = PdfReader(path)
            self.assertEqual(len(reader.pages), 1)
            text = reader.pages[0].extract_text()
            self.assertIn("INV-0001", text)
            self.assertIn("1,155.00", text)

    def test_templates(self):
        self.assertEqual(invoice_gen.TEMPLATES,
                         ("classic", "modern", "minimal"))
        self.assertEqual(invoice_gen.FREE_TEMPLATES, ("classic",))


class TestCalc(unittest.TestCase):
    def _inputs(self, name):
        raw = etsy_calc.parse_sample(sample(name))
        return raw  # parse_sample already returns normalized inputs

    def test_good_exact_numbers(self):
        result = etsy_calc.calculate(self._inputs("calc_good.txt"))
        self.assertEqual(result["net_profit"], Decimal("12.39"))
        self.assertEqual(result["margin_pct"], Decimal("41.31"))
        self.assertEqual(result["breakeven_price"], Decimal("16.30"))
        self.assertEqual(result["suggested_price"], Decimal("29.22"))

    def test_bad_loses_money(self):
        result = etsy_calc.calculate(self._inputs("calc_bad.txt"))
        self.assertEqual(result["net_profit"], Decimal("-10.03"))
        self.assertEqual(result["margin_pct"], Decimal("-83.58"))
        self.assertEqual(result["breakeven_price"], Decimal("24.77"))

    def test_compare_three_prices(self):
        inputs = self._inputs("calc_good.txt")
        rows = etsy_calc.compare_prices(
            inputs, [Decimal("12"), Decimal("18"), Decimal("24")])
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["net_profit"], Decimal("-3.89"))
        self.assertEqual(rows[2]["net_profit"], Decimal("6.97"))

    def test_batch_calculate(self):
        rows = etsy_calc.batch_calculate([
            {"name": "A", "price": "29.99", "shipping_charged": "0",
             "materials": "4.50", "labor_hours": "0.5",
             "labor_rate": "12", "shipping_cost": "3.80",
             "offsite_ads": "none", "target_margin": "40"},
            {"name": "B", "price": "bad", "shipping_charged": "0",
             "materials": "0", "labor_hours": "0", "labor_rate": "0",
             "shipping_cost": "0", "offsite_ads": "none",
             "target_margin": "40"},
        ])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["net_profit"], "12.39")
        self.assertTrue(rows[1]["error"])


class TestSharedHelpers(unittest.TestCase):
    def test_shorten_details(self):
        import app
        short = "a b c"
        self.assertEqual(app.shorten_details(short), short)
        long = "word " * 30
        out = app.shorten_details(long)
        self.assertLessEqual(len(out), 66)
        self.assertTrue(out.endswith("\u2026"))

    def test_display_details(self):
        import app
        row = {"messages": ["first", "second", "third"]}
        self.assertIn("(+1 more)", app.display_details(row))
        row2 = {"message": "only one"}
        self.assertEqual(app.display_details(row2), "only one")

    def test_all_samples_present(self):
        expected = ["amazon_good.txt", "amazon_bad.txt", "ebay_good.txt",
                    "ebay_bad.txt", "etsy_good.txt", "etsy_bad.txt",
                    "shopify_good.csv", "shopify_bad.csv",
                    "image_good.png", "image_bad.png", "csv_good.csv",
                    "csv_bad.csv", "invoice_sample.json",
                    "invoice_limit.json", "calc_good.txt", "calc_bad.txt"]
        for name in expected:
            self.assertTrue(os.path.isfile(os.path.join(SAMPLES, name)),
                            f"missing sample: {name}")


@unittest.skipUnless(os.environ.get("DISPLAY"),
                     "needs a display (run under Xvfb)")
class TestGuiSmoke(unittest.TestCase):
    def test_app_builds_eight_tabs(self):
        import tkinter as tk
        import app as appmod
        root = appmod.App()
        try:
            self.assertEqual(len(appmod.TABS), 8)
            self.assertEqual(root.notebook.index("end"), 8)
            labels = [root.notebook.tab(i, "text")
                      for i in range(root.notebook.index("end"))]
            self.assertEqual(labels, ["Amazon QA", "eBay QA", "Etsy QA",
                                      "Shopify QA", "Images", "CSV",
                                      "Invoices", "Etsy Calc"])
            self.assertFalse(root.pro)
            self.assertIn("FREE", root.pro_label.cget("text"))
            # Pro refresh updates every tab label.
            root.pro = True
            root.refresh_tier()
            self.assertIn("PRO", root.pro_label.cget("text"))
            self.assertIn("Pro:", root.tabs["Amazon QA"].scope.cget("text"))
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=2)
