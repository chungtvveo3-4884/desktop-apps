# Shopify Product QA Checker — Microsoft Store listing

## App name
**Shopify Product QA Checker**

## Short description (Store, 1 line)
Check a Shopify products export CSV against 35 rules before you import it — titles, handles, SEO, prices, SKUs, images — and fix the mechanical errors in one click.

## Description
Shopify lets you import hundreds of products at once from a CSV
file — and silently accepts the mistakes in it. A missing price
lists a variant at $0.00. A title over 255 characters fails the row
on import. A handle with a space breaks variant grouping. More than
250 tags, a compare-at price below the price, a barcode that is not
a real GTIN shape, an image URL that is not a URL at all: none of
these are flagged before you hit Import.

Shopify Product QA Checker checks your products_export CSV against
35 rules before you import:

- File: required Title and Handle columns, duplicate headers,
  comma-separated format, data rows present.
- Title and Handle: empty titles, titles over 70 characters
  (Google truncates them) and over 255 (Shopify rejects the row),
  duplicate titles, missing handles, invalid handle slugs,
  one handle carrying two different titles.
- Description and SEO: empty, very short or very long Body HTML,
  broken HTML tags, script/iframe/form content, empty or over-long
  SEO titles (70) and descriptions (160).
- Vendor, Type, Tags: empty fields, more than 250 tags (Shopify's
  limit).
- Price: empty, negative or non-numeric variant prices, compare-at
  prices that are not higher than the price.
- SKU and Barcode: empty or duplicated SKUs, barcodes that are not
  8, 12, 13 or 14 digits.
- Inventory: negative or non-numeric quantities.
- Images: products with no image at all, image URLs that are not
  valid http(s) URLs, the same image on two products, images with
  no alt text.
- Variants and Status: option values with no option name, statuses
  other than Active, Draft or Archived.

The free version checks the 10 core file, title and handle rules
and applies the basic fix. Pro ($9.99 one-time) unlocks all 35
checks, the full auto-fix and batch folder: trim titles and SEO
fields to their limits, normalise handles (and generate a missing
one from the title, exactly as Shopify does on import), dedupe and
cap tags, strip active elements and broken tags from descriptions.
Everything the fixer cannot decide — a missing price, a duplicate
SKU, a compare-at price below the price, an invalid image URL —
stays flagged for you to decide. The app never guesses at your
prices or wording.

The app runs fully offline. Your product files never leave your
computer. No account, no subscription, no Shopify API connection.

## Keywords (7)
Shopify product checker, Shopify CSV, product import checker,
Shopify SEO, seller tools, listing QA, CSV validator

## Category
Productivity + Utilities & tools

## Age rating
Everyone / 3+

## Pricing
Free (Store) — Pro $9.99 one-time, unlocked in-app with an offline
licence key.

## Screenshots (1280x800, in order)
1. `shopify_free_good.png` — Free version, compliant export, all
   10 core checks pass.
2. `shopify_free_bad.png` — Free version, non-compliant export,
   failures highlighted.
3. `shopify_pro_good.png` — Pro version after full auto-fix:
   mechanical issues fixed, remaining issues left for a human
   decision.

## Privacy
The app collects no personal information and runs locally. It reads
and writes only the CSV files the user chooses. It makes no network
requests and does not connect to Shopify.
