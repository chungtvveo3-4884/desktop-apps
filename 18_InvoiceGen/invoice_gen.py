#!/usr/bin/env python3
"""Offline Invoice Generator — engine (v1.0).

Customers + invoices stored in local JSON (no cloud, no account).
One invoice = one currency, one flat tax rate (no compound tax,
no per-region tax rules, no recurring invoices, no expenses/stock).
Money is Decimal, rounded half-up to the currency's minor unit.

Invoice numbers auto-increment: INV-0001, INV-0002, ...
Free: 3 invoices per calendar month. Pro ($9.99 one-time, offline
licence key): unlimited invoices + extra PDF templates + batch
export. Key: INVOICE- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): INVOICE-00000000.

PDF export uses reportlab (platypus): real tables, wrapped text,
three templates (classic / modern / minimal).
"""

import json
import os
import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

# ---------------------------------------------------------------- money
CURRENCIES = {
    "USD": {"symbol": "$", "decimals": 2},
    "EUR": {"symbol": "\u20ac", "decimals": 2},
    "GBP": {"symbol": "\u00a3", "decimals": 2},
    "AUD": {"symbol": "A$", "decimals": 2},
    "CAD": {"symbol": "C$", "decimals": 2},
    "JPY": {"symbol": "\u00a5", "decimals": 0},
    "VND": {"symbol": "\u20ab", "decimals": 0},
}

FREE_INVOICES_PER_MONTH = 3
KEY_PREFIX = "INVOICE-"
KEY_RE = re.compile(r"^INVOICE-[0-9A-F]{8}$")


def validate_key(key):
    """Offline licence key: INVOICE- + 8 hex, digit-sum mod 16 == 0."""
    key = (key or "").strip().upper()
    if not KEY_RE.match(key):
        return False
    return sum(int(ch, 16) for ch in key.split("-")[1]) % 16 == 0


def to_decimal(value):
    """Parse anything money-like into a Decimal; bad input -> None."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    if isinstance(value, str):
        text = value.strip().replace(",", "").replace("$", "")
        if not text:
            return None
        try:
            return Decimal(text)
        except InvalidOperation:
            return None
    return None


def money(value, currency="USD"):
    """Round a Decimal to the currency's minor unit (half-up)."""
    decimals = CURRENCIES.get(currency, CURRENCIES["USD"])["decimals"]
    quantum = Decimal("1") if decimals == 0 else Decimal("0.01")
    dec = to_decimal(value)
    if dec is None:
        return Decimal("0.00") if decimals else Decimal("0")
    return dec.quantize(quantum, rounding=ROUND_HALF_UP)


def format_money(value, currency="USD"):
    """'$1,234.56' / '1.234.567 ₫' — symbol + thousands separators."""
    info = CURRENCIES.get(currency, CURRENCIES["USD"])
    dec = money(value, currency)
    decimals = info["decimals"]
    text = f"{dec:,.{decimals}f}"
    symbol = info["symbol"]
    if currency in ("VND", "JPY"):
        return f"{text} {symbol}"
    return f"{symbol}{text}"


# ---------------------------------------------------------------- store
def blank_business():
    return {"name": "", "email": "", "address": "", "phone": "",
            "logo_text": "", "signature_text": ""}


def blank_customer():
    return {"id": "", "name": "", "email": "", "address": ""}


def blank_item():
    return {"description": "", "qty": "1", "unit_price": "0.00",
            "tax_rate": "0"}


def blank_invoice():
    today = date.today()
    return {"number": "", "date": today.isoformat(),
            "due_date": (today + timedelta(days=30)).isoformat(),
            "customer_id": "", "currency": "USD", "tax_rate": "0",
            "items": [], "notes": "", "status": "Unpaid",
            "template": "classic"}


def blank_store():
    return {"business": blank_business(), "customers": [],
            "invoices": [], "next_number": 1, "next_customer": 1}


def next_invoice_number(store):
    """INV-0001, INV-0002, ... — does NOT advance the counter."""
    return f"INV-{int(store.get('next_number', 1)):04d}"


def add_customer(store, name, email="", address=""):
    """Append a customer; returns the customer dict (with id)."""
    cid = f"C{int(store.get('next_customer', 1)):03d}"
    store["next_customer"] = int(store.get("next_customer", 1)) + 1
    customer = {"id": cid, "name": name.strip(), "email": email.strip(),
                "address": address.strip()}
    store.setdefault("customers", []).append(customer)
    return customer


