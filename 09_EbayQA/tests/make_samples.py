#!/usr/bin/env python3
"""Generate sample listing files for eBay Listing QA Checker tests.

Run from the 09_EbayQA folder:
    python3 tests/make_samples.py
Writes samples/sample_good.txt and samples/sample_bad.txt.
The bad sample plants one violation per check where possible; checks
that need a special shape (empty title, short title, subtitle
boundaries, empty category, empty description, zero photos, no
identifier, missing Brand specific) are built by the test suite
itself.
"""

import os

SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")

GOOD_TXT = """Title: Nike Air Force 1 '07 Mens White Leather Sneakers Size 10 CW2288-111 New In Box
Subtitle: 
Brand: Nike
Category: Men's Shoes > Athletic Shoes
Item Specifics:
Brand: Nike
Model: Air Force 1 '07
Color: White
Size: 10
Style Code: CW2288-111
Material: Leather
Condition: New
MPN: CW2288-111
UPC: Does not apply
Description:
Nike Air Force 1 '07 men's sneakers in white leather.
Size 10, style code CW2288-111, brand new in box.
Includes original laces and box.
Ships from a smoke-free home.
Photos: 8
Photo Longest Side: 1600
Photo Background: white
Photo Text: no
Return Policy: 30-day returns
Handling Time: 1 day
Price: 89.99
"""

BAD_DESCRIPTION = (
    "Brand new Nike Air Force 1 sneakers. "
    "Size 10, white leather, in box with original laces. "
    "Never worn, from a smoke-free home. "
    "Buy now, visit www.example.com for more pictures or call "
    "555-123-4567 anytime. "
    "<script>alert('x')</script> Also fits Ford Mustang owners who "
    "love sneakers. "
    "Don't miss out on this amazing offer, this is the best deal you "
    "will find anywhere and you will love these shoes so much that "
    "you will never want to take them off your feet ever again. "
    "Grab them before they are gone for good, because once this pair "
    "sells there will not be another one like it at this price."
)

BAD_TXT = f"""Title: NIKE L@@K!!! BEST AIR FORCE 1 SNEAKERS FOR MEN BETTER THAN ADIDAS? FORD MUSTANG SHOES SNEAKERS SNEAKERS
Subtitle: Nike Air Force 1 Sneakers Men Shoes Size 10 Better Than Adidas
Brand: Nike
Category: Men's Shoes > Athletic Shoes
Item Specifics:
Brand: Nike
Size: 
Color: N/A
UPC: Does not apply
Description:
{BAD_DESCRIPTION}
Photos: 1
Photo Longest Side: 400
Photo Background: other
Photo Text: yes
Return Policy: no
Handling Time: no
Price: 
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
    print(f"Good title: {len(GOOD_TXT.splitlines()[0][7:])} chars")
    print(f"Bad title: {len(BAD_TXT.splitlines()[0][7:])} chars")
    print(f"Bad subtitle: "
          f"{len(BAD_TXT.splitlines()[1][10:])} chars")
    print(f"Bad description: {len(BAD_DESCRIPTION)} chars, "
          f"{BAD_DESCRIPTION.count(chr(10))} line breaks")


if __name__ == "__main__":
    main()
