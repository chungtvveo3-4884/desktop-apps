#!/usr/bin/env python3
"""Generate the ShopifyQA sample files (run by test_desktop.py).

sample_good.csv — 4 products, 5 rows, every check passes.
sample_bad.csv  — 9 products, 10 rows, designed to fire every
check except the file-structure checks S01-S04 (which stay PASS
on the bad file, so the suite can assert discrimination).

Both files use the standard Shopify products_export header.
"""

import csv
import os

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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")


def exact(text, n):
    """Pad with ' x' / trim so the result is exactly n chars."""
    s = text
    while len(s) < n:
        s += " x"
    return s[:n]


def row(**kw):
    cells = {name: "" for name in HEADER}
    cells.update(kw)
    return [cells[name] for name in HEADER]


def write(name, rows):
    path = os.path.join(SAMPLES, name)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(HEADER)
        writer.writerows(rows)
    return path


def good_rows():
    return [
        # Product 1: insulated bottle, 2 variants.
        row(Handle="northvale-insulated-bottle",
            Title="Northvale Insulated Water Bottle 32 oz",
            **{"Body (HTML)": "<p>Insulated stainless steel bottle "
             "with a leak-proof lid and powder-coated finish.</p>"},
            Vendor="Northvale", Type="Drinkware",
            Tags="bottle, insulated, steel, gym, hiking",
            Published="TRUE", **{"Option1 Name": "Size",
            "Option1 Value": "32 oz"},
            **{"Variant SKU": "NV-BTL-32", "Variant Grams": "450",
            "Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": "120",
            "Variant Inventory Policy": "deny",
            "Variant Fulfillment Service": "manual",
            "Variant Price": "24.99",
            "Variant Compare At Price": "34.99",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Variant Barcode": "850012345678",
            "Image Src": "https://cdn.shopify.com/s/files/1/0000/0001/"
                         "products/bottle-32.jpg",
            "Image Position": "1",
            "Image Alt Text": "Northvale insulated water bottle",
            "Gift Card": "FALSE",
            "SEO Title": "Northvale Insulated Water Bottle 32 oz",
            "SEO Description": "Insulated stainless steel water "
             "bottle with a leak-proof lid.",
            "Variant Weight Unit": "g", "Cost per item": "8.50",
            "Status": "Active"}),
        row(Handle="", Title="", **{"Option1 Name": "Size",
            "Option1 Value": "24 oz"},
            **{"Variant SKU": "NV-BTL-24", "Variant Grams": "380",
            "Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": "60",
            "Variant Inventory Policy": "deny",
            "Variant Fulfillment Service": "manual",
            "Variant Price": "21.99",
            "Variant Compare At Price": "29.99",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Variant Barcode": "850012345679",
            "Variant Weight Unit": "g", "Cost per item": "7.20"}),
        # Product 2: linen pillow cover.
        row(Handle="linen-throw-pillow",
            Title="Linen Throw Pillow Cover 18x18",
            **{"Body (HTML)": "<p>Natural linen pillow cover with "
             "a hidden zipper, 18 by 18 inches.</p>"},
            Vendor="Northvale", Type="Home Decor",
            Tags="pillow, linen, home, decor",
            Published="TRUE", **{"Option1 Name": "Title",
            "Option1 Value": "Default Title"},
            **{"Variant SKU": "NV-PLW-18", "Variant Grams": "220",
            "Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": "35",
            "Variant Inventory Policy": "deny",
            "Variant Fulfillment Service": "manual",
            "Variant Price": "19.99",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Variant Barcode": "1234567890123",
            "Image Src": "https://cdn.shopify.com/s/files/1/0000/0001/"
                         "products/pillow.jpg",
            "Image Position": "1",
            "Image Alt Text": "Natural linen throw pillow cover",
            "Gift Card": "FALSE",
            "SEO Title": "Linen Throw Pillow Cover 18x18",
            "SEO Description": "Natural linen pillow cover with a "
             "hidden zipper, 18 by 18 inches.",
            "Variant Weight Unit": "g", "Cost per item": "6.00",
            "Status": "Active"}),
        # Product 3: cedar candle.
        row(Handle="cedar-sage-candle",
            Title="Cedar & Sage Scented Candle",
            **{"Body (HTML)": "<p>Hand-poured soy candle with "
             "cedar and sage, 40 hour burn time.</p>"},
            Vendor="Northvale", Type="Home Fragrance",
            Tags="candle, cedar, sage, home",
            Published="TRUE", **{"Option1 Name": "Title",
            "Option1 Value": "Default Title"},
            **{"Variant SKU": "NV-CND-01", "Variant Grams": "310",
            "Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": "45",
            "Variant Inventory Policy": "deny",
            "Variant Fulfillment Service": "manual",
            "Variant Price": "18.00",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Variant Barcode": "1234567890128",
            "Image Src": "https://cdn.shopify.com/s/files/1/0000/0001/"
                         "products/candle.jpg",
            "Image Position": "1",
            "Image Alt Text": "Cedar and sage scented candle",
            "Gift Card": "FALSE",
            "SEO Title": "Cedar & Sage Scented Candle",
            "SEO Description": "Hand-poured soy candle with cedar "
             "and sage, 40 hour burn time.",
            "Variant Weight Unit": "g", "Cost per item": "5.40",
            "Status": "Active"}),
        # Product 4: trail socks.
        row(Handle="trail-running-socks",
            Title="Trail Running Socks 3-Pack",
            **{"Body (HTML)": "<p>Moisture-wicking trail running "
             "socks, cushioned heel and toe.</p>"},
            Vendor="Northvale", Type="Apparel",
            Tags="socks, running, trail, sport",
            Published="TRUE", **{"Option1 Name": "Title",
            "Option1 Value": "Default Title"},
            **{"Variant SKU": "NV-SCK-3P", "Variant Grams": "90",
            "Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": "200",
            "Variant Inventory Policy": "continue",
            "Variant Fulfillment Service": "manual",
            "Variant Price": "14.99",
            "Variant Compare At Price": "19.99",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Variant Barcode": "12345678",
            "Image Src": "https://cdn.shopify.com/s/files/1/0000/0001/"
                         "products/socks.jpg",
            "Image Position": "1",
            "Image Alt Text": "Trail running socks three pack",
            "Gift Card": "FALSE",
            "SEO Title": "Trail Running Socks 3-Pack",
            "SEO Description": "Moisture-wicking trail running "
             "socks, cushioned heel and toe.",
            "Variant Weight Unit": "g", "Cost per item": "4.10",
            "Status": "Active"}),
    ]


