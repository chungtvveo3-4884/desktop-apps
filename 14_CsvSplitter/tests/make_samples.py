#!/usr/bin/env python3
"""Generate the two demo/sample CSVs for CSV Splitter & Cleaner.

- sample_good.csv: clean Shopify-style file, 8 rows, UTF-8, comma.
  Every check passes.
- sample_bad.csv: 320 data rows, UTF-8 WITH BOM, and the following
  planted problems (visible in the Free checks):
    C01  BOM present
    C02  one mojibake cell ("Cà phê sữa đá" double-encoded)
    C03  2 duplicate rows by SKU AT-001 (first copy kept)
    C04  missing required column "Vendor" (Shopify preset)
    C05  1 fully-empty row
    C06  7th column: empty header AND empty in every row
    C08  1 empty header cell (the 7th column)
    C07  padded cells + double internal spaces
    C09  320 rows > 250-row Free chunk size -> 2 chunks
    C10  empty Price in one row, empty Title in another
    C11  one short row (4 fields instead of 7)
  After the Pro full clean, only C04 (Vendor column missing — the
  app never invents a column) and C10 (empty Title cell — the app
  never invents a value) stay flagged for a human decision.
"""

import csv
import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")

GOOD_HEADER = ["Handle", "Title", "Vendor", "Type", "Price", "SKU",
               "Quantity"]
GOOD_ROWS = [
    ["ao-thun-trang", "Áo thun trắng cotton", "Northvale", "Áo thun",
     "12.99", "AT-001", "50"],
    ["ao-thun-den", "Áo thun đen cotton", "Northvale", "Áo thun",
     "12.99", "AT-002", "40"],
    ["ao-khoac-jean", "Áo khoác jean xanh", "Northvale", "Áo khoác",
     "34.50", "AK-001", "25"],
    ["quan-jean-nam", "Quần jean nam ống đứng", "Northvale",
     "Quần jean", "29.99", "QJ-001", "30"],
    ["vay-hoa-nhi", "Váy hoa nhí dáng xòe", "Northvale", "Váy",
     "24.00", "VH-001", "20"],
    ["giay-sneaker", "Giày sneaker trắng đế cao", "Northvale", "Giày",
     "49.99", "GS-001", "15"],
    ["mu-luoi-trai", "Mũ lưỡi trai đen", "Northvale", "Phụ kiện",
     "9.99", "ML-001", "100"],
    ["tui-vai-canvas", "Túi vải canvas tote", "Northvale", "Phụ kiện",
     "14.50", "TV-001", "60"],
]

# Bad file header: no "Vendor" (C04), plus a 7th column with an
# EMPTY header and empty values everywhere (C06 + C08).
BAD_HEADER = ["Handle", "Title", "Type", "Price", "SKU", "Quantity",
              ""]


def mojibake(text):
    """Double-encode: UTF-8 bytes misread as Windows-1252."""
    return text.encode("utf-8").decode("cp1252")


def main():
    os.makedirs(SAMPLES, exist_ok=True)

    with open(os.path.join(SAMPLES, "sample_good.csv"), "w",
              encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(GOOD_HEADER)
        writer.writerows(GOOD_ROWS)

    crafted = [
        # 1. clean row (kept as the first AT-001)
        ["ao-thun-trang", "Áo thun trắng cotton", "Áo thun", "12.99",
         "AT-001", "50", ""],
        # 2. mojibake title (C02)
        ["ca-phe-sua-da", mojibake("Cà phê sữa đá"), "Đồ uống", "8.50",
         "CP-001", "20", ""],
        # 3. padded cells + double spaces (C07)
        ["ao-khoac-jean", "  Áo  khoác   jean  ", "Áo khoác", "34.50",
         "AK-002", "25", ""],
        # 4-5. duplicates of AT-001 (C03, x2)
        ["ao-thun-trang-2", "Áo thun trắng cotton bản 2", "Áo thun",
         "12.99", "AT-001", "50", ""],
        ["ao-thun-trang-3", "Áo thun trắng cotton bản 3", "Áo thun",
         "12.99", "AT-001", "50", ""],
        # 6. fully-empty row (C05)
        ["", "", "", "", "", "", ""],
        # 7. short row: 4 fields instead of 7 (C11)
        ["quan-short", "Quần short kaki", "Quần short", "15.00"],
        # 8. empty Price (C10)
        ["vay-hoa-do", "Váy hoa đỏ", "Váy", "", "VH-002", "10", ""],
        # 9. empty Title (C10)
        ["giay-luoi", "", "Giày", "19.99", "GL-001", "12", ""],
    ]
    filler = []
    for i in range(1, 312):
        filler.append(["sp-%04d" % i, "Sản phẩm filler %d" % i,
                       "Phụ kiện", "5.00", "F-%04d" % i, "10", ""])
    # 9 crafted + 311 fillers = 320 data rows total.
    rows = crafted + filler
    assert len(rows) == 320, len(rows)

    buf = io.StringIO(newline="")
    writer = csv.writer(buf)
    writer.writerow(BAD_HEADER)
    writer.writerows(rows)
    with open(os.path.join(SAMPLES, "sample_bad.csv"), "wb") as fh:
        fh.write(b"\xef\xbb\xbf")  # UTF-8 BOM (C01)
        fh.write(buf.getvalue().encode("utf-8"))
    print("Wrote sample_good.csv (8 rows) and sample_bad.csv "
          "(320 rows).")


if __name__ == "__main__":
    main()