def get_customer(store, customer_id):
    for customer in store.get("customers", []):
        if customer.get("id") == customer_id:
            return customer
    return None


def delete_customer(store, customer_id):
    """Refuse to delete a customer that has invoices (data integrity)."""
    for inv in store.get("invoices", []):
        if inv.get("customer_id") == customer_id:
            return False, "Customer has invoices — cannot delete."
    before = len(store.get("customers", []))
    store["customers"] = [c for c in store.get("customers", [])
                          if c.get("id") != customer_id]
    return (len(store["customers"]) < before), ""


def create_invoice(store, customer_id, currency="USD", tax_rate="0",
                   items=None, notes="", inv_date=None, due_date=None):
    """Build a new invoice with the next auto number and advance it."""
    inv = blank_invoice()
    inv["number"] = next_invoice_number(store)
    store["next_number"] = int(store.get("next_number", 1)) + 1
    inv["customer_id"] = customer_id
    inv["currency"] = currency if currency in CURRENCIES else "USD"
    inv["tax_rate"] = str(to_decimal(tax_rate) or Decimal("0"))
    if inv_date:
        inv["date"] = inv_date
    if due_date:
        inv["due_date"] = due_date
    else:
        d = date.fromisoformat(inv["date"])
        inv["due_date"] = (d + timedelta(days=30)).isoformat()
    for item in (items or []):
        inv["items"].append(normalise_item(item, inv["tax_rate"]))
    inv["notes"] = notes
    store.setdefault("invoices", []).append(inv)
    return inv


def normalise_item(item, invoice_tax_rate=None):
    """Coerce one line item; its tax rate follows the invoice rate."""
    qty = to_decimal(item.get("qty", "1"))
    price = to_decimal(item.get("unit_price", "0"))
    rate = to_decimal(item.get("tax_rate", invoice_tax_rate or "0"))
    return {"description": str(item.get("description", "")).strip(),
            "qty": str(qty if qty is not None else Decimal("1")),
            "unit_price": str(money(price if price is not None
                                    else Decimal("0"))),
            "tax_rate": str(rate if rate is not None else Decimal("0"))}


def set_invoice_tax_rate(inv, rate):
    """One flat tax rate per invoice — changing it updates all lines."""
    dec = to_decimal(rate)
    if dec is None:
        return False
    inv["tax_rate"] = str(dec)
    for item in inv.get("items", []):
        item["tax_rate"] = str(dec)
    return True


# ---------------------------------------------------------------- totals
def line_amount(item):
    qty = to_decimal(item.get("qty", "1")) or Decimal("0")
    price = to_decimal(item.get("unit_price", "0")) or Decimal("0")
    return qty * price


def line_tax(item, currency="USD"):
    rate = to_decimal(item.get("tax_rate", "0")) or Decimal("0")
    return money(line_amount(item) * rate / Decimal("100"), currency)


def invoice_totals(inv):
    """{'subtotal', 'tax', 'total'} — tax is flat, per line, no
    tax-on-tax. All values are Decimal rounded to the currency."""
    currency = inv.get("currency", "USD")
    subtotal = Decimal("0")
    tax = Decimal("0")
    for item in inv.get("items", []):
        subtotal += money(line_amount(item), currency)
        tax += line_tax(item, currency)
    subtotal = money(subtotal, currency)
    tax = money(tax, currency)
    return {"subtotal": subtotal, "tax": tax,
            "total": money(subtotal + tax, currency)}


