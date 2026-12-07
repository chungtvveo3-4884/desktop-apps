#!/usr/bin/env python3
"""Returns Watcher for Walmart — returns engine (v1.0).

What the app does, offline, manual-first:

Walmart announced on 06/11/2026 that from 01/2027 it enforces
Return Rate at the ITEM level: an item with a high rate of
seller-responsible returns can be warned about or temporarily
removed even when the account's overall rate still meets the
standard. The account-level standards are unchanged: at most 6%
for new items, 9% for resold items, measured over a rolling
60-day window.

What Walmart has NOT published (and the app never pretends
otherwise):
  - no item-level threshold — there is no published "safe"
    return rate per item, no exact start date inside January
    2027, and no minimum sample size. The app therefore NEVER
    shows a "safe threshold" column and never promises that an
    item is safe from removal. Flags use the 6%/9% ACCOUNT-level
    standards as a REFERENCE only, and every flag says so.
  - no returns API and no automatic download. The seller exports
    two CSV files by hand from Seller Center and imports them:
    the Returns report (what came back) and the Orders report
    (what sold — the denominator of every rate). The app never
    scrapes and never calls any Walmart service.

How a rate is computed:
  seller-fault return rate (SKU) =
      seller-responsible returned units in the last 60 days
      / units sold in the same 60 days.
  A second file — the Orders report — supplies units sold; the
  seller can also type units sold per SKU by hand. When a SKU
  has no sales data, its rate is UNKNOWN (shown as such, never
  guessed, never $0). A return whose reason cannot be
  classified is counted in total returns but NOT in the
  seller-fault rate, and is reported as unclassified.

Return reasons are classified by a documented keyword table
(see classify_reason). The table is transparent: the app shows
the classification of every reason it saw, and an unknown
reason is never silently assigned to either side.

Trend: the 60-day window is split into the recent 30 days and
the prior 30 days. A SKU is RISING when its recent-30-day
seller-fault rate is at least 1.5x the prior-30-day rate AND at
least 2 percentage points higher. Both halves need sales data;
otherwise the trend is unknown.

Flags:
  RED     — seller-fault rate above the 6% (new) / 9% (resold)
            account-level reference. The flag text says the
            reference is account-level, not item-level.
  YELLOW  — rate at or below the reference but RISING fast.
  OK      — rate known, at or below the reference, not rising.
  UNKNOWN — no sales data, so no rate could be computed.

The app only WATCHES and suggests fixes (packaging, listing
accuracy, pick/pack checks keyed to the top return reasons).
It never predicts whether Walmart will remove a listing, and
it never files anything anywhere.

Money is Decimal, rounded half-up to the cent.
Dates are datetime.date; every rate function takes an explicit
`today` so tests are deterministic.
"""

import csv
import json
import os
import re
from collections import Counter
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")
KEY_PREFIX = "WALRET-"
KEY_RE = re.compile(r"^WALRET-[0-9A-F]{8}$")

# Walmart account-level standards (unchanged by the 01/2027
# item-level enforcement). These are REFERENCES for the flags,
# not published item-level thresholds.
REFERENCE_NEW = Decimal("0.06")     # 6% — new items
REFERENCE_RESOLD = Decimal("0.09")  # 9% — resold items
WINDOW_DAYS = 60
TREND_RATIO = Decimal("1.5")
TREND_MIN_RISE = Decimal("0.02")    # +2 percentage points
FREE_SKU_LIMIT = 10
FREE_STORE_LIMIT = 1

CONDITIONS = ("new", "resold")
CONDITION_LABELS = {"new": "New", "resold": "Resold"}


