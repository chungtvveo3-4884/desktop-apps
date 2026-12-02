#!/usr/bin/env python3
"""Etsy Shop Profit Calculator — fee engine (v1.0).

US Etsy fee table (rates in force in 2026 — verify on Etsy's site
before using the numbers to set real prices; Etsy changes fees by
country and over time):
  - Listing fee:            $0.20 per item sold
  - Transaction fee:        6.5% of the total charged to the buyer
                            (sale price + shipping charged)
  - Payment processing:     3% of the total charged + $0.25 (US)
  - Offsite Ads fee:        12% (under $10,000/year) or 15% of the
                            total charged, only when the order came
                            from an Offsite Ad
NOT included: regulatory operating fees (vary by country/state),
income tax, Etsy Ads (separate daily budget), currency conversion.

Money is Decimal, rounded half-up to the cent, per fee line — the
same way a seller sees each fee on a statement. Breakeven and
suggested prices are rounded UP to the cent, then nudged by 1 cent
until the app's own rounded fee math meets the target, so the
printed price always delivers at least the promised result.

Inputs are a dict:
  name, price, shipping_charged, materials, labor_hours,
  labor_rate, shipping_cost, offsite_ads ("none" | "12" | "15"),
  target_margin (percent, e.g. 40 for 40%)
"""

import csv
import json
import os
import re
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")
LISTING_FEE = Decimal("0.20")
TRANSACTION_RATE = Decimal("0.065")
PROCESSING_RATE = Decimal("0.03")
PROCESSING_FIXED = Decimal("0.25")
OFFSITE_RATES = {"none": Decimal("0"), "12": Decimal("0.12"),
                 "15": Decimal("0.15")}
VALID_ADS = tuple(OFFSITE_RATES)
KEY_PREFIX = "ETSYCALC-"
KEY_RE = re.compile(r"^ETSYCALC-[0-9A-F]{8}$")


