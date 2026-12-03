#!/usr/bin/env python3
"""Multi-Platform Year-End Sales & Tax Summary — engine (v1.0).

Reads seller CSV exports from Etsy, Amazon, eBay and Shopify and
produces one year-end summary: gross sales, platform fees, refunds,
sales tax collected by the marketplace, net received — per platform,
per month, and in total — plus a 1099-K reconciliation and a
Schedule C line mapping the seller can hand to an accountant.

Federal 1099-K threshold for tax year 2026 (verified 03/12/2026,
IRS Fact Sheet 2025-08 / OBBBA §70432): a platform files Form
1099-K only when gross payments are MORE than $20,000 AND there
are MORE than 200 transactions. The old $600 threshold was repealed
retroactively and never took effect — do not use it. Several states
have lower thresholds (see STATE_1099K below); check the state
revenue department before each filing season, because state rules
change and some sources conflict (Vermont/Maryland/Virginia).

What the numbers MEAN (read before trusting them):
- gross_sales: item prices only, before fees, shipping or tax.
- shipping_charged: shipping the buyer paid (part of gross receipts).
- tax_collected: sales tax the MARKETPLACE collected and remits
  (marketplace facilitator tax). It is NOT seller income and is
  excluded from net_received — but it IS part of the gross amount
  a platform reports on Form 1099-K.
- fees: every platform fee taken (transaction, payment processing,
  listing, ads, FBA, final value). Fee refunds (e.g. Amazon refunds
  the referral fee on a refunded order) reduce the fee total.
- refunds: amounts returned to buyers (shown as a positive total;
  they reduce gross receipts on Schedule C line 2).
- net_received: gross_sales + shipping_charged - fees - refunds.
  (tax_collected excluded: the platform remits it, the seller never
  keeps it.)
- est_1099k_gross: gross_sales + shipping_charged + tax_collected
  - refunds. This is the app's best estimate of what a platform
  reports on Form 1099-K. Platforms differ in detail (timing,
  refunds, multi-shop), so the app asks the seller to type the
  actual 1099-K figure and shows the difference — never trust the
  estimate blindly.

NOT tax advice: this app only aggregates the seller's own CSV
numbers. It does not compute taxable income, does not compute
COGS (the seller enters it), and does not know the seller's state
or filing status. Take the PDF to an accountant.

Money is Decimal, rounded half-up to the cent, per line.
"""

import csv
import os
import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")
KEY_PREFIX = "YEAREND-"
KEY_RE = re.compile(r"^YEAREND-[0-9A-F]{8}$")

PLATFORMS = ("etsy", "amazon", "ebay", "shopify")
PLATFORM_NAMES = {
    "etsy": "Etsy",
    "amazon": "Amazon",
    "ebay": "eBay",
    "shopify": "Shopify",
}

# Federal 1099-K threshold, tax year 2026 (OBBBA §70432, IRS FS-2025-08).
FEDERAL_1099K_GROSS = Decimal("20000")
FEDERAL_1099K_TXNS = 200

# Lower state 1099-K thresholds, verified 03/12/2026 against
# Stripe/Whatnot/Kickstarter/Wave state tables and comped.io's
# state-source review (Nov 2026). VT/MD/VA conflict: their statutes
# track the federal 1099-MISC threshold, which OBBBA raised to
# $2,000 for 2026 payments — but the platforms still list $600 and
# no state department has confirmed $2,000. We show the platform
# figure and flag the conflict honestly.
STATE_1099K = [
    ("Arkansas", "$2,500", "any transactions"),
    ("District of Columbia", "$600", "any transactions"),
    ("Illinois", "$1,000", "4+ transactions"),
    ("Maryland", "$600 *", "platforms list $600; statute now points to $2,000 — unconfirmed"),
    ("Massachusetts", "$600", "any transactions"),
    ("Montana", "$600", "any transactions"),
    ("New Jersey", "$1,000", "any transactions"),
    ("Rhode Island", "$100", "per platform guidance"),
    ("Vermont", "$600 *", "VT Dept. of Taxes now says $2,000 — sources conflict"),
    ("Virginia", "$600 *", "platforms list $600; statute now points to $2,000 — unconfirmed"),
]

# Fee rates the parsers fall back to when an export has no fee column.
# These are documented approximations, never hidden: the app always
# tells the seller when a fee was estimated instead of read.
ETSY_TRANSACTION_RATE = Decimal("0.065")   # Etsy transaction fee 6.5%
ETSY_PROCESSING_RATE = Decimal("0.03")     # Etsy Payments 3% (US)
ETSY_PROCESSING_FIXED = Decimal("0.25")    # Etsy Payments $0.25/order


