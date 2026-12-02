# Offline PDF Toolkit — Desktop Edition (v1.0)

Merge, split, optimize, extract text, rotate, and QA-check PDFs — fully
offline. Built with Python 3 + tkinter + pypdf. No network, no account,
no data leaves the machine.

## Operations

| Operation | Free | Pro ($9.99) |
|---|---|---|
| Merge PDFs into one (in your order) | yes | yes |
| Split: per page / page range / every N pages | yes | yes |
| Info + QA check (P01–P10) | 4 core checks | all 10 checks |
| Optimize (rebuild, strip metadata) | — | yes |
| Extract text to .txt | — | yes |
| Rotate pages 90/180/270 | — | yes |
| Batch-folder mode | — | yes |

## QA checks (P01–P10)

- P01 ERROR — Cannot read PDF (not a PDF or corrupt file)
- P02 ERROR — Password-protected (encrypted)
- P03 WARNING — No extractable text (possibly a scanned PDF)
- P04 WARNING — No document title in metadata
- P05 WARNING — Pages have different sizes
- P06 WARNING — Blank pages found (no text, no images)
- P07 INFO — File is larger than 10 MB
- P08 ERROR — PDF has no pages
- P09 INFO — Old PDF version (before 1.4)
- P10 WARNING — No author in metadata

## Licence

Pro is a one-time $9.99 purchase. After purchase you receive a licence
key by email. Put it in `licence.txt` next to the app (or use
"Enter licence key" in the app). A valid key is `PDFTOOL-` + 8 hex
characters whose digit values sum to a multiple of 16.
Test key: `PDFTOOL-00000000` (never ship this in a release).

## Run

```bash
python3 -m venv venv
venv/bin/pip install -r requirements.txt
venv/bin/python app.py
```

## Tests

```bash
venv/bin/python test_desktop.py   # 66 tests, exit 0 = all pass
```

The suite generates its own sample PDFs (tests/make_samples.py):
`sample_good.pdf` (4 clean pages), `sample_mixed.pdf` (5 pages, one
blank, one odd size), `sample_bad.pdf` (3 blank pages, no metadata),
`sample_big.pdf` (~11 MB), `sample_encrypted.pdf` (password `secret`),
`sample_corrupt.pdf` (not a PDF).

## Honest limits

- Optimize rebuilds the PDF (drops dead objects, strips metadata) but
  does **not** recompress images — pypdf cannot do that. Savings vary
  and may be 0 on already-clean files; the app reports exact
  before/after sizes.
- Encrypted PDFs cannot be processed until opened with a password
  (the app reports them instead of failing silently).
- Text extraction depends on the PDF having a text layer; scanned
  image-only PDFs have no text to extract (P03 flags them).
- Screenshots: `app.py --screenshot out.png [good|bad]` needs `mss`
  and an X server (Xvfb on Linux).

## Files

- `app.py` — tkinter GUI + licence gating + screenshot mode
- `pdf_toolkit.py` — engine: all operations + QA checks
- `tests/make_samples.py` — sample PDF generator
- `test_desktop.py` — 66-test suite
- `samples/` — generated sample PDFs
- `STORE_LISTING.md` — Microsoft Store copy (description, keywords)
- `requirements.txt` — `pypdf==7.2.0`
