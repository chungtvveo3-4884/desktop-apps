#!/usr/bin/env python3
"""Amazon Returns Tracker — returns engine (v1.0).

Two jobs in one app, both offline, both manual-first:

1. FBM Returns deadlines. Amazon rule in force from 18/12/2026:
   for US seller-fulfilled (FBM) returns the seller has 7 CALENDAR
   days from the return request to upload a prepaid return label
   in Seller Central (Manage seller-fulfilled returns) or issue a
   full returnless refund. If neither happens, Amazon may issue a
   returnless refund on the seller's behalf and debit the account
   — the buyer keeps the item and the money. Labels sent only
   through buyer messaging do NOT count. Heavy and bulky items
   are temporarily excluded. Two older clocks still apply: after
   the returned item is scanned as received, the refund is due
   within 4 days; a SAFE-T claim must be filed within 30 days of
   the return request. All three clocks count calendar days —
   weekends and holidays included.

2. FBA Reimbursements. Amazon sometimes owes the seller money
   for FBA units that were lost, damaged, or returned but never
   made it back into sellable inventory. The app reads the real
   Amazon report CSVs (FBA Customer Returns, Inventory
   Adjustments, Reimbursements), matches returned orders against
   reimbursements already paid, and lists the orders with no
   matching reimbursement + the amount + the SAFE-T 30-day window
   left. It only FINDS the money — a claim must still be filed by
   hand in Seller Central; the app never files a claim.

DATA SOURCE — READ THIS BEFORE TRUSTING THE NUMBERS:
No Seller Central account was available while building this app,
so the Manage Returns CSV export could NOT be verified. FBM
returns are therefore entered BY HAND (order id, request date,
order value, status) — manual entry is the primary input, not a
fallback. The FBA CSV import is supported because those reports
are documented exportable (Reports -> Fulfillment -> FBA Customer
Returns / Inventory Adjustments / Reimbursements), but Amazon
changes report formats without notice, so the importer maps
common header variants and reports exactly which column it could
not find instead of guessing. The app never invents an order, a
date, an amount, or a reimbursement.

Money is Decimal, rounded half-up to the cent.
Dates are datetime.date; every deadline function takes an
explicit `today` so tests are deterministic.
"""

import csv
import json
import os
import re
from collections import Counter
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")
KEY_PREFIX = "AMAZRET-"
KEY_RE = re.compile(r"^AMAZRET-[0-9A-F]{8}$")

# Rule constants (Amazon, in force 18/12/2026 for the 7-day rule).
LABEL_DAYS = 7        # upload prepaid label / returnless refund
REFUND_DAYS = 4       # refund after the return is scanned received
SAFET_DAYS = 30       # SAFE-T claim window from the return request
DUE_SOON_DAYS = 2     # "due soon" = 2 days or fewer left
DEFAULT_LABEL_COST = Decimal("7.33")  # USPS Ground Advantage, ~4 oz

RMA_STATUSES = ("awaiting_label", "label_uploaded", "item_received",
                "refunded", "returnless", "closed")
RMA_STATUS_LABELS = {
    "awaiting_label": "Awaiting label",
    "label_uploaded": "Label uploaded",
    "item_received": "Item received",
    "refunded": "Refunded",
    "returnless": "Returnless refund",
    "closed": "Closed",
}