def bad_rows():
    title_80 = exact("Red Ceramic Coffee Mug for Hot Tea and Coffee "
                     "Every Morning Deluxe Edition", 80)
    title_260 = exact("Green Glazed Ceramic Coffee Mug with Bamboo "
                      "Lid for Tea and Coffee", 260)
    seo_title_80 = exact("Green Mug SEO Title for Search Engines and "
                         "Online Store Listings", 80)
    seo_desc_170 = exact("This green ceramic mug is perfect for your "
                         "morning coffee or tea, with a comfortable "
                         "handle and durable glaze that lasts for "
                         "years of daily use.", 170)
    tags_251 = ", ".join("tag%d" % i for i in range(1, 252))
    return [
        # Product 1: blue mug — everything empty (S05, S11, S14,
        # S16, S18, S19, S20, S22, S25, S29).
        row(Handle="blue-mug", Title="",
            Published="TRUE", **{"Option1 Name": "Size",
            "Option1 Value": "One size"},
            **{"Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": "5",
            "Variant Inventory Policy": "deny",
            "Variant Fulfillment Service": "manual",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Gift Card": "FALSE", "Status": "Active"}),
        # Variant row of product 1: price empty again (S22).
        row(Handle="", Title="", **{"Option1 Name": "Size",
            "Option1 Value": "Large"},
            **{"Variant SKU": "BLUE-LG", "Variant Grams": "300",
            "Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": "2",
            "Variant Inventory Policy": "deny",
            "Variant Fulfillment Service": "manual",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Gift Card": "FALSE"}),
        # Product 2: red mug — long title (S06), broken HTML (S12),
        # bad price (S23), bad barcode (S27), bad image URL (S30),
        # no alt text (S32).
        row(Handle="red-mug", Title=title_80,
            **{"Body (HTML)": "<p>Unclosed <b>bold text</p>"},
            Vendor="MugCo", Type="Drinkware",
            Tags="mug, red, ceramic",
            Published="TRUE", **{"Option1 Name": "Title",
            "Option1 Value": "Default Title"},
            **{"Variant SKU": "DUP-001", "Variant Grams": "300",
            "Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": "10",
            "Variant Inventory Policy": "deny",
            "Variant Fulfillment Service": "manual",
            "Variant Price": "abc",
            "Variant Compare At Price": "10",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Variant Barcode": "12345",
            "Image Src": "not-a-url",
            "Image Position": "1",
            "Image Alt Text": "",
            "Gift Card": "FALSE",
            "SEO Title": "Red Ceramic Coffee Mug",
            "SEO Description": "Red ceramic coffee mug.",
            "Variant Weight Unit": "g", "Status": "Active"}),
        # Product 3: green mug — 260-char title (S07), script in
        # body (S13), long SEO title/desc (S15, S17), compare-at
        # below price (S24), duplicate SKU (S26), negative qty
        # (S28), invalid Status (S34).
        row(Handle="green-mug", Title=title_260,
            **{"Body (HTML)": "<script>alert(1)</script><p>Hi</p>"},
            Vendor="MugCo", Type="Drinkware",
            Tags="mug, green, ceramic",
            Published="TRUE", **{"Option1 Name": "Title",
            "Option1 Value": "Default Title"},
            **{"Variant SKU": "DUP-001", "Variant Grams": "300",
            "Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": "-3",
            "Variant Inventory Policy": "deny",
            "Variant Fulfillment Service": "manual",
            "Variant Price": "20",
            "Variant Compare At Price": "10",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Variant Barcode": "1234567890123",
            "Image Src": "https://example.com/shared.jpg",
            "Image Position": "1",
            "Image Alt Text": "Green mug",
            "Gift Card": "FALSE",
            "SEO Title": seo_title_80,
            "SEO Description": seo_desc_170,
            "Variant Weight Unit": "g", "Status": "Live"}),
        # Product 4: bad handle slug (S09) + shared image (S31).
        row(Handle="BLUE MUG", Title="Blue Mug Deluxe",
            **{"Body (HTML)": "<p>A blue mug with a large handle "
             "for everyday use.</p>"},
            Vendor="MugCo", Type="Drinkware",
            Tags="mug, blue, ceramic",
            Published="TRUE", **{"Option1 Name": "Title",
            "Option1 Value": "Default Title"},
            **{"Variant SKU": "BLUE-01", "Variant Grams": "300",
            "Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": "10",
            "Variant Inventory Policy": "deny",
            "Variant Fulfillment Service": "manual",
            "Variant Price": "12.99",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Variant Barcode": "1234567890124",
            "Image Src": "https://example.com/shared.jpg",
            "Image Position": "1",
            "Image Alt Text": "Blue mug",
            "Gift Card": "FALSE",
            "SEO Title": "Blue Mug Deluxe",
            "SEO Description": "A blue mug with a large handle.",
            "Variant Weight Unit": "g", "Status": "Active"}),
        # Product 5: orphan row — title, no handle (S08).
        row(Handle="", Title="Orphan Product",
            **{"Body (HTML)": "<p>An orphan product row with no "
             "handle at all.</p>"},
            Vendor="MugCo", Type="Drinkware",
            Tags="mug, orphan",
            Published="TRUE", **{"Option1 Name": "Title",
            "Option1 Value": "Default Title"},
            **{"Variant SKU": "ORPH-01", "Variant Grams": "300",
            "Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": "1",
            "Variant Inventory Policy": "deny",
            "Variant Fulfillment Service": "manual",
            "Variant Price": "9.99",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Variant Barcode": "1234567890125",
            "Image Src": "https://example.com/orphan.jpg",
            "Image Position": "1",
            "Image Alt Text": "Orphan product",
            "Gift Card": "FALSE",
            "SEO Title": "Orphan Product",
            "SEO Description": "An orphan product row.",
            "Variant Weight Unit": "g", "Status": "Active"}),
        # Products 6-7: same handle, different titles (S10).
        row(Handle="twin-mug", Title="Twin Mug A",
            **{"Body (HTML)": "<p>First of the twin mugs, white "
             "ceramic with a clean finish.</p>"},
            Vendor="MugCo", Type="Drinkware",
            Tags="mug, twin, white",
            Published="TRUE", **{"Option1 Name": "Title",
            "Option1 Value": "Default Title"},
            **{"Variant SKU": "TWIN-A", "Variant Grams": "300",
            "Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": "7",
            "Variant Inventory Policy": "deny",
            "Variant Fulfillment Service": "manual",
            "Variant Price": "15",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Variant Barcode": "1234567890126",
            "Image Src": "https://example.com/twin-a.jpg",
            "Image Position": "1",
            "Image Alt Text": "Twin mug A",
            "Gift Card": "FALSE",
            "SEO Title": "Twin Mug A",
            "SEO Description": "First of the twin mugs.",
            "Variant Weight Unit": "g", "Status": "Active"}),
        row(Handle="twin-mug", Title="Twin Mug B",
            **{"Body (HTML)": "<p>Second of the twin mugs, black "
             "ceramic with a clean finish.</p>"},
            Vendor="MugCo", Type="Drinkware",
            Tags="mug, twin, black",
            Published="TRUE", **{"Option1 Name": "Title",
            "Option1 Value": "Default Title"},
            **{"Variant SKU": "TWIN-B", "Variant Grams": "300",
            "Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": "8",
            "Variant Inventory Policy": "deny",
            "Variant Fulfillment Service": "manual",
            "Variant Price": "16",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Variant Barcode": "1234567890127",
            "Image Src": "https://example.com/twin-b.jpg",
            "Image Position": "1",
            "Image Alt Text": "Twin mug B",
            "Gift Card": "FALSE",
            "SEO Title": "Twin Mug B",
            "SEO Description": "Second of the twin mugs.",
            "Variant Weight Unit": "g", "Status": "Active"}),
        # Product 8: 251 tags (S21). Same title as product 9 (S35).
        row(Handle="tag-stuffed", Title="Tag Stuffed Product",
            **{"Body (HTML)": "<p>A product stuffed with far too "
             "many tags for its own good.</p>"},
            Vendor="MugCo", Type="Drinkware",
            Tags=tags_251,
            Published="TRUE", **{"Option1 Name": "Title",
            "Option1 Value": "Default Title"},
            **{"Variant SKU": "TAG-01", "Variant Grams": "300",
            "Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": "1",
            "Variant Inventory Policy": "deny",
            "Variant Fulfillment Service": "manual",
            "Variant Price": "5",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Variant Barcode": "1234567890129",
            "Image Src": "https://example.com/tags.jpg",
            "Image Position": "1",
            "Image Alt Text": "Tag stuffed product",
            "Gift Card": "FALSE",
            "SEO Title": "Tag Stuffed Product",
            "SEO Description": "A product with too many tags.",
            "Variant Weight Unit": "g", "Status": "Active"}),
        # Product 9: option value without an option name (S33).
        # Same title as product 8 (S35).
        row(Handle="option-mess", Title="Tag Stuffed Product",
            **{"Body (HTML)": "<p>A shirt whose size option has "
             "no option name attached.</p>"},
            Vendor="MugCo", Type="Apparel",
            Tags="shirt, option, apparel",
            Published="TRUE", **{"Option1 Name": "",
            "Option1 Value": "Large"},
            **{"Variant SKU": "OPT-01", "Variant Grams": "200",
            "Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": "3",
            "Variant Inventory Policy": "deny",
            "Variant Fulfillment Service": "manual",
            "Variant Price": "19.99",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Variant Barcode": "1234567890130",
            "Image Src": "https://example.com/shirt.jpg",
            "Image Position": "1",
            "Image Alt Text": "Option mess shirt",
            "Gift Card": "FALSE",
            "SEO Title": "Option Mess Shirt",
            "SEO Description": "A shirt with a broken option.",
            "Variant Weight Unit": "g", "Status": "Active"}),
    ]


def main():
    os.makedirs(SAMPLES, exist_ok=True)
    write("sample_good.csv", good_rows())
    write("sample_bad.csv", bad_rows())
    print("wrote sample_good.csv (%d rows) and sample_bad.csv (%d rows)"
          % (len(good_rows()), len(bad_rows())))


if __name__ == "__main__":
    main()