def money(value):
    """Round a Decimal to the cent, half-up."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def parse_money(text, field="amount"):
    """Parse money text: '$1,234.56', '29.99', '(12.34)', '-5.00', '' -> 0.

    Parentheses mean negative (accounting style). Raises ValueError
    on anything that is not a number.
    """
    if text is None:
        return Decimal("0")
    text = str(text).strip()
    if not text:
        return Decimal("0")
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1]
    text = text.replace("$", "").replace(",", "").replace("\u00a0", "").strip()
    if text.startswith("-"):
        negative = True
        text = text[1:]
    elif text.startswith("+"):
        text = text[1:]
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"not a money amount in {field}: {text!r}")
    return -value if negative else value


_DATE_FORMATS = (
    "%Y-%m-%d",
    "%m/%d/%Y",
    "%m/%d/%y",
    "%d %b %Y",
    "%b %d, %Y",
    "%Y/%m/%d",
    "%d-%b-%Y",
)


def parse_date(text, field="date"):
    """Parse a date in any common export format -> 'YYYY-MM-DD'.

    Also accepts datetimes ('2026-01-10 08:00:00 PST') and ISO
    timestamps; the time part is dropped. Raises ValueError.
    """
    if text is None:
        raise ValueError(f"missing {field}")
    text = str(text).strip()
    if not text:
        raise ValueError(f"missing {field}")
    # Strip a trailing timezone abbreviation and time part.
    first = text.split(" ")[0]
    for fmt in _DATE_FORMATS:
        for candidate in (text, first):
            try:
                return datetime.strptime(candidate, fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
    # ISO datetime with T separator.
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).strftime("%Y-%m-%d")
    except ValueError:
        pass
    raise ValueError(f"unrecognised {field}: {text!r}")


def validate_key(key):
    """YEAREND- + 8 hex digits, digit-sum mod 16 == 0."""
    key = key.strip().upper()
    if not KEY_RE.match(key):
        return False
    return sum(int(ch, 16) for ch in key.split("-")[1]) % 16 == 0


# ---------------------------------------------------------------- parsers

def _norm_headers(fieldnames):
    """Lower-case, strip, de-BOM header names -> list."""
    out = []
    for h in fieldnames or []:
        h = (h or "").strip().lstrip("\ufeff").lower()
        h = re.sub(r"\s+", " ", h)
        out.append(h)
    return out


def _pick(row, *names):
    """First non-empty value among header aliases (already normalised)."""
    for name in names:
        value = row.get(name)
        if value is not None and str(value).strip() != "":
            return value
    return None


def _read_rows(path):
    """Read a CSV/TSV export. Returns (rows, headers, delimiter).

    Tries UTF-8, then Windows-1252; sniffs comma vs tab vs
    semicolon. Raises ValueError on an unreadable/empty file.
    """
    for encoding in ("utf-8-sig", "windows-1252"):
        try:
            with open(path, "r", encoding=encoding, newline="") as fh:
                sample = fh.read(8192)
                fh.seek(0)
                try:
                    dialect = csv.Sniffer().sniff(sample, delimiters=",\t;")
                except csv.Error:
                    dialect = csv.excel
                reader = csv.DictReader(fh, dialect=dialect)
                raw_rows = [r for r in reader if any(
                    (v or "").strip() for v in r.values() if v is not None)]
                headers = _norm_headers(reader.fieldnames)
                # Re-key every row with the NORMALISED headers so
                # _pick(row, "sale date") works regardless of the
                # export's original capitalisation.
                keymap = dict(zip(reader.fieldnames or [], headers))
                rows = [{keymap.get(k, k): v for k, v in r.items()
                         if k is not None} for r in raw_rows]
                return rows, headers, dialect.delimiter
        except UnicodeDecodeError:
            continue
    raise ValueError(f"could not read {os.path.basename(path)} as CSV/TSV")


def detect_platform(headers):
    """Guess the platform + export format from normalised headers.

    Returns (platform, format) or (None, None). The format tag tells
    the parser which column set to use.
    """
    h = set(headers)
    # Etsy monthly statement: Date, Type, Title, Info, Currency,
    # Amount, Fees & Taxes, Net
    if {"date", "type", "amount", "fees & taxes", "net"} <= h:
        return "etsy", "statement"
    # Etsy Sold Orders (Download Data)
    if {"sale date", "order id", "item price", "order total"} <= h:
        return "etsy", "sold_orders"
    # Amazon Payments Transaction View
    if {"date/time", "type", "product sales", "selling fees"} <= h:
        return "amazon", "payments"
    if {"date/time", "type", "product sales"} <= h:
        return "amazon", "payments"
    # eBay Payments Transaction report
    if {"transaction creation date", "transaction type",
        "item subtotal"} <= h:
        return "ebay", "payments"
    # eBay Orders report
    if {"order number", "item title", "sold for"} <= h:
        return "ebay", "orders"
    # Shopify payouts
    if {"payout date", "gross", "fees", "net"} <= h:
        return "shopify", "payouts"
    # Shopify orders export
    if {"name", "financial status", "subtotal", "lineitem price"} <= h:
        return "shopify", "orders"
    if {"name", "paid at", "subtotal", "shipping", "taxes"} <= h:
        return "shopify", "orders"
    return None, None


def _norm_order_id(raw):
    """Normalise an order id so the same order matches across
    formats: 'Order #1001' (Etsy statement) == '1001' (Sold Orders)
    == '#1001' (Shopify). Dashes inside Amazon/eBay ids are kept."""
    s = str(raw or "").strip()
    s = re.sub(r"(?i)^order\s*#?\s*", "", s)
    return s.lstrip("#").strip()


def _txn(date, platform, shop, kind, gross, shipping, tax, fees,
         order_id="", description=""):
    return {
        "date": date,
        "platform": platform,
        "shop": shop,
        "kind": kind,  # sale | refund | fee | tax | payout | other
        "gross": money(gross),
        "shipping": money(shipping),
        "tax": money(tax),
        "fees": money(fees),
        "order_id": _norm_order_id(order_id),
        "description": str(description or "")[:200],
    }


def _parse_etsy_statement(rows, shop, warnings):
    """Etsy monthly statement: one row per event, Amount is the
    gross event amount (item + shipping + tax bundled), Fees & Taxes
    is what Etsy took. Shipping/tax are NOT split in this format —
    the warning says so."""
    txns = []
    for i, row in enumerate(rows, start=2):
        try:
            date = parse_date(_pick(row, "date"), "date")
            kind_raw = str(_pick(row, "type") or "").strip().lower()
            amount = parse_money(_pick(row, "amount"), "amount")
            fees = parse_money(_pick(row, "fees & taxes"), "fees & taxes")
            title = _pick(row, "title") or ""
            info = _pick(row, "info") or ""
        except ValueError as exc:
            warnings.append(f"row {i}: skipped ({exc})")
            continue
        if amount == 0 and fees == 0:
            continue
        if "refund" in kind_raw:
            txns.append(_txn(date, "etsy", shop, "refund",
                             -abs(amount), Decimal("0"), Decimal("0"),
                             -abs(fees) if fees else Decimal("0"),
                             order_id=info, description=title))
        elif "tax" in kind_raw:
            txns.append(_txn(date, "etsy", shop, "tax",
                             Decimal("0"), Decimal("0"), abs(amount),
                             Decimal("0"), order_id=info,
                             description=title))
        else:
            txns.append(_txn(date, "etsy", shop, "sale",
                             amount, Decimal("0"), Decimal("0"),
                             abs(fees), order_id=info,
                             description=title))
    warnings.append(
        "Etsy statement format: shipping and sales tax are bundled "
        "into the sale amount — add the Sold Orders export for the "
        "shipping/tax split.")
    return txns


def _parse_etsy_sold_orders(rows, shop, warnings):
    """Etsy Download Data / Sold Orders: one row per item sold.
    Gives item price + shipping + sales tax separately, but NO fees
    — fees live in the monthly statement."""
    txns = []
    for i, row in enumerate(rows, start=2):
        try:
            date = parse_date(_pick(row, "sale date"), "sale date")
            price = parse_money(_pick(row, "item price"), "item price")
            qty = Decimal(str(_pick(row, "quantity") or "1").strip() or "1")
            shipping = parse_money(_pick(row, "shipping"), "shipping")
            tax = parse_money(_pick(row, "sales tax"), "sales tax")
            order_id = _pick(row, "order id") or ""
            item = _pick(row, "item name") or ""
        except (ValueError, InvalidOperation) as exc:
            warnings.append(f"row {i}: skipped ({exc})")
            continue
        gross = price * qty
        if gross == 0 and shipping == 0 and tax == 0:
            continue
        kind = "refund" if gross < 0 else "sale"
        txns.append(_txn(date, "etsy", shop, kind, gross, shipping, tax,
                         Decimal("0"), order_id=order_id,
                         description=item))
    warnings.append(
        "Etsy Sold Orders export has no fee column — fees are $0 here; "
        "add the monthly statement CSV for real fees.")
    return txns


def _parse_amazon_payments(rows, shop, warnings):
    """Amazon Payments Transaction View (CSV or tab-delimited).

    marketplace withheld tax is the SAME tax as product sales tax +
    shipping credits tax (Amazon remits it) — counted once, as tax,
    and never added to fees."""
    txns = []
    for i, row in enumerate(rows, start=2):
        try:
            date = parse_date(_pick(row, "date/time"), "date/time")
            type_raw = str(_pick(row, "type") or "").strip().lower()
            gross = parse_money(_pick(row, "product sales"), "product sales")
            tax = (parse_money(_pick(row, "product sales tax"), "product sales tax")
                   + parse_money(_pick(row, "shipping credits tax"), "shipping credits tax"))
            shipping = parse_money(_pick(row, "shipping credits"), "shipping credits")
            fees = (parse_money(_pick(row, "selling fees"), "selling fees")
                    + parse_money(_pick(row, "fba fees"), "fba fees")
                    + parse_money(_pick(row, "other transaction fees"), "other transaction fees"))
            order_id = _pick(row, "order id") or ""
            desc = _pick(row, "description") or _pick(row, "sku") or ""
        except ValueError as exc:
            warnings.append(f"row {i}: skipped ({exc})")
            continue
        if gross == 0 and shipping == 0 and tax == 0 and fees == 0:
            continue
        kind = "refund" if "refund" in type_raw else "sale"
        if kind == "refund":
            # Refund rows already carry negative amounts in the export.
            txns.append(_txn(date, "amazon", shop, "refund",
                             gross, shipping, tax, fees,
                             order_id=order_id, description=desc))
        else:
            txns.append(_txn(date, "amazon", shop, kind, gross, shipping,
                             tax, fees, order_id=order_id,
                             description=desc))
    return txns


def _parse_ebay_payments(rows, shop, warnings):
    """eBay Payments Transaction report: one row per transaction.
    Fee rows carry a fee amount; sale/refund rows carry subtotal,
    shipping and eBay-collected sales tax."""
    txns = []
    for i, row in enumerate(rows, start=2):
        try:
            date = parse_date(_pick(row, "transaction creation date"),
                              "transaction creation date")
            type_raw = str(_pick(row, "transaction type") or "").strip().lower()
            subtotal = parse_money(_pick(row, "item subtotal"), "item subtotal")
            shipping = parse_money(_pick(row, "shipping and handling"),
                                   "shipping and handling")
            tax = parse_money(_pick(row, "sales tax collected by ebay"),
                              "sales tax collected by ebay")
            fee = parse_money(_pick(row, "fee amount"), "fee amount")
            order_id = _pick(row, "order number") or ""
            title = _pick(row, "item title") or ""
        except ValueError as exc:
            warnings.append(f"row {i}: skipped ({exc})")
            continue
        if subtotal == 0 and shipping == 0 and tax == 0 and fee == 0:
            continue
        if "refund" in type_raw or subtotal < 0:
            txns.append(_txn(date, "ebay", shop, "refund",
                             subtotal, shipping, tax, fee,
                             order_id=order_id, description=title))
        else:
            txns.append(_txn(date, "ebay", shop, "sale",
                             subtotal, shipping, tax, fee,
                             order_id=order_id, description=title))
    return txns


def _parse_ebay_orders(rows, shop, warnings):
    """eBay Orders report (no fees — fees live in the transaction
    report)."""
    txns = []
    for i, row in enumerate(rows, start=2):
        try:
            date = parse_date(_pick(row, "sale date", "order date"),
                              "sale date")
            sold = parse_money(_pick(row, "sold for"), "sold for")
            shipping = parse_money(_pick(row, "shipping and handling"),
                                   "shipping and handling")
            tax = parse_money(_pick(row, "sales tax"), "sales tax")
            order_id = _pick(row, "order number") or ""
            title = _pick(row, "item title") or ""
        except ValueError as exc:
            warnings.append(f"row {i}: skipped ({exc})")
            continue
        if sold == 0 and shipping == 0 and tax == 0:
            continue
        kind = "refund" if sold < 0 else "sale"
        txns.append(_txn(date, "ebay", shop, kind, sold, shipping, tax,
                         Decimal("0"), order_id=order_id,
                         description=title))
    warnings.append(
        "eBay Orders report has no fee column — fees are $0 here; "
        "add the Payments Transaction report for real fees.")
    return txns


def _parse_shopify_orders(rows, shop, warnings):
    """Shopify orders export: one row per line item. Order-level
    amounts (subtotal/shipping/taxes) repeat on every line-item row,
    so they are counted ONCE per order (first row of that order).
    Fees are NOT in this export — see payouts."""
    txns = []
    seen_orders = set()
    for i, row in enumerate(rows, start=2):
        try:
            date = parse_date(_pick(row, "paid at", "created at"), "paid at")
            order_id = str(_pick(row, "name") or "").strip()
            status = str(_pick(row, "financial status") or "").strip().lower()
            line_price = parse_money(_pick(row, "lineitem price"), "lineitem price")
            line_qty = Decimal(str(_pick(row, "lineitem quantity") or "1").strip() or "1")
            subtotal = parse_money(_pick(row, "subtotal"), "subtotal")
            shipping = parse_money(_pick(row, "shipping"), "shipping")
            taxes = parse_money(_pick(row, "taxes"), "taxes")
            item = _pick(row, "lineitem name") or ""
        except (ValueError, InvalidOperation) as exc:
            warnings.append(f"row {i}: skipped ({exc})")
            continue
        gross = line_price * line_qty
        first_row = order_id not in seen_orders
        seen_orders.add(order_id)
        if not first_row:
            # Later line-item rows of the same order add nothing:
            # the order subtotal/shipping/taxes are already on the
            # first row. Skipping them keeps sale/refund counts true.
            continue
        # Order-level amounts live on the FIRST row only.
        if status in ("refunded", "partially refunded") or gross < 0:
            # Refund: the export shows refunded orders with negative
            # line prices.
            txns.append(_txn(date, "shopify", shop, "refund",
                             subtotal, shipping, taxes,
                             Decimal("0"), order_id=order_id,
                             description=item))
        else:
            txns.append(_txn(date, "shopify", shop, "sale",
                             subtotal, shipping, taxes,
                             Decimal("0"), order_id=order_id,
                             description=item))
    warnings.append(
        "Shopify orders export has no fee column — fees are $0 here; "
        "add the payouts CSV for Shopify payment fees.")
    return txns


def _parse_shopify_payouts(rows, shop, warnings):
    """Shopify payouts CSV: Date, Payout date, Gross, Fees, Net.
    Only the fee column is used (sales come from the orders export)
    to avoid double-counting gross."""
    txns = []
    for i, row in enumerate(rows, start=2):
        try:
            date = parse_date(_pick(row, "date", "payout date"), "date")
            fees = parse_money(_pick(row, "fees"), "fees")
        except ValueError as exc:
            warnings.append(f"row {i}: skipped ({exc})")
            continue
        if fees == 0:
            continue
        txns.append(_txn(date, "shopify", shop, "fee",
                         Decimal("0"), Decimal("0"), Decimal("0"),
                         abs(fees), order_id="",
                         description="Shopify payout fees"))
    return txns


_PARSERS = {
    ("etsy", "statement"): _parse_etsy_statement,
    ("etsy", "sold_orders"): _parse_etsy_sold_orders,
    ("amazon", "payments"): _parse_amazon_payments,
    ("ebay", "payments"): _parse_ebay_payments,
    ("ebay", "orders"): _parse_ebay_orders,
    ("shopify", "orders"): _parse_shopify_orders,
    ("shopify", "payouts"): _parse_shopify_payouts,
}


def parse_file(path, shop, tax_year=None):
    """Parse one seller CSV export.

    Returns a dict: platform, format, shop, transactions (list),
    warnings (list), rows_read, rows_used, tax_year (filter applied
    when given — rows outside the year are dropped, counted in
    rows_skipped). Raises ValueError when the file cannot be read or
    its headers match no known export.
    """
    if not os.path.isfile(path):
        raise ValueError(f"file not found: {path}")
    rows, headers, _delim = _read_rows(path)
    if not rows:
        raise ValueError(f"no data rows in {os.path.basename(path)}")
    platform, fmt = detect_platform(headers)
    if platform is None:
        raise ValueError(
            f"unrecognised export format in {os.path.basename(path)} — "
            "headers match no known Etsy / Amazon / eBay / Shopify CSV")
    warnings = []
    txns = _PARSERS[(platform, fmt)](rows, shop, warnings)
    rows_used = len(txns)
    if tax_year is not None:
        before = len(txns)
        txns = [t for t in txns if t["date"].startswith(str(tax_year))]
        if before - len(txns):
            warnings.append(
                f"{before - len(txns)} row(s) outside tax year {tax_year} "
                "ignored.")
    return {
        "platform": platform,
        "format": fmt,
        "shop": shop,
        "path": path,
        "transactions": txns,
        "warnings": warnings,
        "rows_read": len(rows),
        "rows_used": rows_used,
    }


def merge_etsy_files(results):
    """Merge Etsy statement + Sold Orders files for the same shop.

    The statement has the real fees; Sold Orders has the real
    shipping/tax split. When both exist for the same order, keep one
    sale: gross/shipping/tax from Sold Orders, fees from the
    statement. Refunds come from the statement only (Sold Orders
    refund rows are dropped when a statement refund for the same
    order exists, to avoid double-counting).
    """
    etsy = [r for r in results if r["platform"] == "etsy"]
    if not etsy:
        return results
    statements = [r for r in etsy if r["format"] == "statement"]
    sold = [r for r in etsy if r["format"] == "sold_orders"]
    if not statements or not sold:
        return results
    merged = []
    for r in results:
        if r["platform"] != "etsy":
            merged.append(r)
    # Index statement transactions by order id.
    stmt_by_order = {}
    for r in statements:
        for t in r["transactions"]:
            stmt_by_order.setdefault(t["order_id"], []).append(t)
    sold_txns = []
    for r in sold:
        sold_txns.extend(r["transactions"])
    sold_orders = {t["order_id"] for t in sold_txns}
    # Statement sales whose order also appears in Sold Orders are
    # replaced by the Sold Orders version (with statement fees).
    stmt_txns = []
    for r in statements:
        stmt_txns.extend(r["transactions"])
    fee_by_order = {}
    for t in stmt_txns:
        if t["kind"] == "sale" and t["order_id"] in sold_orders:
            fee_by_order[t["order_id"]] = fee_by_order.get(
                t["order_id"], Decimal("0")) + t["fees"]
    out = []
    stmt_refund_orders = {t["order_id"] for t in stmt_txns
                          if t["kind"] == "refund"}
    for t in sold_txns:
        if t["kind"] == "refund" and t["order_id"] in stmt_refund_orders:
            continue  # statement refund wins
        if t["kind"] == "sale":
            t = dict(t)
            t["fees"] = fee_by_order.get(t["order_id"], Decimal("0"))
        out.append(t)
    for t in stmt_txns:
        if t["kind"] == "sale" and t["order_id"] in sold_orders:
            continue  # replaced by Sold Orders version
        out.append(t)
    merged.append({
        "platform": "etsy",
        "format": "merged",
        "shop": etsy[0]["shop"],
        "path": ", ".join(r["path"] for r in etsy),
        "transactions": out,
        "warnings": [w for r in etsy for w in r["warnings"]] + [
            "Etsy files merged: shipping/tax split from Sold Orders, "
            "fees from the monthly statement."],
        "rows_read": sum(r["rows_read"] for r in etsy),
        "rows_used": len(out),
    })
    return merged


# ---------------------------------------------------------------- aggregation

def _empty_totals():
    return {
        "gross_sales": Decimal("0"),
        "shipping_charged": Decimal("0"),
        "tax_collected": Decimal("0"),
        "fees": Decimal("0"),
        "refunds": Decimal("0"),
        "refund_count": 0,
        "sale_count": 0,
        "transactions": 0,
        "net_received": Decimal("0"),
        "est_1099k_gross": Decimal("0"),
    }


def _add_into(totals, txn):
    if txn["kind"] == "refund":
        totals["refunds"] += abs(txn["gross"]) + abs(txn["shipping"]) \
            + abs(txn["tax"])
        totals["refund_count"] += 1
    else:
        totals["gross_sales"] += txn["gross"]
        totals["shipping_charged"] += txn["shipping"]
        totals["tax_collected"] += txn["tax"]
        if txn["kind"] == "sale":
            totals["sale_count"] += 1
    totals["fees"] += txn["fees"]
    totals["transactions"] += 1


def _finish(totals):
    totals["net_received"] = money(
        totals["gross_sales"] + totals["shipping_charged"]
        - totals["fees"] - totals["refunds"])
    totals["est_1099k_gross"] = money(
        totals["gross_sales"] + totals["shipping_charged"]
        + totals["tax_collected"] - totals["refunds"])
    for key in ("gross_sales", "shipping_charged", "tax_collected",
                "fees", "refunds"):
        totals[key] = money(totals[key])
    return totals


def aggregate(transactions, tax_year):
    """Summarise transactions for one tax year.

    Returns {"per_platform": {platform: totals}, "monthly": [...],
    "total": totals, "shops": [...], "tax_year": year}. Only rows
    dated in tax_year are counted; others are ignored (counted in
    "rows_outside_year"). Monthly rows are per calendar month across
    all platforms, with a per-platform breakdown inside.
    """
    year = str(tax_year)
    per_platform = {p: _empty_totals() for p in PLATFORMS}
    monthly = {m: _empty_totals() for m in range(1, 13)}
    total = _empty_totals()
    shops = set()
    outside = 0
    for txn in transactions:
        if not txn["date"].startswith(year):
            outside += 1
            continue
        shops.add(txn["shop"])
        _add_into(per_platform[txn["platform"]], txn)
        _add_into(monthly[int(txn["date"][5:7])], txn)
        _add_into(total, txn)
    for p in per_platform:
        _finish(per_platform[p])
    monthly_list = []
    for m in range(1, 13):
        row = _finish(monthly[m])
        row["month"] = m
        monthly_list.append(row)
    _finish(total)
    return {
        "per_platform": per_platform,
        "monthly": monthly_list,
        "total": total,
        "shops": sorted(shops),
        "tax_year": year,
        "rows_outside_year": outside,
    }


def federal_1099k_required(gross, txn_count):
    """Federal 1099-K test for 2026: gross > $20,000 AND txns > 200."""
    return gross > FEDERAL_1099K_GROSS and txn_count > FEDERAL_1099K_TXNS


def reconcile_1099k(platform_totals, entered_gross):
    """Compare the app's estimated 1099-K gross with the figure the
    seller typed from the actual Form 1099-K.

    entered_gross may be None (seller has no form). Returns a dict
    with computed, entered, difference and a plain-language verdict.
    A $0.01 tolerance counts as a match."""
    computed = platform_totals["est_1099k_gross"]
    if entered_gross is None:
        return {
            "computed": computed,
            "entered": None,
            "difference": None,
            "verdict": "NO FORM",
            "note": "No 1099-K figure entered. Check whether the "
                    "platform had to file one: federal test is gross "
                    "over $20,000 AND over 200 transactions; some "
                    "states file at lower amounts.",
        }
    entered = money(entered_gross)
    diff = money(computed - entered)
    if abs(diff) <= Decimal("0.01"):
        verdict = "MATCH"
        note = ("Computed gross matches the 1099-K exactly. Keep this "
                "reconciliation with your tax records.")
    elif diff > 0:
        verdict = "COMPUTED HIGHER"
        note = ("The app's gross is higher than the 1099-K. Common "
                "causes: refunds timed into a different year, the "
                "platform excluding sales tax, or a multi-shop split. "
                "Check the platform's 1099-K detail before filing.")
    else:
        verdict = "COMPUTED LOWER"
        note = ("The 1099-K is higher than the app's gross. Common "
                "causes: sales missing from the CSVs (a month not "
                "exported, eBay's 90-day export limit), or the "
                "platform including amounts this app treats "
                "separately. Re-export the missing months.")
    return {
        "computed": computed,
        "entered": entered,
        "difference": diff,
        "verdict": verdict,
        "note": note,
    }


def schedule_c(totals, cogs, other_income=Decimal("0"),
               shipping_paid=Decimal("0"), other_expenses=Decimal("0")):
    """Map the totals onto Schedule C (Form 1040) lines.

    Line 1 gross receipts = gross sales + shipping charged.
    Line 2 returns and allowances = refunds.
    Line 3 = line 1 - line 2. Line 4 = COGS (entered by the seller —
    the app never invents it). Line 5 = gross profit. Line 6 = other
    income. Line 7 = gross income. Line 10 commissions and fees =
    platform fees. Line 48 other expenses = shipping the seller paid
    + other expenses entered. Line 31 net profit = line 7 - (line 10
    + line 48 + ...). Only the lines this app can fill are returned;
    the rest are the accountant's job. All amounts Decimal."""
    cogs = money(cogs)
    other_income = money(other_income)
    shipping_paid = money(shipping_paid)
    other_expenses = money(other_expenses)
    line1 = money(totals["gross_sales"] + totals["shipping_charged"])
    line2 = money(totals["refunds"])
    line3 = money(line1 - line2)
    line4 = cogs
    line5 = money(line3 - line4)
    line6 = other_income
    line7 = money(line5 + line6)
    line10 = money(totals["fees"])
    line48 = money(shipping_paid + other_expenses)
    line31 = money(line7 - line10 - line48)
    return {
        "line1_gross_receipts": line1,
        "line2_returns_allowances": line2,
        "line3_gross_minus_returns": line3,
        "line4_cogs": line4,
        "line5_gross_profit": line5,
        "line6_other_income": line6,
        "line7_gross_income": line7,
        "line10_commissions_fees": line10,
        "line48_other_expenses": line48,
        "line31_net_profit": line31,
        "note": "Platform fees are shown on line 10 (commissions and "
                "fees). Sales tax collected by the marketplace is NOT "
                "income and does not appear on Schedule C. Confirm "
                "every line with your accountant.",
    }