# ---------------------------------------------------------------- validation
def validate_invoice(inv, store=None):
    """Return a list of error strings (empty = valid)."""
    errors = []
    if not inv.get("number"):
        errors.append("Invoice number is missing.")
    if not inv.get("customer_id"):
        errors.append("No customer selected.")
    elif store is not None and get_customer(store,
                                            inv["customer_id"]) is None:
        errors.append("Selected customer does not exist.")
    if not inv.get("items"):
        errors.append("Invoice has no line items.")
    for i, item in enumerate(inv.get("items", []), 1):
        if not item.get("description"):
            errors.append(f"Line {i}: description is empty.")
        qty = to_decimal(item.get("qty"))
        if qty is None or qty <= 0:
            errors.append(f"Line {i}: quantity must be above 0.")
        price = to_decimal(item.get("unit_price"))
        if price is None or price < 0:
            errors.append(f"Line {i}: unit price cannot be negative.")
        rate = to_decimal(item.get("tax_rate"))
        if rate is None or rate < 0 or rate > 100:
            errors.append(f"Line {i}: tax rate must be 0–100%.")
    try:
        d = date.fromisoformat(inv.get("date", ""))
        due = date.fromisoformat(inv.get("due_date", ""))
        if due < d:
            errors.append("Due date is before the invoice date.")
    except ValueError:
        errors.append("Invoice date or due date is not a valid date.")
    if inv.get("currency") not in CURRENCIES:
        errors.append("Unknown currency.")
    rates = {str(to_decimal(it.get("tax_rate", "0")) or Decimal("0"))
             for it in inv.get("items", [])}
    if len(rates) > 1:
        errors.append("All lines must share one tax rate per invoice.")
    return errors


def invoices_in_month(store, year, month):
    """How many invoices have an invoice date in the given month."""
    count = 0
    for inv in store.get("invoices", []):
        try:
            d = date.fromisoformat(inv.get("date", ""))
        except ValueError:
            continue
        if d.year == year and d.month == month:
            count += 1
    return count


def free_limit_reached(store, inv_date=None):
    """Free plan: 3 invoices per calendar month (of the invoice date)."""
    d = date.fromisoformat(inv_date) if inv_date else date.today()
    used = invoices_in_month(store, d.year, d.month)
    return used >= FREE_INVOICES_PER_MONTH, used


# ---------------------------------------------------------------- JSON I/O
def _json_default(obj):
    if isinstance(obj, Decimal):
        return str(obj)
    raise TypeError(f"not serialisable: {type(obj)!r}")


def save_store(store, path):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(store, fh, ensure_ascii=False, indent=2,
                  default=_json_default)


def load_store(path):
    """Load a store file; missing/corrupt file -> a blank store."""
    if not os.path.exists(path):
        return blank_store()
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError, ValueError):
        return blank_store()
    store = blank_store()
    store.update({k: v for k, v in data.items() if k in store})
    store["business"] = {**blank_business(),
                         **data.get("business", {})}
    return store


# ---------------------------------------------------------------- PDF
TEMPLATES = ("classic", "modern", "minimal")
FREE_TEMPLATES = ("classic",)


