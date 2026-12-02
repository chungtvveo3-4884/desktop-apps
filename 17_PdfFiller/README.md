# PDF Form Filler & Signer — Desktop Edition (v1.0)

Fill PDF forms and sign them — offline, on your own computer.

## What it does

1. **Open a PDF with an AcroForm.** The app lists every field by
   name, type (text / checkbox / dropdown) and current value.
2. **Fill values.** Select a field, type a new value (or pick from
   the dropdown / on-off for checkboxes), press "Set value".
3. **Add a signature.** Type your name (rendered as a cursive
   signature in the bundled Dancing Script font) or draw with the
   mouse, save it, then place it on a page (bottom-right,
   bottom-left, bottom-center, top-right, center).
4. **Save filled PDF...** writes a NEW file — the original is never
   overwritten.

## Free vs Pro

| | Free | Pro ($9.99 one-time) |
|---|---|---|
| Fill forms | 3 per calendar month | Unlimited |
| Saved signatures | 1 | Unlimited |
| Batch-folder mode | — | Yes |

Pro is unlocked with an offline licence key (`PDFFILL-` + 8 hex
characters whose digit values sum to a multiple of 16). Keys are
issued manually after purchase. The test key `PDFFILL-00000000`
unlocks Pro in screenshots only — never ship it.

## Honest limits

- **No page preview.** Fields are listed by name, not drawn on the
  page — pypdf cannot render a PDF page to an image. You fill by
  field name, and the app shows each field's page and position.
- **A placed signature is an image, not a certified digital
  signature.** It has no legal digital-signature value.
- **XFA forms (Adobe LiveCycle) are not supported.**
- **Scanned PDFs (no form fields) cannot be filled.**

## Files

- `pdf_filler.py` — engine (list/fill/sign/batch, signature library,
  free usage counter). No GUI, no network.
- `app.py` — tkinter GUI + `--screenshot` demo mode.
- `tests/make_samples.py` — generates the sample PDFs.
- `test_desktop.py` — test suite (run: `python3 test_desktop.py`).
- `samples/` — sample_good.pdf (8-field job application),
  sample_noform.pdf (scanned-style, no fields), sample_xfa.pdf,
  sample_encrypted.pdf, sample_corrupt.pdf.
- `fonts/DancingScript.ttf` — cursive font for typed signatures
  (Dancing Script, SIL Open Font License 1.1, shipped with the app).
- `requirements.txt` — pypdf 7.2.0, reportlab 5.1.3, Pillow 13.0.0.

## Build (Windows, for the Microsoft Store)

Same MSIX kit as the other apps in `00_MSIX_Packaging/` — PyInstaller
`--onefile --windowed`, stage the exe + `samples/` + `fonts/` next
to it, build the MSIX. The app needs `fonts/DancingScript.ttf` at
runtime for typed signatures (it falls back to an italic serif if
the file is missing). `mss` is only needed to take screenshots, not
to run or ship the app.

## Notes for developers

- reportlab 5.1.3 has a bug in `acroForm.choice()`: calling it with
  `options` but no `value` raises `UnboundLocalError` (lbextras).
  `tests/make_samples.py` works around it by passing a `value` that
  is in the option list. This only affects sample generation, not
  the app (the app fills with pypdf).
- Checkbox "on" values vary by PDF (usually `/Yes`, sometimes `/1`,
  `/On`...). The engine reads the field's `/AP /N` appearance keys
  to find the real on-state name instead of assuming `/Yes`.
- `pypdf` sets `/NeedAppearances` when filling — viewers render the
  new values from that flag plus the regenerated appearances.