# ---------------------------------------------------------------- exports

def export_summary_csv(summary, path):
    """Plain-text CSV summary (stdlib only): platform totals + months."""
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Year-End Sales & Tax Summary",
                    f"Tax year {summary['tax_year']}"])
        w.writerow(["Shops", "; ".join(summary["shops"])])
        w.writerow([])
        w.writerow(["Platform", "Gross sales", "Shipping charged",
                    "Tax collected", "Fees", "Refunds",
                    "Net received", "Est. 1099-K gross",
                    "Sales", "Refund count"])
        for p in PLATFORMS:
            t = summary["per_platform"][p]
            if t["transactions"] == 0:
                continue
            w.writerow([PLATFORM_NAMES[p], t["gross_sales"],
                        t["shipping_charged"], t["tax_collected"],
                        t["fees"], t["refunds"], t["net_received"],
                        t["est_1099k_gross"], t["sale_count"],
                        t["refund_count"]])
        t = summary["total"]
        w.writerow(["TOTAL", t["gross_sales"], t["shipping_charged"],
                    t["tax_collected"], t["fees"], t["refunds"],
                    t["net_received"], t["est_1099k_gross"],
                    t["sale_count"], t["refund_count"]])
        w.writerow([])
        w.writerow(["Month", "Gross sales", "Shipping charged",
                    "Tax collected", "Fees", "Refunds", "Net received"])
        for row in summary["monthly"]:
            if row["transactions"] == 0:
                continue
            w.writerow([row["month"], row["gross_sales"],
                        row["shipping_charged"], row["tax_collected"],
                        row["fees"], row["refunds"],
                        row["net_received"]])
    return path


