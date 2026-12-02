#!/usr/bin/env python3
"""Generate sample listing files for Amazon Listing QA Checker tests.

Run from the 08_AmazonQA folder:
    python3 tests/make_samples.py
Writes samples/sample_good.txt and samples/sample_bad.txt.
The bad sample plants one violation per check where possible; checks
that need a special shape (too few bullets, over-long description,
empty description, over-long brand, empty brand, title over 200)
are built by the test suite itself.
"""

import os

SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")

GOOD_TXT = """Title: Northvale Insulated Water Bottle, 32 oz Stainless Steel, Leak-Proof Lid
Brand: Northvale
Item Highlights: Double-wall vacuum insulation, BPA-free lid, fits most car cup holders
Bullets:
- Stainless Steel Body: 18/8 steel with a powder-coated finish; dishwasher-safe lid
- Capacity: Holds 32 oz; marked at every 8 oz
- Double-Wall Insulation: Keeps drinks cold for 24 hours
- Leak-Proof Lid: Twist cap seals tight in any bag
- Fits Most Cup Holders: Slim base slides into car holders
Description:
Insulated stainless steel water bottle with a leak-proof twist lid. Double-wall vacuum insulation keeps drinks cold for 24 hours. Holds 32 oz and fits most car cup holders. Dishwasher safe.
Search Terms: hydration flask gym school hiking thermos
Media: no
"""

LONG_BULLET = (
    "This bullet is far too long for Amazon because it keeps going and "
    "going with filler words about the product and its amazing features "
    "and benefits and uses and materials and warranty and packaging and "
    "shipping and returns and even more words here just to push it well "
    "past the two hundred and fifty five character limit Amazon sets"
)

BAD_TXT = f"""Title: BEST SELLER!!! NORTHVALE WATER BOTTLE WATER BOTTLE FOR KIDS WATER BOTTLE FOR GYM - FREE SHIPPING
Brand: Northvale
Item Highlights: Insulated water bottle with double-wall vacuum insulation, BPA-free lid, fits most car cup holders and keeps drinks cold for 24 hours straight
Bullets:
- ✅ ECO-FRIENDLY bottle, full refund if not satisfied!
- Best bottle on Amazon, better than other brands
- short
- {LONG_BULLET}
- Buy at www.example.com or call 555-123-4567
- N/A
- Best bottle on Amazon, better than other brands
- lowercase start, no capital at all.
- Steel™ body with © design

Description:
Visit www.example.com for more <b>details</b> and call us any time!
Search Terms: water bottle, water bottle, the best bottle for the gym, Northvale bottle, hiking camping outdoor travel adventure sports fitness school kitchen home office garden tools fishing hunting running cycling swimming yoga pilates crossfit weightlifting backpacking trekking climbing sailing surfing skiing snowboarding
Media: no
"""

FILES = {
    "sample_good.txt": GOOD_TXT,
    "sample_bad.txt": BAD_TXT,
}


def main():
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    for name, content in FILES.items():
        path = os.path.join(SAMPLES_DIR, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
        print(f"Wrote {path} ({len(content.encode('utf-8'))} bytes)")


if __name__ == "__main__":
    main()
