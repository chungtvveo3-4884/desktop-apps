# CSV Splitter & Cleaner — Microsoft Store listing

## App name
**CSV Splitter & Cleaner**

## Short description (Store, 1 line)
Split large product CSVs into import-sized chunks and clean them — fix encoding, remove duplicates, check required columns for Shopify, Etsy and Amazon.

## Description
Seller product files grow fast: a few thousand rows exported from
one shop, then the next import fails — the file is too big, rows
are duplicated, accents are broken ("Cà phê" shows as "CÃ  phÃª"),
columns are missing, and nobody knows which rows are safe to
upload.

CSV Splitter & Cleaner checks a product CSV against 12 rules
before you import it, then cleans and splits it in one click:

- Encoding: UTF-8, UTF-8 with BOM, or Windows-1252 (the encoding
  Excel historically writes) — re-encoded as clean UTF-8.
- Mojibake: broken accents from UTF-8 read as Windows-1252 are
  repaired ("CÃ  phÃª" back to "Cà phê").
- Duplicates: removed by SKU, first copy kept (Pro).
- Required columns per marketplace: Shopify needs Title, Vendor,
  Type; Etsy needs title, price, quantity; Amazon needs SKU,
  Title, Price.
- Structure: empty rows and empty columns dropped, headers
  de-duplicated, short rows padded, long rows trimmed, extra
  whitespace removed, delimiter auto-detected (comma, semicolon,
  tab, pipe).
- Splitting: the cleaned file is written out as import-sized
  chunks — Shopify 1,000 rows, Etsy 250, Amazon 1,000, Generic
  1,000 — each with the header repeated.

The free version handles 1 file at a time up to 500 rows with the
Generic preset (250-row chunks) and the 6 core checks. Pro ($9.99
one-time) unlocks all 12 checks, all marketplace presets,
duplicate removal, batch folder processing and unlimited rows.

Honest limits: the app reads CSV and TSV only — no Excel (.xlsx)
files in v1.0. It never changes the content of a cell (prices,
descriptions and titles stay exactly as typed, apart from
whitespace and mojibake repair) and it never invents a missing
value, a missing column or a SKU — anything it cannot decide
stays flagged for you to fill in.

The app runs fully offline. Your files never leave your computer.
No account, no subscription.

## Keywords (7)
CSV splitter, split CSV file, CSV cleaner, Shopify CSV, Etsy CSV,
fix CSV encoding, seller tools

## Category
Productivity + Utilities & tools

## Age rating
Everyone / 3+

## Pricing
Free (Store) — Pro $9.99 one-time, unlocked in-app with an offline
licence key.

## Screenshots (1280x800, in order)
1. `csvsplit_free_good.png` — Free version, clean 8-row file, all
   6 core checks pass.
2. `csvsplit_free_bad.png` — Free version, messy 320-row file:
   BOM, mojibake, duplicates, empty row/column, whitespace.
3. `csvsplit_pro_good.png` — Pro version after full clean & split
   (Shopify preset, 250-row chunks): 2 chunk files written, only
   the missing Vendor column and one empty Title cell left for a
   human decision.

## Privacy
The app collects no personal information and runs locally. It reads
and writes only the CSV/TSV files the user chooses. It makes no
network requests.