def money(value):
    """Round a Decimal to the cent, half-up."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def ceil_cent(value):
    """Round a Decimal UP to the cent."""
    return value.quantize(CENT, rounding=ROUND_CEILING)


def parse_money(text, field="amount"):
    """Parse user-typed money: '$1,234.56', '29.99', '' -> 0.

    Raises ValueError on anything that is not a number, or on a
    negative value (a cost/price cannot be negative here).
    """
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


def parse_percent(text, field="percent"):
    """Parse a percent like '40' or '40%' -> Decimal('40')."""
    if text is None:
        return Decimal("0")
    cleaned = str(text).strip().replace("%", "")
    if cleaned == "":
        return Decimal("0")
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        raise ValueError(f"{field}: not a number: {text!r}")
    if value < 0 or value > 100:
        raise ValueError(f"{field}: must be 0-100: {text!r}")
    return value


def blank_inputs():
    return {"name": "", "price": Decimal("0"),
            "shipping_charged": Decimal("0"),
            "materials": Decimal("0"), "labor_hours": Decimal("0"),
            "labor_rate": Decimal("0"), "shipping_cost": Decimal("0"),
            "offsite_ads": "none", "target_margin": Decimal("40")}


def normalize_inputs(raw):
    """Coerce a raw dict (strings from the form / a sample / CSV)
    into typed inputs. Raises ValueError on bad numbers."""
    out = blank_inputs()
    out["name"] = str(raw.get("name", "") or "").strip()
    for field in ("price", "shipping_charged", "materials",
                  "shipping_cost"):
        out[field] = parse_money(raw.get(field, 0), field)
    out["labor_hours"] = parse_money(raw.get("labor_hours", 0),
                                     "labor_hours")
    out["labor_rate"] = parse_money(raw.get("labor_rate", 0),
                                    "labor_rate")
    ads = str(raw.get("offsite_ads", "none") or "none").strip()
    ads = ads.replace("%", "")
    if ads in ("0", "off", "no"):
        ads = "none"
    if ads not in OFFSITE_RATES:
        raise ValueError(f"offsite_ads: must be none/12/15, got {ads!r}")
    out["offsite_ads"] = ads
    out["target_margin"] = parse_percent(raw.get("target_margin", 40),
                                         "target_margin")
    return out


def fee_lines(inputs):
    """Per-line Etsy fees for one sale, each rounded to the cent.

    The fee base is the total charged to the buyer: sale price +
    shipping charged (Etsy charges transaction, processing and
    Offsite Ads fees on shipping charged too).
    """
    revenue = inputs["price"] + inputs["shipping_charged"]
    ads_rate = OFFSITE_RATES[inputs["offsite_ads"]]
    return {
        "revenue": money(revenue),
        "listing_fee": LISTING_FEE,
        "transaction_fee": money(revenue * TRANSACTION_RATE),
        "processing_fee": money(revenue * PROCESSING_RATE
                               + PROCESSING_FIXED),
        "offsite_ads_fee": money(revenue * ads_rate),
        "offsite_ads_rate": ads_rate,
    }


def calculate(inputs):
    """Full profit breakdown for one item. Returns a dict of
    Decimals (money) and one Decimal-or-None margin percent."""
    fees = fee_lines(inputs)
    total_fees = (fees["listing_fee"] + fees["transaction_fee"]
                  + fees["processing_fee"] + fees["offsite_ads_fee"])
    labor_cost = money(inputs["labor_hours"] * inputs["labor_rate"])
    total_costs = (money(inputs["materials"]) + labor_cost
                   + money(inputs["shipping_cost"]))
    net = money(fees["revenue"] - total_fees - total_costs)
    if fees["revenue"] > 0:
        margin = (net / fees["revenue"] * Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP)
    else:
        margin = None
    result = dict(fees)
    result.update({
        "labor_cost": labor_cost,
        "total_fees": money(total_fees),
        "total_costs": money(total_costs),
        "net_profit": net,
        "margin_pct": margin,
        "breakeven_price": breakeven_price(inputs),
        "suggested_price": suggested_price(inputs),
    })
    return result


def _variable_rate(inputs):
    """Combined percent-of-revenue fee rate (transaction +
    processing + Offsite Ads, if any)."""
    return (TRANSACTION_RATE + PROCESSING_RATE
            + OFFSITE_RATES[inputs["offsite_ads"]])


def _fixed_fees():
    """Fees that do not scale with revenue: listing + processing
    fixed part."""
    return LISTING_FEE + PROCESSING_FIXED


def breakeven_price(inputs):
    """Lowest sale price (to the cent) with net profit >= $0.

    Solves (P + S) * (1 - r) - fixed - costs = 0, then nudges up
    by 1 cent until the rounded fee math agrees. Returns None if
    the rate is >= 100% (impossible with real Etsy rates).
    """
    rate = _variable_rate(inputs)
    if rate >= 1:
        return None
    costs = (money(inputs["materials"])
             + money(inputs["labor_hours"] * inputs["labor_rate"])
             + money(inputs["shipping_cost"]))
    base = (_fixed_fees() + costs) / (Decimal("1") - rate)
    price = ceil_cent(base - inputs["shipping_charged"])
    if price < 0:
        price = Decimal("0.00")
    for _ in range(100):
        trial = dict(inputs, price=price)
        if calculate_no_recursive(trial)["net_profit"] >= 0:
            break
        price += CENT
    # Rounding can overshoot by a cent: step back down while the
    # rounded fee math still breaks even, so the printed price is
    # the lowest one that works.
    while price > 0:
        trial = dict(inputs, price=price - CENT)
        if calculate_no_recursive(trial)["net_profit"] >= 0:
            price -= CENT
        else:
            break
    return price


def suggested_price(inputs, target_margin=None):
    """Sale price (to the cent) that delivers the target margin
    (percent of revenue). Default: inputs['target_margin'].

    Solves revenue * (1 - r - m) = fixed + costs, then nudges up
    by 1 cent until the rounded fee math meets the target.
    Returns None when the target is unreachable (margin >= what
    is left after fees).
    """
    if target_margin is None:
        target_margin = inputs["target_margin"]
    target = Decimal(str(target_margin)) / Decimal("100")
    rate = _variable_rate(inputs)
    if target >= Decimal("1") - rate:
        return None
    costs = (money(inputs["materials"])
             + money(inputs["labor_hours"] * inputs["labor_rate"])
             + money(inputs["shipping_cost"]))
    base = (_fixed_fees() + costs) / (Decimal("1") - rate - target)
    price = ceil_cent(base - inputs["shipping_charged"])
    if price < 0:
        price = Decimal("0.00")
    for _ in range(200):
        trial = dict(inputs, price=price)
        result = calculate_no_recursive(trial)
        margin = result["margin_pct"]
        if margin is not None and margin >= Decimal(str(target_margin)):
            break
        price += CENT
    while price > 0:
        trial = dict(inputs, price=price - CENT)
        result = calculate_no_recursive(trial)
        margin = result["margin_pct"]
        if margin is not None and margin >= Decimal(str(target_margin)):
            price -= CENT
        else:
            break
    return price


def calculate_no_recursive(inputs):
    """calculate() without breakeven/suggested prices — used
    inside the price solvers so they do not recurse."""
    fees = fee_lines(inputs)
    total_fees = (fees["listing_fee"] + fees["transaction_fee"]
                  + fees["processing_fee"] + fees["offsite_ads_fee"])
    labor_cost = money(inputs["labor_hours"] * inputs["labor_rate"])
    total_costs = (money(inputs["materials"]) + labor_cost
                   + money(inputs["shipping_cost"]))
    net = money(fees["revenue"] - total_fees - total_costs)
    if fees["revenue"] > 0:
        margin = (net / fees["revenue"] * Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP)
    else:
        margin = None
    result = dict(fees)
    result.update({"labor_cost": labor_cost,
                   "total_fees": money(total_fees),
                   "total_costs": money(total_costs),
                   "net_profit": net, "margin_pct": margin})
    return result


def compare_prices(inputs, prices):
    """Net profit + margin at each of the given sale prices,
    same costs/fees. Returns a list of dicts."""
    rows = []
    for price in prices:
        trial = dict(inputs, price=parse_money(price, "price"))
        result = calculate_no_recursive(trial)
        rows.append({"price": money(trial["price"]),
                     "net_profit": result["net_profit"],
                     "margin_pct": result["margin_pct"]})
    return rows


# ----------------------------------------------------------------------
# Samples (plain "Key: value" text, like the other QA apps)
# ----------------------------------------------------------------------

SAMPLE_FIELDS = ("name", "price", "shipping_charged", "materials",
                 "labor_hours", "labor_rate", "shipping_cost",
                 "offsite_ads", "target_margin")

LABELS = {"name": "Item", "price": "Sale price",
          "shipping_charged": "Shipping charged",
          "materials": "Materials", "labor_hours": "Labor hours",
          "labor_rate": "Labor rate ($/h)",
          "shipping_cost": "Actual shipping cost",
          "offsite_ads": "Offsite Ads (none/12/15)",
          "target_margin": "Target margin (%)"}


def parse_sample(text):
    by_label = {label: field for field, label in LABELS.items()}
    raw = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        if key in by_label:
            raw[by_label[key]] = value.strip()
    return normalize_inputs(raw)


def render_sample(inputs):
    lines = []
    for field in SAMPLE_FIELDS:
        lines.append(f"{LABELS[field]}: {inputs[field]}")
    return "\n".join(lines) + "\n"


def render_result(name, inputs, result):
    """Plain-text export of one calculation."""
    def fmt(value):
        return f"${value:.2f}" if value is not None else "—"
    margin = (f"{result['margin_pct']:.2f}%"
              if result["margin_pct"] is not None else "—")
    lines = [
        f"Etsy Shop Profit Calculator — {name or 'Untitled item'}",
        f"Sale price: {fmt(inputs['price'])}  "
        f"(shipping charged: {fmt(inputs['shipping_charged'])})",
        f"Revenue: {fmt(result['revenue'])}",
        "--- Etsy fees (US table) ---",
        f"Listing fee: {fmt(result['listing_fee'])}",
        f"Transaction fee (6.5%): {fmt(result['transaction_fee'])}",
        f"Payment processing (3% + $0.25): "
        f"{fmt(result['processing_fee'])}",
    ]
    if result["offsite_ads_rate"] > 0:
        pct = int(result["offsite_ads_rate"] * 100)
        lines.append(f"Offsite Ads fee ({pct}%): "
                     f"{fmt(result['offsite_ads_fee'])}")
    lines += [
        f"Total Etsy fees: {fmt(result['total_fees'])}",
        "--- Costs ---",
        f"Materials: {fmt(money(inputs['materials']))}",
        f"Labor: {fmt(result['labor_cost'])}",
        f"Actual shipping: {fmt(money(inputs['shipping_cost']))}",
        f"Total costs: {fmt(result['total_costs'])}",
        "--- Result ---",
        f"Net profit: {fmt(result['net_profit'])}",
        f"Margin: {margin}",
        f"Breakeven price: {fmt(result['breakeven_price'])}",
        f"Suggested price ({inputs['target_margin']}% margin): "
        f"{fmt(result['suggested_price'])}",
        "Fees per US table; verify on Etsy before pricing for real.",
    ]
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------
# Batch CSV (Pro)
# ----------------------------------------------------------------------

BATCH_IN = ("name", "price", "shipping_charged", "materials",
            "labor_hours", "labor_rate", "shipping_cost",
            "offsite_ads", "target_margin")
BATCH_OUT = ("name", "price", "shipping_charged", "revenue",
             "listing_fee", "transaction_fee", "processing_fee",
             "offsite_ads_fee", "total_fees", "materials",
             "labor_cost", "shipping_cost", "total_costs",
             "net_profit", "margin_pct", "breakeven_price",
             "suggested_price", "error")


def batch_calculate(rows):
    """Compute one result per input row (dicts of raw strings).
    A row with bad numbers still returns a row, with the error
    in the 'error' column and blanks elsewhere."""
    out = []
    for raw in rows:
        try:
            inputs = normalize_inputs(raw)
            result = calculate(inputs)
            row = {
                "name": inputs["name"],
                "price": f"{inputs['price']:.2f}",
                "shipping_charged":
                    f"{inputs['shipping_charged']:.2f}",
                "revenue": f"{result['revenue']:.2f}",
                "listing_fee": f"{result['listing_fee']:.2f}",
                "transaction_fee": f"{result['transaction_fee']:.2f}",
                "processing_fee": f"{result['processing_fee']:.2f}",
                "offsite_ads_fee": f"{result['offsite_ads_fee']:.2f}",
                "total_fees": f"{result['total_fees']:.2f}",
                "materials": f"{money(inputs['materials']):.2f}",
                "labor_cost": f"{result['labor_cost']:.2f}",
                "shipping_cost":
                    f"{money(inputs['shipping_cost']):.2f}",
                "total_costs": f"{result['total_costs']:.2f}",
                "net_profit": f"{result['net_profit']:.2f}",
                "margin_pct": (f"{result['margin_pct']:.2f}"
                               if result["margin_pct"] is not None
                               else ""),
                "breakeven_price": (f"{result['breakeven_price']:.2f}"
                                    if result["breakeven_price"]
                                    is not None else ""),
                "suggested_price": (f"{result['suggested_price']:.2f}"
                                    if result["suggested_price"]
                                    is not None else ""),
                "error": "",
            }
        except ValueError as exc:
            row = {col: "" for col in BATCH_OUT}
            row["name"] = str(raw.get("name", ""))
            row["error"] = str(exc)
        out.append(row)
    return out


def read_batch_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def write_batch_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=BATCH_OUT)
        writer.writeheader()
        writer.writerows(rows)


# ----------------------------------------------------------------------
# Scenarios (Pro): named input sets saved to a local JSON file
# ----------------------------------------------------------------------

def load_scenarios(path):
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (ValueError, OSError):
        return []
    scenarios = []
    for item in data if isinstance(data, list) else []:
        try:
            inputs = normalize_inputs(item.get("inputs", {}))
            scenarios.append({"name": str(item.get("name", "")),
                              "inputs": inputs})
        except ValueError:
            continue
    return scenarios


def save_scenarios(path, scenarios):
    data = []
    for item in scenarios:
        serial = {field: str(item["inputs"][field])
                  for field in SAMPLE_FIELDS}
        data.append({"name": item["name"], "inputs": serial})
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)


def validate_key(key):
    """ETSYCALC- + 8 hex digits, digit-sum mod 16 == 0."""
    key = key.strip().upper()
    if not KEY_RE.match(key):
        return False
    return sum(int(ch, 16) for ch in key.split("-")[1]) % 16 == 0
