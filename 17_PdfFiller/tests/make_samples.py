#!/usr/bin/env python3
"""Generate sample PDFs for the PDF Form Filler & Signer test suite.

- sample_good.pdf: a 2-page job-application form (8 AcroForm fields:
  6 text, 1 checkbox, 1 dropdown), built with reportlab.
- sample_noform.pdf: plain text, no form fields (scanned-style).
- sample_xfa.pdf: minimal hand-built PDF whose AcroForm carries an
  /XFA entry (Adobe LiveCycle form) — for the unsupported-form path.
- sample_encrypted.pdf: sample_good.pdf encrypted (password 'secret').
- sample_corrupt.pdf: plain text with a .pdf name.

Run:  python3 tests/make_samples.py
Output: samples/*.pdf

NOTE: reportlab 5.1.3 has a bug in acroForm.choice() — calling it
with options but no value raises UnboundLocalError (lbextras). The
workaround used here is to pass a value that is in the option list.
"""

import os

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(os.path.dirname(HERE), "samples")


def make_good(path):
    from reportlab.lib.pagesizes import LETTER
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(path, pagesize=LETTER)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(72, 750, "Job Application Form")
    c.setFont("Helvetica", 11)
    f = c.acroForm
    rows = [
        ("Full name:", "full_name", 700),
        ("Email:", "email", 660),
        ("Phone:", "phone", 620),
        ("Date of birth (DD/MM/YYYY):", "date_of_birth", 580),
    ]
    for label, name, y in rows:
        c.drawString(72, y + 5, label)
        f.textfield(name=name, x=230, y=y, width=300, height=20,
                    fontSize=11)
    c.drawString(72, 545, "I agree to the terms and conditions.")
    f.checkbox(name="agree_terms", x=330, y=540, size=15,
               buttonStyle="check")
    c.drawString(72, 505, "Country:")
    f.choice(name="country", x=230, y=500, width=200, height=20,
             value="USA", options=["USA", "Canada", "UK", "Vietnam",
                                   "Australia"])
    c.drawString(72, 460, "Signature: ______________________  (page 2 has "
                 "a second text field)")
    c.showPage()
    c.setFont("Helvetica-Bold", 16)
    c.drawString(72, 750, "Additional Information")
    c.setFont("Helvetica", 11)
    c.drawString(72, 705, "Comments:")
    f.textfield(name="comments", x=72, y=660, width=468, height=20,
                fontSize=11)
    c.drawString(72, 625, "Reference name:")
    f.textfield(name="reference_name", x=230, y=620, width=300, height=20,
                fontSize=11)
    c.showPage()
    c.save()


def make_noform(path):
    from reportlab.lib.pagesizes import LETTER
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(path, pagesize=LETTER)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(72, 750, "Scanned-style document (no form fields)")
    c.setFont("Helvetica", 11)
    c.drawString(72, 720, "This page looks like a form, but it has no")
    c.drawString(72, 700, "AcroForm fields — a scanned paper form would")
    c.drawString(72, 680, "look exactly like this to the app.")
    c.showPage()
    c.drawString(72, 750, "Second page, still no fields.")
    c.showPage()
    c.save()


def _esc(text):
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_xfa(path):
    """Hand-built minimal PDF: Catalog -> Pages -> Page, plus an
    AcroForm dict with /Fields [] and /XFA [stream]. pypdf parses
    it; get_fields() returns nothing, and the /XFA entry is what the
    engine detects."""
    xfa_xml = (b'<?xml version="1.0" encoding="UTF-8"?>\n'
               b'<xdp:xdp xmlns:xdp="http://ns.adobe.com/xdp/">'
               b'<template></template></xdp:xdp>')
    objects = {
        1: b"<< /Type /Catalog /Pages 2 0 R /AcroForm 5 0 R >>",
        2: b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        3: (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> "
            b"/Contents 6 0 R >>"),
        4: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        5: b"<< /Fields [] /XFA [6 0 R] >>",
        6: (f"<< /Length {len(xfa_xml)} >>\nstream\n".encode()
            + xfa_xml + b"\nendstream"),
    }
    # Page contents object 7 (simple text line).
    stream = b"BT /F1 24 Tf 72 720 Td (XFA form sample) Tj ET"
    objects[7] = (f"<< /Length {len(stream)} >>\nstream\n".encode()
                  + stream + b"\nendstream")
    objects[3] = (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                  b"/Resources << /Font << /F1 4 0 R >> >> "
                  b"/Contents 7 0 R >>")
    out = bytearray(b"%PDF-1.4\n")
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
    out += (f"trailer\n<< /Size {max_obj + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n").encode()
    with open(path, "wb") as fh:
        fh.write(bytes(out))


def main():
    os.makedirs(SAMPLES, exist_ok=True)
    make_good(os.path.join(SAMPLES, "sample_good.pdf"))
    make_noform(os.path.join(SAMPLES, "sample_noform.pdf"))
    make_xfa(os.path.join(SAMPLES, "sample_xfa.pdf"))
    from pypdf import PdfReader, PdfWriter
    reader = PdfReader(os.path.join(SAMPLES, "sample_good.pdf"))
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt("secret")
    with open(os.path.join(SAMPLES, "sample_encrypted.pdf"), "wb") as f:
        writer.write(f)
    with open(os.path.join(SAMPLES, "sample_corrupt.pdf"), "w") as f:
        f.write("This is not a PDF file at all.\nJust some text.\n")
    print("Samples written to", SAMPLES)
    for name in sorted(os.listdir(SAMPLES)):
        print(f"  {name}  {os.path.getsize(os.path.join(SAMPLES, name)):,} bytes")


if __name__ == "__main__":
    main()