def reference_for(condition):
    """Account-level reference rate for a condition."""
    return (REFERENCE_RESOLD if condition == "resold"
            else REFERENCE_NEW)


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
    MM/DD/YYYY is tried before DD/MM/YYYY because Walmart
    reports use the US format."""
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


def parse_int(text, field="quantity"):
    """Parse a whole number; '' -> 0. Raises ValueError."""
    if text is None:
        return 0
    if isinstance(text, int):
        value = text
    else:
        cleaned = str(text).strip().replace(",", "")
        if cleaned == "":
            return 0
        try:
            value = int(cleaned)
        except ValueError:
            raise ValueError(f"{field}: not a whole number: "
                             f"{text!r}")
    if value < 0:
        raise ValueError(f"{field}: must not be negative: {text!r}")
    return value


# ----------------------------------------------------------------------
# Return-reason classification
# ----------------------------------------------------------------------
# Walmart return reasons, grouped by who is normally responsible.
# Matching is case-insensitive, substring-based, on a normalized
# reason string. Anything that matches nothing is "unclassified":
# counted in total returns, NOT in the seller-fault rate, and
# reported as such. An empty reason is also unclassified.

SELLER_FAULT_KEYS = (
    "damag",        # damaged / damaged in transit
    "defect",       # defective / defect
    "wrong item", "wrong product", "incorrect item",
    "not as described", "not as pictured", "misleading",
    "missing part", "missing piece", "missing accessor",
    "incomplete", "broken", "does not work", "doesn't work",
    "not working", "dead on arrival", "used item",
    "expired", "wrong size", "wrong color", "wrong colour",
)
BUYER_KEYS = (
    "changed mind", "change of mind", "no longer need",
    "no longer want", "ordered wrong", "ordered the wrong",
    "ordered by mistake",
    "didn't like", "didnt like", "don't like", "dont like",
    "better price", "found cheaper", "impulse",
    "bought wrong", "duplicate order",
)
OTHER_KEYS = (
    "arrived late", "late delivery", "delivery delay",
    "shipping delay", "never arrived", "lost in transit",
    "package lost",
)


def _norm_reason(text):
    text = re.sub(r"[^a-z0-9 ]", " ", str(text or "").lower())
    return re.sub(r"\s+", " ", text).strip()


def classify_reason(reason):
    """Classify one return reason string.
    Returns 'seller', 'buyer', 'other', or 'unclassified'."""
    text = _norm_reason(reason)
    if not text:
        return "unclassified"
    # Buyer phrases first: "ordered the wrong item" contains
    # "wrong item", which on its own is a seller fault — the
    # buyer phrasing must win.
    for key in BUYER_KEYS:
        if _norm_reason(key) in text:
            return "buyer"
    for key in SELLER_FAULT_KEYS:
        if _norm_reason(key) in text:
            return "seller"
    for key in OTHER_KEYS:
        if _norm_reason(key) in text:
            return "other"
    return "unclassified"


# Suggested fixes keyed to the top seller-fault reason of a SKU.
# Generic operational guidance, not Walmart's wording.
FIX_SUGGESTIONS = {
    "seller": "Review packaging and supplier quality — most "
              "seller-fault returns here are damage/defect.",
    "damaged": "Add protective padding; check the box size; "
               "review the carrier and the supplier's packing.",
    "defective": "Check the batch with the supplier; add a "
                 "pre-ship function test for this item.",
    "wrong item": "Check pick/pack: verify the SKU label and "
                  "the bin location before sealing the box.",
    "not as described": "Fix the photos and description — "
                        "check size, material and colour claims "
                        "against the real item.",
    "missing parts": "Add a packing checklist; count parts "
                     "before sealing the box.",
}


def suggestion_for(reason):
    """One-line fix suggestion for a top return reason."""
    text = str(reason or "").lower()
    if "damag" in text:
        return FIX_SUGGESTIONS["damaged"]
    if "defect" in text or "does not work" in text \
            or "not working" in text or "broken" in text:
        return FIX_SUGGESTIONS["defective"]
    if "wrong item" in text or "wrong product" in text \
            or "incorrect item" in text:
        return FIX_SUGGESTIONS["wrong item"]
    if "not as described" in text or "not as pictured" in text \
            or "misleading" in text:
        return FIX_SUGGESTIONS["not as described"]
    if "missing part" in text or "missing piece" in text \
            or "missing accessor" in text or "incomplete" in text:
        return FIX_SUGGESTIONS["missing parts"]
    if classify_reason(reason) == "seller":
        return FIX_SUGGESTIONS["seller"]
    return ("Review the listing and the packing for this item.")


# ----------------------------------------------------------------------
# CSV import — column auto-detection
# ----------------------------------------------------------------------
# The Walmart Returns report and Orders report were NOT available
# to verify while building this app (no Seller Center account),
# so the importer maps common header variants and reports exactly
# which required column it could not find instead of guessing.
# Assumed Returns report columns: Order ID, Return Date, SKU,
# Item Name, Quantity, Refund Amount, Return Reason, Condition.
# Assumed Orders report columns: Order ID, Order Date, SKU,
# Item Name, Quantity. A row with no order id is rejected; a
# row with no return/order date is rejected.

COLUMN_SYNONYMS = {
    "order_id": ("orderid", "ordernumber", "orderno", "order"),
    "return_date": ("returndate", "returnrequestdate",
                    "requestdate", "date"),
    "order_date": ("orderdate", "date"),
    "sku": ("sku", "seller sku", "sellersku"),
    "item_name": ("itemname", "productname", "product", "title",
                  "item"),
    "quantity": ("quantity", "qty", "units"),
    "amount": ("amount", "refundamount", "refund", "total",
               "price", "ordertotal", "refundtotal"),
    "reason": ("reason", "returnreason", "returnreasoncode"),
    "condition": ("condition", "itemcondition"),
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


def _parse_condition(text):
    """Normalize a condition cell: 'resold'/'used' -> resold,
    anything else (incl. empty) -> new."""
    cleaned = str(text or "").strip().lower()
    if cleaned in ("resold", "used", "refurbished", "open box",
                   "open-box"):
        return "resold"
    return "new"


def read_returns_csv(path):
    """Read a Walmart Returns report CSV.
    Returns (rows, errors, missing): rows are typed dicts,
    errors are (line, reason) for rows that could not be read,
    missing lists required columns with no matching header.
    Required: order_id, return_date, sku."""
    wanted = ("order_id", "return_date", "sku", "item_name",
              "quantity", "amount", "reason", "condition")
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        mapping, missing = detect_columns(reader.fieldnames, wanted)
        missing_required = [f for f in
                            ("order_id", "return_date", "sku")
                            if f in missing]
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
                    if field == "return_date":
                        row[field] = (parse_date(value, field)
                                      if value else None)
                    elif field == "amount":
                        row[field] = (parse_money(value, field)
                                      if value else None)
                    elif field == "quantity":
                        row[field] = (parse_int(value, field)
                                      if value else 1)
                    elif field == "condition":
                        row[field] = _parse_condition(value)
                    else:
                        row[field] = value
                if not row.get("order_id"):
                    raise ValueError("order_id: required")
                if row.get("return_date") is None:
                    raise ValueError("return_date: required")
                if not row.get("sku"):
                    raise ValueError("sku: required")
                row.setdefault("item_name", "")
                row.setdefault("quantity", 1)
                row.setdefault("amount", None)
                row.setdefault("reason", "")
                row.setdefault("condition", "new")
                row["fault"] = classify_reason(row["reason"])
                rows.append(row)
            except (ValueError, TypeError) as exc:
                errors.append((lineno, str(exc)))
    return rows, errors, missing_required


def read_orders_csv(path):
    """Read a Walmart Orders report CSV (units sold).
    Returns (rows, errors, missing). Required: order_id,
    order_date, sku."""
    wanted = ("order_id", "order_date", "sku", "item_name",
              "quantity")
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        mapping, missing = detect_columns(reader.fieldnames, wanted)
        missing_required = [f for f in
                            ("order_id", "order_date", "sku")
                            if f in missing]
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
                    if field == "order_date":
                        row[field] = (parse_date(value, field)
                                      if value else None)
                    elif field == "quantity":
                        row[field] = (parse_int(value, field)
                                      if value else 1)
                    else:
                        row[field] = value
                if not row.get("order_id"):
                    raise ValueError("order_id: required")
                if row.get("order_date") is None:
                    raise ValueError("order_date: required")
                if not row.get("sku"):
                    raise ValueError("sku: required")
                row.setdefault("item_name", "")
                row.setdefault("quantity", 1)
                rows.append(row)
            except (ValueError, TypeError) as exc:
                errors.append((lineno, str(exc)))
    return rows, errors, missing_required


# ----------------------------------------------------------------------
# Per-SKU statistics over the rolling 60-day window
# ----------------------------------------------------------------------

def _in_window(day, start, end):
    return day is not None and start <= day <= end


def _rate(numerator, denominator):
    """Decimal rate, or None when there is no denominator.
    A zero denominator means 'unknown', never 0%."""
    if denominator is None or denominator <= 0:
        return None
    return Decimal(numerator) / Decimal(denominator)


def compute_sku_stats(returns_rows, sales_rows, today,
                      manual_sold=None, condition_overrides=None):
    """Aggregate returns + sales into one row per SKU.
    `returns_rows` / `sales_rows` are the typed dicts from the
    CSV readers (each row may carry a 'store' key). `manual_sold`
    maps sku -> units sold in the window (hand-entered, used
    only when no Orders report covers that SKU).
    `condition_overrides` maps sku -> 'new'/'resold'.
    Returns a list of dicts sorted by risk (RED first, then
    YELLOW, then by seller-fault rate desc, then SKU).
    Every rate is a Decimal or None (unknown)."""
    start = today - timedelta(days=WINDOW_DAYS - 1)
    mid = today - timedelta(days=29)  # recent 30d starts here
    manual_sold = manual_sold or {}
    condition_overrides = condition_overrides or {}

    per_sku = {}

    def entry(sku):
        return per_sku.setdefault(sku, {
            "sku": sku, "item_name": "",
            "condition": "new",
            "sold": 0, "sold_known": False,
            "sold_recent": 0, "sold_prior": 0,
            "returns_total": 0, "returns_seller": 0,
            "returns_buyer": 0, "returns_other": 0,
            "returns_unclassified": 0,
            "seller_recent": 0, "seller_prior": 0,
            "reasons": Counter(), "seller_reasons": Counter(),
        })

    for row in returns_rows:
        if not _in_window(row["return_date"], start, today):
            continue
        sku = row["sku"]
        ent = entry(sku)
        if row.get("item_name"):
            ent["item_name"] = row["item_name"]
        if row.get("condition") in CONDITIONS:
            ent["condition"] = row["condition"]
        qty = row.get("quantity") or 1
        ent["returns_total"] += qty
        fault = row.get("fault") or classify_reason(row["reason"])
        if fault == "seller":
            ent["returns_seller"] += qty
            if row["return_date"] >= mid:
                ent["seller_recent"] += qty
            else:
                ent["seller_prior"] += qty
        elif fault == "buyer":
            ent["returns_buyer"] += qty
        elif fault == "other":
            ent["returns_other"] += qty
        else:
            ent["returns_unclassified"] += qty
        reason = row.get("reason") or "(no reason given)"
        ent["reasons"][reason] += qty
        if fault == "seller":
            ent["seller_reasons"][reason] += qty

    for row in sales_rows:
        if not _in_window(row["order_date"], start, today):
            continue
        sku = row["sku"]
        ent = entry(sku)
        if row.get("item_name") and not ent["item_name"]:
            ent["item_name"] = row["item_name"]
        qty = row.get("quantity") or 1
        ent["sold"] += qty
        ent["sold_known"] = True
        if row["order_date"] >= mid:
            ent["sold_recent"] += qty
        else:
            ent["sold_prior"] += qty

    for sku, units in manual_sold.items():
        ent = entry(sku)
        if not ent["sold_known"]:
            ent["sold"] = units
            ent["sold_known"] = True
            # Hand-entered units cover the whole window; the
            # trend split cannot be derived from them.
            ent["sold_recent"] = None
            ent["sold_prior"] = None

    for sku, condition in condition_overrides.items():
        if sku in per_sku and condition in CONDITIONS:
            per_sku[sku]["condition"] = condition

    out = []
    for sku, ent in per_sku.items():
        condition = ent["condition"]
        reference = reference_for(condition)
        sold = ent["sold"] if ent["sold_known"] else None
        rate_seller = _rate(ent["returns_seller"], sold)
        rate_total = _rate(ent["returns_total"], sold)
        if ent["sold_recent"] is None or ent["sold_prior"] is None:
            rate_recent = rate_prior = None
        else:
            rate_recent = _rate(ent["seller_recent"],
                                ent["sold_recent"])
            rate_prior = _rate(ent["seller_prior"],
                               ent["sold_prior"])
        rising = False
        if rate_recent is not None and rate_prior is not None:
            rising = (rate_recent >= TREND_RATIO * rate_prior
                      and rate_recent - rate_prior >= TREND_MIN_RISE)
        if rate_seller is None:
            flag = "UNKNOWN"
        elif rate_seller > reference:
            flag = "RED"
        elif rising:
            flag = "YELLOW"
        else:
            flag = "OK"
        top_reason = (ent["seller_reasons"].most_common(1)[0][0]
                      if ent["seller_reasons"] else
                      (ent["reasons"].most_common(1)[0][0]
                       if ent["reasons"] else ""))
        top_count = (ent["seller_reasons"].most_common(1)[0][1]
                     if ent["seller_reasons"] else
                     (ent["reasons"].most_common(1)[0][1]
                      if ent["reasons"] else 0))
        out.append({
            "sku": sku,
            "item_name": ent["item_name"],
            "condition": condition,
            "reference": reference,
            "sold": sold,
            "returns_total": ent["returns_total"],
            "returns_seller": ent["returns_seller"],
            "returns_buyer": ent["returns_buyer"],
            "returns_other": ent["returns_other"],
            "returns_unclassified": ent["returns_unclassified"],
            "rate_seller": rate_seller,
            "rate_total": rate_total,
            "rate_recent": rate_recent,
            "rate_prior": rate_prior,
            "rising": rising,
            "flag": flag,
            "top_reason": top_reason,
            "top_reason_count": top_count,
            "reasons": dict(ent["reasons"]),
            "seller_reasons": dict(ent["seller_reasons"]),
        })

    rank = {"RED": 0, "YELLOW": 1, "UNKNOWN": 2, "OK": 3}
    out.sort(key=lambda s: (
        rank[s["flag"]],
        -(s["rate_seller"] or Decimal("0")),
        -s["returns_seller"],
        s["sku"]))
    return out


def flag_text(stat):
    """One-line explanation of a flag, always stating the
    reference is account-level, never item-level."""
    rate = stat["rate_seller"]
    ref = stat["reference"]
    if stat["flag"] == "UNKNOWN":
        return ("Rate unknown — no sales data for this SKU. "
                "Import the Orders report or enter units sold.")
    if stat["flag"] == "RED":
        return (f"Seller-fault rate {rate:.2%} is above the "
                f"{ref:.0%} account-level reference "
                f"({stat['condition']}). Walmart has not published "
                f"an item-level threshold — this flag uses the "
                f"account-level standard as a reference only.")
    if stat["flag"] == "YELLOW":
        return (f"Rate {rate:.2%} is below the {ref:.0%} "
                f"account-level reference but rising fast "
                f"({stat['rate_prior']:.2%} → "
                f"{stat['rate_recent']:.2%} over the last 30 days).")
    return (f"Rate {rate:.2%} is below the {ref:.0%} "
            f"account-level reference and not rising.")


def render_action_report(stats, today):
    """Plain-text action list for flagged SKUs (Pro)."""
    flagged = [s for s in stats if s["flag"] in ("RED", "YELLOW")]
    lines = ["Returns Watcher for Walmart — action list",
             f"Window: last {WINDOW_DAYS} days to "
             f"{today.isoformat()}.",
             f"{len(flagged)} SKU(s) flagged out of "
             f"{len(stats)} tracked.", ""]
    for stat in flagged:
        lines.append(
            f"{stat['sku']} — {stat['item_name'] or '(no name)'} "
            f"[{stat['flag']}]")
        lines.append(f"  {flag_text(stat)}")
        sold = (str(stat["sold"]) if stat["sold"] is not None
                else "unknown")
        lines.append(
            f"  Sold: {sold} · seller-fault returns: "
            f"{stat['returns_seller']} of "
            f"{stat['returns_total']} total")
        if stat["top_reason"]:
            lines.append(
                f"  Top reason: {stat['top_reason']} "
                f"(x{stat['top_reason_count']}) — "
                f"{suggestion_for(stat['top_reason'])}")
        lines.append("")
    lines.append("Flags use the 6% (new) / 9% (resold) "
                 "account-level standards as a reference only. "
                 "Walmart has not published an item-level "
                 "threshold, and this app never predicts whether "
                 "Walmart will remove a listing.")
    return "\n".join(lines) + "\n"


ACTION_OUT = ("sku", "item_name", "condition", "sold",
              "returns_total", "returns_seller", "rate_seller",
              "rate_recent", "rate_prior", "flag", "top_reason",
              "top_reason_count", "suggested_fix")


def write_action_csv(path, stats):
    """Export all SKU stats as the action list (Pro). Rates are
    written as percentages with 2 decimals; unknown rates stay
    empty — never 0%."""
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=ACTION_OUT)
        writer.writeheader()
        for stat in stats:
            writer.writerow({
                "sku": stat["sku"],
                "item_name": stat["item_name"],
                "condition": stat["condition"],
                "sold": (stat["sold"] if stat["sold"] is not None
                         else ""),
                "returns_total": stat["returns_total"],
                "returns_seller": stat["returns_seller"],
                "rate_seller": (f"{stat['rate_seller']:.2%}"
                                if stat["rate_seller"] is not None
                                else ""),
                "rate_recent": (f"{stat['rate_recent']:.2%}"
                                if stat["rate_recent"] is not None
                                else ""),
                "rate_prior": (f"{stat['rate_prior']:.2%}"
                               if stat["rate_prior"] is not None
                               else ""),
                "flag": stat["flag"],
                "top_reason": stat["top_reason"],
                "top_reason_count": stat["top_reason_count"],
                "suggested_fix": (suggestion_for(stat["top_reason"])
                                  if stat["flag"] in ("RED", "YELLOW")
                                  else ""),
            })


# ----------------------------------------------------------------------
# Persistence (local JSON, next to the script)
# ----------------------------------------------------------------------

def _serial_row(row):
    out = dict(row)
    for key in ("return_date", "order_date"):
        if key in out:
            out[key] = (out[key].isoformat()
                        if out[key] is not None else "")
    if "amount" in out:
        out["amount"] = (str(out["amount"])
                         if out["amount"] is not None else "")
    return out


def _deserial_row(raw, kind):
    out = dict(raw)
    for key in ("return_date", "order_date"):
        if key in out:
            out[key] = (parse_date(out[key], key)
                        if out[key] else None)
    if "amount" in out:
        out["amount"] = (parse_money(out["amount"], "amount")
                         if out["amount"] not in (None, "")
                         else None)
    out["quantity"] = parse_int(out.get("quantity", 1), "quantity")
    out.setdefault("item_name", "")
    out.setdefault("reason", "")
    out.setdefault("condition", "new")
    if not out.get("order_id") or not out.get("sku"):
        raise ValueError("order_id and sku: required")
    if kind == "returns" and out.get("return_date") is None:
        raise ValueError("return_date: required")
    if kind == "sales" and out.get("order_date") is None:
        raise ValueError("order_date: required")
    if kind == "returns":
        out["fault"] = classify_reason(out["reason"])
    return out


def load_data(path):
    """Load saved returns + sales + manual units + stores.
    Missing/corrupt file -> empty defaults; a bad row is
    skipped, never fixed up silently."""
    empty = {"returns": [], "sales": [], "manual_sold": {},
             "conditions": {}, "stores": ["Default store"],
             "store": "Default store"}
    if not os.path.exists(path):
        return empty
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (ValueError, OSError):
        return empty
    if not isinstance(data, dict):
        return empty
    out = dict(empty)
    for kind in ("returns", "sales"):
        rows = []
        for item in data.get(kind, []):
            try:
                rows.append(_deserial_row(item, kind))
            except ValueError:
                continue
        out[kind] = rows
    if isinstance(data.get("manual_sold"), dict):
        manual = {}
        for sku, units in data["manual_sold"].items():
            try:
                manual[str(sku)] = parse_int(units, "units")
            except ValueError:
                continue
        out["manual_sold"] = manual
    if isinstance(data.get("conditions"), dict):
        out["conditions"] = {
            str(k): v for k, v in data["conditions"].items()
            if v in CONDITIONS}
    if isinstance(data.get("stores"), list) and data["stores"]:
        out["stores"] = [str(s) for s in data["stores"]]
    if data.get("store") in out["stores"]:
        out["store"] = data["store"]
    return out


def save_data(path, data):
    serial = {
        "returns": [_serial_row(r) for r in data["returns"]],
        "sales": [_serial_row(r) for r in data["sales"]],
        "manual_sold": data["manual_sold"],
        "conditions": data["conditions"],
        "stores": data["stores"],
        "store": data["store"],
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(serial, fh, indent=2)


# ----------------------------------------------------------------------
# Licence key
# ----------------------------------------------------------------------

def validate_key(key):
    """WALRET- + 8 hex digits, digit-sum mod 16 == 0."""
    key = key.strip().upper()
    if not KEY_RE.match(key):
        return False
    return sum(int(ch, 16) for ch in key.split("-")[1]) % 16 == 0