def money(value):
    """Round a Decimal to the cent, half-up."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def parse_money(text, field="amount"):
    """Parse user-typed money: '$1,234.56', '29.99', '' -> 0.
    Raises ValueError on anything that is not a number, or on a
    negative value."""
    if text is None:
        return Decimal("0")
    if isinstance(text, (int, float, Decimal)):
        value = Decimal(str(text))
    else:
        cleaned = str(text).strip().replace("$", "").replace(",", "")
        if cleaned == "":
            return Decimal("0")
        try:
            value = Decimal(cleaned)
        except InvalidOperation:
            raise ValueError(f"{field}: not a number: {text!r}")
    if value < 0:
        raise ValueError(f"{field}: must not be negative: {text!r}")
    return value


def parse_date(text, field="date"):
    """Parse a date. Accepts ISO (2026-12-01), US (12/01/2026),
    and slashed ISO (2026/12/01). Raises ValueError otherwise.
    MM/DD/YYYY is tried before DD/MM/YYYY because Amazon reports
    use the US format."""
    if isinstance(text, date):
        return text
    cleaned = str(text or "").strip()
    if not cleaned:
        raise ValueError(f"{field}: empty date")
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d"):
        try:
            from datetime import datetime
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"{field}: cannot parse date: {text!r}")


def clock_status(days_left):
    """Status of one countdown, given whole days left.
    None (no clock) -> None. 0 means due today."""
    if days_left is None:
        return None
    if days_left < 0:
        return "OVERDUE"
    if days_left == 0:
        return "DUE TODAY"
    if days_left <= DUE_SOON_DAYS:
        return "DUE SOON"
    return "OK"


# ----------------------------------------------------------------------
# FBM returns (manual entry)
# ----------------------------------------------------------------------

RMA_FIELDS = ("order_id", "sku", "item_name", "order_value",
              "request_date", "received_date", "label_cost",
              "return_reason", "status")


def blank_rma():
    return {"order_id": "", "sku": "", "item_name": "",
            "order_value": Decimal("0"), "request_date": None,
            "received_date": None, "label_cost": DEFAULT_LABEL_COST,
            "return_reason": "", "status": "awaiting_label"}


def normalize_rma(raw):
    """Coerce a raw dict (strings from the form / CSV / JSON)
    into a typed RMA. Raises ValueError on bad input.
    order_id and request_date are required; received_date is
    required when the status is item_received or refunded."""
    out = blank_rma()
    out["order_id"] = str(raw.get("order_id", "") or "").strip()
    if not out["order_id"]:
        raise ValueError("order_id: required")
    out["sku"] = str(raw.get("sku", "") or "").strip()
    out["item_name"] = str(raw.get("item_name", "") or "").strip()
    out["order_value"] = parse_money(raw.get("order_value", 0),
                                     "order_value")
    out["request_date"] = parse_date(raw.get("request_date"),
                                     "request_date")
    received = raw.get("received_date")
    if received in (None, ""):
        out["received_date"] = None
    else:
        out["received_date"] = parse_date(received, "received_date")
    cost = raw.get("label_cost")
    if cost in (None, ""):
        out["label_cost"] = DEFAULT_LABEL_COST
    else:
        out["label_cost"] = parse_money(cost, "label_cost")
    out["return_reason"] = str(raw.get("return_reason", "")
                               or "").strip()
    status = str(raw.get("status", "awaiting_label") or
                 "awaiting_label").strip()
    if status not in RMA_STATUSES:
        raise ValueError(f"status: unknown status: {status!r}")
    out["status"] = status
    if out["status"] in ("item_received", "refunded") \
            and out["received_date"] is None:
        raise ValueError(
            "received_date: required once the item is received")
    if out["received_date"] is not None \
            and out["received_date"] < out["request_date"]:
        raise ValueError(
            "received_date: cannot be before the request date")
    return out


def compute_clocks(rma, today):
    """The three countdowns for one RMA, as of `today`.
    Returns dates + whole days left + per-clock status.
    A clock that no longer applies is None."""
    request = rma["request_date"]
    label_due = request + timedelta(days=LABEL_DAYS)
    safet_due = request + timedelta(days=SAFET_DAYS)
    received = rma["received_date"]
    refund_due = None
    if received is not None:
        refund_due = received + timedelta(days=REFUND_DAYS)
    open_statuses = ("awaiting_label", "label_uploaded",
                     "item_received")
    label_active = rma["status"] == "awaiting_label"
    refund_active = rma["status"] == "item_received"
    safet_active = rma["status"] in open_statuses
    label_left = (label_due - today).days if label_active else None
    refund_left = (refund_due - today).days if refund_active else None
    safet_left = (safet_due - today).days if safet_active else None
    return {
        "label_due": label_due, "label_days_left": label_left,
        "label_status": clock_status(label_left),
        "refund_due": refund_due, "refund_days_left": refund_left,
        "refund_status": clock_status(refund_left),
        "safet_due": safet_due, "safet_days_left": safet_left,
        "safet_status": clock_status(safet_left),
    }


def breakeven_suggestion(rma):
    """Cheaper move for an RMA still awaiting a label.
    Uploading the label costs label_cost and gets the item back;
    a returnless refund costs the full order value and the item
    is gone. So: label cheaper than the order value -> upload the
    label; label at or above the order value -> refunding without
    the return costs less out of pocket. Returns (suggestion,
    saving) where saving is the dollars saved vs the other move.
    Only meaningful while status is awaiting_label."""
    cost = rma["label_cost"]
    value = rma["order_value"]
    if cost < value:
        return ("Upload label", money(value - cost))
    return ("Refund without return", money(cost - value))


def rma_overall_status(rma, today):
    """Worst active clock status for one RMA, for the table."""
    clocks = compute_clocks(rma, today)
    if rma["status"] in ("refunded", "returnless", "closed"):
        return RMA_STATUS_LABELS[rma["status"]]
    for key in ("label_status", "refund_status", "safet_status"):
        if clocks[key] == "OVERDUE":
            return "OVERDUE"
    for key in ("label_status", "refund_status", "safet_status"):
        if clocks[key] == "DUE TODAY":
            return "DUE TODAY"
    for key in ("label_status", "refund_status", "safet_status"):
        if clocks[key] == "DUE SOON":
            return "DUE SOON"
    return RMA_STATUS_LABELS[rma["status"]]


def due_soon_list(rmas, today, within=DUE_SOON_DAYS):
    """Open RMAs with any active clock at `within` days or fewer
    (including overdue), soonest deadline first."""
    rows = []
    for rma in rmas:
        clocks = compute_clocks(rma, today)
        worst = None
        worst_name = None
        for name, key in (("Label", "label_days_left"),
                          ("Refund", "refund_days_left"),
                          ("SAFE-T", "safet_days_left")):
            left = clocks[key]
            if left is not None and left <= within:
                if worst is None or left < worst:
                    worst = left
                    worst_name = name
        if worst is not None:
            rows.append({"rma": rma, "clock": worst_name,
                         "days_left": worst,
                         "status": clock_status(worst)})
    rows.sort(key=lambda row: (row["days_left"],
                               row["rma"]["order_id"]))
    return rows


def reason_by_sku(rmas):
    """Return reasons grouped by SKU: {sku: {reason: count}}.
    Rows with no reason count under "(no reason given)"."""
    grouped = {}
    for rma in rmas:
        sku = rma["sku"] or "(no SKU)"
        reason = rma["return_reason"] or "(no reason given)"
        grouped.setdefault(sku, Counter())[reason] += 1
    return grouped


def render_reason_report(rmas):
    """Plain-text return-reason report by SKU (Pro)."""
    grouped = reason_by_sku(rmas)
    lines = ["Amazon Returns Tracker — return reasons by SKU",
             f"{len(rmas)} return(s) in the list.", ""]
    for sku in sorted(grouped):
        total = sum(grouped[sku].values())
        lines.append(f"{sku} — {total} return(s)")
        for reason, count in grouped[sku].most_common():
            lines.append(f"  {count}x {reason}")
    lines.append("")
    lines.append("Reasons are exactly as entered — the app never "
                 "reclassifies them.")
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------
# RMA persistence (local JSON, next to the script)
# ----------------------------------------------------------------------

def _serial_rma(rma):
    out = dict(rma)
    out["order_value"] = str(rma["order_value"])
    out["label_cost"] = str(rma["label_cost"])
    out["request_date"] = (rma["request_date"].isoformat()
                           if rma["request_date"] else "")
    out["received_date"] = (rma["received_date"].isoformat()
                            if rma["received_date"] else "")
    return out


def load_data(path):
    """Load saved RMAs + settings. Missing/corrupt file -> empty
    defaults; a bad RMA row is skipped, never fixed up silently."""
    if not os.path.exists(path):
        return {"rmas": [], "label_cost": DEFAULT_LABEL_COST}
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (ValueError, OSError):
        return {"rmas": [], "label_cost": DEFAULT_LABEL_COST}
    rmas = []
    if isinstance(data, dict):
        for item in data.get("rmas", []):
            try:
                rmas.append(normalize_rma(item))
            except ValueError:
                continue
        try:
            label_cost = parse_money(data.get("label_cost", ""),
                                     "label_cost")
        except ValueError:
            label_cost = DEFAULT_LABEL_COST
    else:
        label_cost = DEFAULT_LABEL_COST
    return {"rmas": rmas, "label_cost": label_cost}


def save_data(path, rmas, label_cost):
    data = {"rmas": [_serial_rma(rma) for rma in rmas],
            "label_cost": str(label_cost)}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)


# ----------------------------------------------------------------------
# FBA CSV import — column auto-detection
# ----------------------------------------------------------------------

# Canonical field -> header spellings Amazon (and sellers) use.
# Detection is case-insensitive, ignores spaces/underscores/dashes.
COLUMN_SYNONYMS = {
    "order_id": ("orderid", "ordernumber", "orderno"),
    "return_date": ("returndate", "requestdate", "date"),
    "sku": ("sku",),
    "asin": ("asin",),
    "fnsku": ("fnsku",),
    "item_name": ("itemname", "productname", "product", "title"),
    "quantity": ("quantity", "qty"),
    "amount": ("amount", "reimbursementamount", "refundamount",
               "total", "price", "ordertotal"),
    "reason": ("reason", "returnreason", "adjustmentreason",
               "reimbursementreason"),
    "disposition": ("disposition", "status"),
    "transaction_type": ("transactiontype", "type"),
}


def _norm_header(header):
    return re.sub(r"[^a-z0-9]", "", str(header).lower())


def detect_columns(fieldnames, wanted):
    """Map each wanted canonical field to the actual CSV header
    that matches it, or None when no header matches. Returns
    (mapping, missing): missing lists the wanted fields with no
    header — the caller reports those instead of guessing."""
    by_norm = {_norm_header(h): h for h in (fieldnames or [])}
    mapping = {}
    missing = []
    for field in wanted:
        found = None
        for synonym in COLUMN_SYNONYMS.get(field, ()):
            if synonym in by_norm:
                found = by_norm[synonym]
                break
        if found is None:
            missing.append(field)
        else:
            mapping[field] = found
    return mapping, missing


def read_report_csv(path, kind):
    """Read one Amazon report CSV. `kind` is 'returns',
    'reimbursements', or 'adjustments'. Returns (rows, errors,
    missing): rows are typed dicts, errors are (line, reason)
    for rows that could not be read, missing lists required
    columns with no matching header. A file missing order_id
    cannot be used at all — that is reported, not worked around."""
    required = {
        "returns": ("order_id", "return_date"),
        "reimbursements": ("order_id", "amount"),
        # Inventory Adjustments has no order id — it is keyed by
        # FNSKU/SKU, so nothing is required at the file level; the
        # row check below requires fnsku or sku instead.
        "adjustments": (),
    }[kind]
    wanted = ("order_id", "return_date", "sku", "asin", "fnsku",
              "item_name", "quantity", "amount", "reason",
              "disposition", "transaction_type")
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        mapping, missing = detect_columns(reader.fieldnames, wanted)
        missing_required = [f for f in required if f in missing]
        rows = []
        errors = []
        for lineno, raw in enumerate(reader, start=2):
            if not any((v or "").strip()
                       for v in raw.values() if v is not None):
                continue
            try:
                row = {}
                for field, header in mapping.items():
                    value = (raw.get(header) or "").strip()
                    if field in ("return_date",):
                        row[field] = (parse_date(value, field)
                                      if value else None)
                    elif field in ("amount",):
                        row[field] = (parse_money(value, field)
                                      if value else None)
                    elif field in ("quantity",):
                        row[field] = (int(value) if value else 1)
                    else:
                        row[field] = value
                if not row.get("order_id") and kind != "adjustments":
                    raise ValueError("order_id: required")
                if kind == "adjustments" \
                        and not row.get("fnsku") \
                        and not row.get("sku"):
                    raise ValueError("fnsku or sku: required")
                for field in required:
                    if row.get(field) in (None, ""):
                        raise ValueError(f"{field}: required")
                row.setdefault("sku", "")
                row.setdefault("reason", "")
                row.setdefault("disposition", "")
                row.setdefault("amount", None)
                row.setdefault("return_date", None)
                rows.append(row)
            except (ValueError, TypeError) as exc:
                errors.append((lineno, str(exc)))
    return rows, errors, missing_required


# ----------------------------------------------------------------------
# FBA reimbursement reconciliation
# ----------------------------------------------------------------------

def reconcile(returns_rows, reimb_rows, today, adjustments_rows=None):
    """Match FBA returns against reimbursements by order id.
    Returns a list of candidates: every return with no matching
    reimbursement, with the SAFE-T 30-day window left. A return
    whose order id appears in the reimbursements file is marked
    REIMBURSED (with the paid amount); anything else is a
    candidate the seller should check in Seller Central.
    When reimb_rows is None (no file imported) every return is
    'UNKNOWN — import the Reimbursements report to check' and
    still listed, so nothing is silently treated as unpaid.
    `adjustments_rows` (Inventory Adjustments) is optional extra
    context: a matching adjustment reason is shown on the row."""
    paid = {}
    if reimb_rows is not None:
        for row in reimb_rows:
            paid.setdefault(row["order_id"], []).append(row)
    # Adjustments are keyed by FNSKU (fall back to SKU) — they
    # carry no order id. Index under both keys.
    adjustments = {}
    for row in (adjustments_rows or []):
        for key in (row.get("fnsku"), row.get("sku")):
            if key:
                adjustments.setdefault(key, []).append(row)
    out = []
    for ret in returns_rows:
        order_id = ret["order_id"]
        matches = paid.get(order_id, [])
        reimbursed_amount = None
        if matches:
            reimbursed_amount = sum(
                (m.get("amount") or Decimal("0")) for m in matches)
        return_date = ret.get("return_date")
        safet_due = None
        safet_left = None
        if return_date is not None:
            safet_due = return_date + timedelta(days=SAFET_DAYS)
            safet_left = (safet_due - today).days
        adj_rows = []
        for key in (ret.get("fnsku"), ret.get("sku")):
            if key:
                adj_rows.extend(adjustments.get(key, []))
        adj_reasons = sorted({(a.get("reason") or "")
                              for a in adj_rows
                              if a.get("reason")})
        amount = ret.get("amount")
        out.append({
            "order_id": order_id,
            "sku": ret.get("sku", ""),
            "item_name": ret.get("item_name", ""),
            "return_date": return_date,
            "disposition": ret.get("disposition", ""),
            "reason": ret.get("reason", ""),
            "amount": amount,
            "reimbursed": bool(matches),
            "reimbursed_amount": (money(reimbursed_amount)
                                  if reimbursed_amount is not None
                                  else None),
            "safet_due": safet_due,
            "safet_days_left": safet_left,
            "safet_status": clock_status(safet_left),
            "adjustment_reasons": adj_reasons,
            "checked": reimb_rows is not None,
        })
    return out


def unreimbursed_total(candidates):
    """Total known money in unreimbursed candidates (rows with a
    known amount only — rows with no amount are not counted and
    not treated as $0)."""
    total = Decimal("0")
    known = 0
    unknown = 0
    for cand in candidates:
        if cand["reimbursed"]:
            continue
        if cand["amount"] is None:
            unknown += 1
        else:
            total += cand["amount"]
            known += 1
    return money(total), known, unknown


CLAIM_OUT = ("order_id", "sku", "item_name", "return_date",
             "amount", "reason", "disposition", "safet_due",
             "safet_days_left")


def write_claim_csv(path, candidates):
    """Export the unreimbursed candidates as a claim list to file
    by hand in Seller Central. Rows with no known amount keep an
    empty amount cell — the app never invents one."""
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CLAIM_OUT)
        writer.writeheader()
        for cand in candidates:
            if cand["reimbursed"]:
                continue
            writer.writerow({
                "order_id": cand["order_id"],
                "sku": cand["sku"],
                "item_name": cand["item_name"],
                "return_date": (cand["return_date"].isoformat()
                                if cand["return_date"] else ""),
                "amount": (f"{cand['amount']:.2f}"
                           if cand["amount"] is not None else ""),
                "reason": cand["reason"],
                "disposition": cand["disposition"],
                "safet_due": (cand["safet_due"].isoformat()
                              if cand["safet_due"] else ""),
                "safet_days_left": (cand["safet_days_left"]
                                    if cand["safet_days_left"]
                                    is not None else ""),
            })


# ----------------------------------------------------------------------
# Licence key
# ----------------------------------------------------------------------

def validate_key(key):
    """AMAZRET- + 8 hex digits, digit-sum mod 16 == 0."""
    key = key.strip().upper()
    if not KEY_RE.match(key):
        return False
    return sum(int(ch, 16) for ch in key.split("-")[1]) % 16 == 0