def export_xlsx(summary, sched, recon_by_platform, path):
    """XLSX workbook (openpyxl): Summary, Monthly, Schedule C, 1099-K."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    bold = Font(bold=True)

    ws = wb.active
    ws.title = "Summary"
    ws.append([f"Year-End Sales & Tax Summary — Tax year "
               f"{summary['tax_year']}"])
    ws.append(["Shops", "; ".join(summary["shops"])])
    ws.append([])
    ws.append(["Platform", "Gross sales", "Shipping charged",
               "Tax collected", "Fees", "Refunds", "Net received",
               "Est. 1099-K gross", "Sales", "Refunds count"])
    for cell in ws[4]:
        cell.font = bold
    for p in PLATFORMS:
        t = summary["per_platform"][p]
        if t["transactions"] == 0:
            continue
        ws.append([PLATFORM_NAMES[p], float(t["gross_sales"]),
                   float(t["shipping_charged"]), float(t["tax_collected"]),
                   float(t["fees"]), float(t["refunds"]),
                   float(t["net_received"]), float(t["est_1099k_gross"]),
                   t["sale_count"], t["refund_count"]])
    t = summary["total"]
    row = ["TOTAL", float(t["gross_sales"]), float(t["shipping_charged"]),
           float(t["tax_collected"]), float(t["fees"]),
           float(t["refunds"]), float(t["net_received"]),
           float(t["est_1099k_gross"]), t["sale_count"],
           t["refund_count"]]
    ws.append(row)
    for cell in ws[ws.max_row]:
        cell.font = bold

    ws2 = wb.create_sheet("Monthly")
    ws2.append(["Month", "Gross sales", "Shipping charged",
                "Tax collected", "Fees", "Refunds", "Net received"])
    for cell in ws2[1]:
        cell.font = bold
    for row in summary["monthly"]:
        if row["transactions"] == 0:
            continue
        ws2.append([row["month"], float(row["gross_sales"]),
                    float(row["shipping_charged"]),
                    float(row["tax_collected"]), float(row["fees"]),
                    float(row["refunds"]), float(row["net_received"])])

    ws3 = wb.create_sheet("Schedule C")
    ws3.append(["Schedule C line", "Amount (USD)"])
    for cell in ws3[1]:
        cell.font = bold
    labels = [
        ("line1_gross_receipts", "Line 1 — Gross receipts or sales"),
        ("line2_returns_allowances", "Line 2 — Returns and allowances"),
        ("line3_gross_minus_returns", "Line 3 — Line 1 minus line 2"),
        ("line4_cogs", "Line 4 — Cost of goods sold"),
        ("line5_gross_profit", "Line 5 — Gross profit"),
        ("line6_other_income", "Line 6 — Other income"),
        ("line7_gross_income", "Line 7 — Gross income"),
        ("line10_commissions_fees", "Line 10 — Commissions and fees"),
        ("line48_other_expenses", "Line 48 — Other expenses"),
        ("line31_net_profit", "Line 31 — Net profit (loss)"),
    ]
    for key, label in labels:
        ws3.append([label, float(sched[key])])

    ws4 = wb.create_sheet("1099-K")
    ws4.append(["Platform", "Computed 1099-K gross", "1099-K on form",
                "Difference", "Verdict"])
    for cell in ws4[1]:
        cell.font = bold
    for p in PLATFORMS:
        r = recon_by_platform.get(p)
        if r is None:
            continue
        ws4.append([PLATFORM_NAMES[p], float(r["computed"]),
                    float(r["entered"]) if r["entered"] is not None else "",
                    float(r["difference"]) if r["difference"] is not None else "",
                    r["verdict"]])
    wb.save(path)
    return path


def export_pdf(summary, sched, recon_by_platform, path, shop_label=""):
    """Accountant-ready PDF (reportlab): summary, monthly, Schedule C,
    1099-K reconciliation, and the honest-limits footer."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (Paragraph, SimpleDocTemplate, Spacer,
                                    Table, TableStyle)

    title_style = ParagraphStyle("t", fontName="Helvetica-Bold",
                                 fontSize=16, leading=20)
    h_style = ParagraphStyle("h", fontName="Helvetica-Bold",
                             fontSize=12, leading=15, spaceBefore=10)
    body = ParagraphStyle("b", fontName="Helvetica", fontSize=10,
                          leading=13)
    small = ParagraphStyle("s", fontName="Helvetica", fontSize=8.5,
                           leading=11)
    right = ParagraphStyle("r", fontName="Helvetica", fontSize=10,
                           leading=13, alignment=2)
    right_b = ParagraphStyle("rb", fontName="Helvetica-Bold",
                             fontSize=10, leading=13, alignment=2)
    cell = ParagraphStyle("c", fontName="Helvetica", fontSize=9.5,
                          leading=12)
    cell_h = ParagraphStyle("ch", fontName="Helvetica-Bold",
                            fontSize=9.5, leading=12)

    def p(text, style=cell):
        return Paragraph(text or "", style)

    def m(value):
        return Paragraph(f"${value:,.2f}", right)

    def mb(value):
        return Paragraph(f"${value:,.2f}", right_b)

    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=18 * mm,
                            rightMargin=18 * mm, topMargin=15 * mm,
                            bottomMargin=15 * mm,
                            title=f"Year-End Sales Summary "
                                 f"{summary['tax_year']}")
    story = []
    story.append(Paragraph(
        f"Year-End Sales &amp; Tax Summary — Tax Year "
        f"{summary['tax_year']}", title_style))
    story.append(Paragraph(
        f"Shops: {', '.join(summary['shops']) or shop_label or '—'}",
        body))
    story.append(Paragraph(
        "Prepared from the seller's own marketplace CSV exports. "
        "This is a summary of the seller's records, not tax advice.",
        small))
    story.append(Paragraph("Totals by platform", h_style))
    rows = [[p("Platform", cell_h), p("Gross sales", cell_h),
             p("Shipping", cell_h), p("Tax collected", cell_h),
             p("Fees", cell_h), p("Refunds", cell_h),
             p("Net received", cell_h), p("Est. 1099-K", cell_h)]]
    for plat in PLATFORMS:
        t = summary["per_platform"][plat]
        if t["transactions"] == 0:
            continue
        rows.append([p(PLATFORM_NAMES[plat]), m(t["gross_sales"]),
                     m(t["shipping_charged"]), m(t["tax_collected"]),
                     m(t["fees"]), m(t["refunds"]),
                     m(t["net_received"]), m(t["est_1099k_gross"])])
    t = summary["total"]
    rows.append([p("TOTAL", cell_h), mb(t["gross_sales"]),
                 mb(t["shipping_charged"]), mb(t["tax_collected"]),
                 mb(t["fees"]), mb(t["refunds"]),
                 mb(t["net_received"]), mb(t["est_1099k_gross"])])
    table = Table(rows, repeatRows=1)
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dde8f5")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(table)

    story.append(Paragraph("Monthly breakdown", h_style))
    rows = [[p("Month", cell_h), p("Gross sales", cell_h),
             p("Shipping", cell_h), p("Tax collected", cell_h),
             p("Fees", cell_h), p("Refunds", cell_h),
             p("Net received", cell_h)]]
    for row in summary["monthly"]:
        if row["transactions"] == 0:
            continue
        rows.append([p(str(row["month"])), m(row["gross_sales"]),
                     m(row["shipping_charged"]), m(row["tax_collected"]),
                     m(row["fees"]), m(row["refunds"]),
                     m(row["net_received"])])
    table = Table(rows, repeatRows=1)
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dde8f5")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(table)

    story.append(Paragraph("Schedule C mapping (Form 1040)", h_style))
    labels = [
        ("line1_gross_receipts", "Line 1 — Gross receipts or sales"),
        ("line2_returns_allowances", "Line 2 — Returns and allowances"),
        ("line3_gross_minus_returns", "Line 3 — Line 1 minus line 2"),
        ("line4_cogs", "Line 4 — Cost of goods sold (entered by seller)"),
        ("line5_gross_profit", "Line 5 — Gross profit"),
        ("line6_other_income", "Line 6 — Other income"),
        ("line7_gross_income", "Line 7 — Gross income"),
        ("line10_commissions_fees", "Line 10 — Commissions and fees"),
        ("line48_other_expenses", "Line 48 — Other expenses"),
        ("line31_net_profit", "Line 31 — Net profit (loss)"),
    ]
    rows = [[p("Schedule C line", cell_h), p("Amount", cell_h)]]
    for key, label in labels:
        rows.append([p(label), m(sched[key])])
    table = Table(rows, repeatRows=1, colWidths=[130 * mm, 40 * mm])
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dde8f5")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(table)

    story.append(Paragraph("1099-K reconciliation", h_style))
    rows = [[p("Platform", cell_h), p("Computed gross", cell_h),
             p("1099-K on form", cell_h), p("Difference", cell_h),
             p("Verdict", cell_h)]]
    for plat in PLATFORMS:
        r = recon_by_platform.get(plat)
        if r is None:
            continue
        rows.append([p(PLATFORM_NAMES[plat]), m(r["computed"]),
                     m(r["entered"]) if r["entered"] is not None else p("—"),
                     m(r["difference"]) if r["difference"] is not None else p("—"),
                     p(r["verdict"])])
    table = Table(rows, repeatRows=1)
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dde8f5")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(table)
    story.append(Paragraph(
        "Federal 1099-K threshold, tax year 2026: a platform files "
        "Form 1099-K only when gross payments are more than $20,000 "
        "AND there are more than 200 transactions (OBBBA §70432; the "
        "$600 threshold was repealed and never took effect). Some "
        "states file at lower amounts — check your state.", small))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Honest limits: this summary aggregates the seller's own CSV "
        "exports. It is not tax advice and does not compute taxable "
        "income. COGS is whatever the seller entered — the app never "
        "invents it. eBay exports cover at most 90 days per file, so "
        "a full year needs 4–5 files. Platform fees change over time; "
        "verify the numbers against the platform before filing.",
        small))
    doc.build(story)
    return path