def export_pdf(inv, customer, business, path, template="classic"):
    """Render the invoice to a real PDF with reportlab. Returns path."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (Paragraph, SimpleDocTemplate,
                                    Spacer, Table, TableStyle)

    if template not in TEMPLATES:
        template = "classic"
    currency = inv.get("currency", "USD")
    totals = invoice_totals(inv)
    biz = business or {}
    cust = customer or {"name": "(no customer)", "email": "",
                        "address": ""}

    accent = colors.HexColor("#1f4e79")
    light = colors.HexColor("#dbe7f3")
    if template == "modern":
        accent = colors.HexColor("#0e7490")
        light = colors.HexColor("#cffafe")
    elif template == "minimal":
        accent = colors.HexColor("#444444")
        light = colors.HexColor("#eeeeee")

    title_style = ParagraphStyle("t", fontName="Helvetica-Bold",
                                 fontSize=22, leading=26,
                                 textColor=accent)
    h_style = ParagraphStyle("h", fontName="Helvetica-Bold",
                             fontSize=11, leading=14)
    body = ParagraphStyle("b", fontName="Helvetica", fontSize=10,
                          leading=14)
    small = ParagraphStyle("s", fontName="Helvetica", fontSize=9,
                           leading=12, textColor=colors.HexColor("#555555"))
    right = ParagraphStyle("r", fontName="Helvetica", fontSize=10,
                           leading=14, alignment=2)
    right_b = ParagraphStyle("rb", fontName="Helvetica-Bold",
                             fontSize=11, leading=14, alignment=2)
    cell = ParagraphStyle("c", fontName="Helvetica", fontSize=9.5,
                          leading=12)
    cell_h = ParagraphStyle("ch", fontName="Helvetica-Bold",
                            fontSize=9.5, leading=12,
                            textColor=colors.white)

    def p(text, style=body):
        return Paragraph(text or "", style)

    def money_cell(value):
        return Paragraph(format_money(value, currency), right)

    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=18 * mm,
                            rightMargin=18 * mm, topMargin=16 * mm,
                            bottomMargin=16 * mm,
                            title=f"Invoice {inv.get('number', '')}",
                            author=biz.get("name", ""))
    story = []

    logo = (biz.get("logo_text") or "").strip()
    header_left = ([p(f"<b>{logo}</b>", title_style)] if logo else
                   [p(f"<b>{biz.get('name') or 'INVOICE'}</b>",
                      title_style)])
    if biz.get("name") and logo:
        header_left.append(p(biz["name"], h_style))
    for field in ("email", "address", "phone"):
        if biz.get(field):
            header_left.append(p(biz[field], small))
    header = Table([[header_left,
                     [p("INVOICE", title_style),
                      p(f"<b>{inv.get('number', '')}</b>", h_style),
                      p(f"Date: {inv.get('date', '')}", body),
                      p(f"Due: {inv.get('due_date', '')}", body),
                      p(f"Status: {inv.get('status', 'Unpaid')}",
                        body)]]],
                   colWidths=[95 * mm, 62 * mm])
    header.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("LINEBELOW", (0, 0), (-1, 0), 1.2, accent),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(header)
    story.append(Spacer(1, 6 * mm))
    story.append(p("<b>Bill to</b>", h_style))
    bill_lines = [f"<b>{cust.get('name', '')}</b>"]
    for field in ("email", "address"):
        if cust.get(field):
            bill_lines.append(cust[field])
    story.append(p("<br/>".join(bill_lines), body))
    story.append(Spacer(1, 6 * mm))

    rows = [[Paragraph("Description", cell_h), Paragraph("Qty", cell_h),
             Paragraph("Unit price", cell_h),
             Paragraph("Tax", cell_h), Paragraph("Amount", cell_h)]]
    for item in inv.get("items", []):
        amt = money(line_amount(item), currency)
        rows.append([Paragraph(item.get("description", ""), cell),
                     Paragraph(str(to_decimal(item.get("qty", "1"))),
                               right),
                     Paragraph(format_money(
                         to_decimal(item.get("unit_price", "0")),
                         currency), right),
                     Paragraph(f"{item.get('tax_rate', '0')}%", right),
                     Paragraph(format_money(amt, currency), right)])
    table = Table(rows, colWidths=[72 * mm, 16 * mm, 26 * mm, 14 * mm,
                                   29 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), accent),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#bbbbbb")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#f6f6f6")]),
    ]))
    story.append(table)
    story.append(Spacer(1, 4 * mm))

    totals_rows = [
        ["Subtotal", format_money(totals["subtotal"], currency)],
        [f"Tax ({inv.get('tax_rate', '0')}%)",
         format_money(totals["tax"], currency)],
        ["Total", format_money(totals["total"], currency)],
    ]
    ttab = Table([[Paragraph(r[0], right),
                   Paragraph(r[1], right_b if r[0] == "Total" else right)]
                  for r in totals_rows],
                 colWidths=[120 * mm, 37 * mm])
    ttab.setStyle(TableStyle([
        ("LINEABOVE", (0, 2), (-1, 2), 1.2, accent),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(ttab)

    if inv.get("notes"):
        story.append(Spacer(1, 6 * mm))
        story.append(p("<b>Notes</b>", h_style))
        story.append(p(inv["notes"], body))
    sig = (biz.get("signature_text") or "").strip()
    if sig:
        story.append(Spacer(1, 10 * mm))
        story.append(p(f"Signed: {sig}", body))
    story.append(Spacer(1, 10 * mm))
    story.append(p("Thank you for your business. This invoice was "
                   "created offline — no data leaves your computer.",
                   small))
    doc.build(story)
    return path


def batch_export(store, folder, template="classic"):
    """Export every invoice to PDF in `folder`. Returns [paths]."""
    os.makedirs(folder, exist_ok=True)
    paths = []
    for inv in store.get("invoices", []):
        cust = get_customer(store, inv.get("customer_id")) or {}
        out = os.path.join(folder, f"{inv.get('number', 'INV')}.pdf")
        export_pdf(inv, cust, store.get("business", {}), out, template)
        paths.append(out)
    return paths
