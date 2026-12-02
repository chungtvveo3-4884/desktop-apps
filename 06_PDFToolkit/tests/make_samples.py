#!/usr/bin/env python3
"""Generate sample PDFs for the Offline PDF Toolkit test suite.

Writes minimal but VALID PDFs by hand (no external generator needed):
each page is a Helvetica text line, with correct xref offsets.
Run:  python3 tests/make_samples.py
Output: samples/*.pdf
"""

import os

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(os.path.dirname(HERE), "samples")


def _esc(text):
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_pdf(path, pages, title=None, author=None, version="1.4"):
    """pages: list of dicts {text, width, height} (text may be '').
    Writes a valid PDF with a correct xref table."""
    n = len(pages)
    # Object numbers: 1 Catalog, 2 Pages, 3 Font, then per page i:
    #   4+2i Page, 5+2i Contents. Info object last (if metadata given).
    info_obj = 4 + 2 * n if (title or author) else None
    objects = {}

    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(n))
    objects[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[2] = (f"<< /Type /Pages /Kids [{kids}] /Count {n} >>").encode()
    objects[3] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    for i, pg in enumerate(pages):
        w, h = pg.get("width", 612), pg.get("height", 792)
        objects[4 + 2 * i] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {w} {h}] "
            f"/Resources << /Font << /F1 3 0 R >> >> "
            f"/Contents {5 + 2 * i} 0 R >>"
        ).encode()
        text = pg.get("text", "")
        stream = f"BT /F1 24 Tf 72 720 Td ({_esc(text)}) Tj ET".encode()
        objects[5 + 2 * i] = (
            f"<< /Length {len(stream)} >>\nstream\n".encode()
            + stream + b"\nendstream"
        )
    if info_obj:
        parts = []
        if title:
            parts.append(f"/Title ({_esc(title)})")
        if author:
            parts.append(f"/Author ({_esc(author)})")
        objects[info_obj] = ("<< " + " ".join(parts) + " >>").encode()

    out = bytearray()
    out += f"%PDF-{version}\n".encode()
    offsets = {}
    for num in sorted(objects):
        offsets[num] = len(out)
        out += f"{num} 0 obj\n".encode() + objects[num] + b"\nendobj\n"
    xref_pos = len(out)
    max_obj = max(objects)
    out += f"xref\n0 {max_obj + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for num in range(1, max_obj + 1):
        out += f"{offsets[num]:010d} 00000 n \n".encode()
    trailer = f"trailer\n<< /Size {max_obj + 1} /Root 1 0 R"
    if info_obj:
        trailer += f" /Info {info_obj} 0 R"
    trailer += f" >>\nstartxref\n{xref_pos}\n%%EOF\n"
    out += trailer.encode()
    with open(path, "wb") as f:
        f.write(bytes(out))


def main():
    os.makedirs(SAMPLES, exist_ok=True)
    # Good: 4 uniform pages, text, title + author.
    make_pdf(os.path.join(SAMPLES, "sample_good.pdf"),
             [{"text": f"Good sample, page {i}"} for i in range(1, 5)],
             title="Good Sample PDF", author="QA Bot")
    # Mixed: 5 pages — one blank, one different size, no author.
    make_pdf(os.path.join(SAMPLES, "sample_mixed.pdf"),
             [{"text": "Mixed page 1"},
              {"text": ""},
              {"text": "Mixed page 3", "width": 300, "height": 400},
              {"text": "Mixed page 4"},
              {"text": "Mixed page 5"}],
             title="Mixed Sample PDF")
    # Bad: 3 blank pages, no metadata at all.
    make_pdf(os.path.join(SAMPLES, "sample_bad.pdf"),
             [{"text": ""}, {"text": ""}, {"text": ""}])
    # Big: one page whose text line is ~11 MB (for the >10 MB check).
    big = os.path.join(SAMPLES, "sample_big.pdf")
    make_pdf(big, [{"text": "Big sample " + "x" * (11 * 1024 * 1024)}])
    # Encrypted: build with pypdf (user password 'secret').
    from pypdf import PdfReader, PdfWriter
    reader = PdfReader(os.path.join(SAMPLES, "sample_good.pdf"))
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt("secret")
    with open(os.path.join(SAMPLES, "sample_encrypted.pdf"), "wb") as f:
        writer.write(f)
    # Corrupt: plain text with a .pdf name.
    with open(os.path.join(SAMPLES, "sample_corrupt.pdf"), "w") as f:
        f.write("This is not a PDF file at all.\nJust some text.\n")
    print("Samples written to", SAMPLES)
    for name in sorted(os.listdir(SAMPLES)):
        print(f"  {name}  {os.path.getsize(os.path.join(SAMPLES, name)):,} bytes")


if __name__ == "__main__":
    main()
