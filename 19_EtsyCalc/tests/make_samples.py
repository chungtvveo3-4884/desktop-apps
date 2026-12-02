#!/usr/bin/env python3
"""Generate sample item files for Etsy Shop Profit Calculator tests.

Run from the 19_EtsyCalc folder:
    python3 tests/make_samples.py
Writes samples/sample_good.txt and samples/sample_bad.txt.

Good sample (hand-checked): Handmade Ceramic Mug, $29.99, free
shipping to the buyer, materials $4.50, labor 0.5h @ $12, actual
shipping $3.80, no Offsite Ads -> net profit $12.39, margin 41.31%.
Bad sample (hand-checked): Resin Keychain, $12.00, materials $5.00,
labor 1h @ $10, actual shipping $4.00, Offsite Ads 12% ->
net profit -$10.03, margin -83.58%.
"""

import os

SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")

GOOD_TXT = """Item: Handmade Ceramic Mug
Sale price: 29.99
Shipping charged: 0
Materials: 4.50
Labor hours: 0.5
Labor rate ($/h): 12
Actual shipping cost: 3.80
Offsite Ads (none/12/15): none
Target margin (%): 40
"""

BAD_TXT = """Item: Resin Keychain - Sale
Sale price: 12.00
Shipping charged: 0
Materials: 5.00
Labor hours: 1
Labor rate ($/h): 10
Actual shipping cost: 4.00
Offsite Ads (none/12/15): 12
Target margin (%): 40
"""


def main():
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    with open(os.path.join(SAMPLES_DIR, "sample_good.txt"),
              "w", encoding="utf-8") as fh:
        fh.write(GOOD_TXT)
    with open(os.path.join(SAMPLES_DIR, "sample_bad.txt"),
              "w", encoding="utf-8") as fh:
        fh.write(BAD_TXT)
    print("samples written")


if __name__ == "__main__":
    main()
