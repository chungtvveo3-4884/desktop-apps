#!/usr/bin/env python3
"""Generate realistic sample CSVs for Year-End Tax (v1.0).

Run from 20_YearEndTax/:
    python3 tests/make_samples.py
Writes samples/*.csv. Every figure below is fixed and hand-checked
in test_desktop.py — change a number here and the tests must change.

Shop: CozyCeramics (Etsy + Shopify), CozyCeramics-Amazon (Amazon),
CozyCeramics-eBay (eBay). Tax year 2026.

ETSY statement (monthly statement format: Amount bundles item +
shipping + tax; Fees & Taxes is what Etsy took):
  2026-01-05 Sale 37.39 fees 4.30 | 2026-01-12 Sale 42.79 fees 4.92
  2026-02-03 Sale 72.79 fees 8.37 | 2026-02-20 Refund -37.39 fees 0
  2026-03-08 Sale 59.98 fees 6.90 | 2026-03-15 Sale 37.39 fees 4.30
  -> gross 250.34, refunds 37.39, fees 28.79, net 184.16,
     est 1099-K 212.95 (250.34 - 37.39), 5 sales, 1 refund.
ETSY sold orders (same shop, same orders — used to test the merge):
  01/05/2026 #1001 29.99 + 5.00 ship + 2.40 tax
  01/12/2026 #1002 34.99 + 5.00 + 2.80
  02/03/2026 #1003 59.99 + 8.00 + 4.80
  02/20/2026 #1001 -29.99 - 5.00 - 2.40 (refund)
  03/08/2026 #1004 49.98 + 6.00 + 4.00
  03/15/2026 #1005 29.99 + 5.00 + 2.40
  -> merged Etsy: gross 204.94, shipping 29.00, tax 16.40,
     fees 28.79 (from statement), refunds 37.39, net 167.76,
     est 1099-K 204.94 + 29.00 + 16.40 - 37.39 = 212.95
     (same as statement-only estimate — good sanity check).

AMAZON payments (tab-delimited Transaction View):
  2026-01-10 Order 111-1111111-1111111: sales 29.99, sales tax 2.40,
    shipping credits 5.00, shipping credits tax 0.40,
    marketplace withheld tax 2.80 (= 2.40 + 0.40, same tax),
    selling fees 4.50
  2026-02-15 Order 111-2222222-2222222: sales 59.99, sales tax 4.80,
    shipping credits 8.00, shipping credits tax 0.64,
    marketplace withheld tax 5.44, selling fees 9.00, FBA fees 3.50
  2026-03-01 Refund 111-1111111-1111111: sales -29.99, sales tax
    -2.40, shipping credits -5.00, shipping credits tax -0.40,
    marketplace withheld tax -2.80, selling fees -4.50
  -> gross 89.98 (sales only; the refund is counted under
     refunds, Schedule C style), shipping 13.00, tax 8.24,
     fees 12.50, refunds 37.79, net 52.69,
     est 1099-K 89.98 + 13.00 + 8.24 - 37.79 = 73.43.

EBAY payments:
  2026-01-08 Sale #12-12345-12345 Vintage Lamp: subtotal 49.99,
    shipping 8.50, tax collected by eBay 4.00, final value fee 6.50
  2026-02-14 Sale #12-12345-12346 Brass Clock: subtotal 89.99,
    shipping 0.00, tax 7.20, fee 11.70
  2026-03-02 Refund #12-12345-12345: -49.99, -8.50, -4.00, fee 0
  -> gross 139.98 (sales only), shipping 8.50, tax 11.20,
     fees 18.20, refunds 62.49, net 67.79,
     est 1099-K 139.98 + 8.50 + 11.20 - 62.49 = 97.19.

SHOPIFY orders:
  #1001 2026-01-15 paid: subtotal 29.99, shipping 5.00, taxes 2.40
  #1002 2026-02-20 paid: subtotal 59.99, shipping 8.00, taxes 4.80
    (two line items on this order: Vase Set 59.99 + a second line
    item 0.00 — tests that order-level amounts count once)
  #1003 2026-03-05 refunded: subtotal -29.99, shipping -5.00,
    taxes -2.40
  -> gross 89.98 (sales only), shipping 13.00, tax 7.20,
     fees 0 (orders export), refunds 37.39, net 89.98 + 13.00
     - 37.39 = 65.59, est 1099-K 89.98 + 13.00 + 7.20 - 37.39
     = 72.79.
SHOPIFY payouts (fees only):
  2026-01-31 payout: gross 37.39, fees 1.40, net 35.99
  2026-02-28 payout: gross 72.79, fees 2.70, net 70.09
  -> Shopify fees 4.10 total; merged Shopify net 61.49,
     est 1099-K unchanged 72.79.
"""

import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "samples")


def write(name, header, rows, delimiter=","):
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=delimiter)
        w.writerow(header)
        w.writerows(rows)
    return path


def main():
    os.makedirs(OUT, exist_ok=True)
    # Etsy monthly statement.
    write("etsy_statement_2026.csv",
          ["Date", "Type", "Title", "Info", "Currency", "Amount",
           "Fees & Taxes", "Net"],
          [
              ["2026-01-05", "Sale", "Ceramic Mug - Blue",
               "Order #1001", "USD", "37.39", "4.30", "33.09"],
              ["2026-01-12", "Sale", "Ceramic Mug - Red",
               "Order #1002", "USD", "42.79", "4.92", "37.87"],
              ["2026-02-03", "Sale", "Vase Set", "Order #1003",
               "USD", "72.79", "8.37", "64.42"],
              ["2026-02-20", "Refund", "Ceramic Mug - Blue",
               "Order #1001", "USD", "-37.39", "0.00", "-37.39"],
              ["2026-03-08", "Sale", "Plate Set", "Order #1004",
               "USD", "59.98", "6.90", "53.08"],
              ["2026-03-15", "Sale", "Ceramic Mug - Blue",
               "Order #1005", "USD", "37.39", "4.30", "33.09"],
          ])
    # Etsy Sold Orders (Download Data).
    write("etsy_sold_orders_2026.csv",
          ["Sale Date", "Order ID", "Buyer User ID", "Buyer Name",
           "Item Name", "Item Price", "Quantity", "Currency",
           "Shipping", "Sales Tax", "Order Total"],
          [
              ["01/05/2026", "1001", "buyer1", "Alice",
               "Ceramic Mug - Blue", "29.99", "1", "USD", "5.00",
               "2.40", "37.39"],
              ["01/12/2026", "1002", "buyer2", "Bob",
               "Ceramic Mug - Red", "34.99", "1", "USD", "5.00",
               "2.80", "42.79"],
              ["02/03/2026", "1003", "buyer3", "Carol",
               "Vase Set", "59.99", "1", "USD", "8.00", "4.80",
               "72.79"],
              ["02/20/2026", "1001", "buyer1", "Alice",
               "Ceramic Mug - Blue", "-29.99", "1", "USD", "-5.00",
               "-2.40", "-37.39"],
              ["03/08/2026", "1004", "buyer4", "Dan",
               "Plate Set", "49.98", "1", "USD", "6.00", "4.00",
               "59.98"],
              ["03/15/2026", "1005", "buyer5", "Erin",
               "Ceramic Mug - Blue", "29.99", "1", "USD", "5.00",
               "2.40", "37.39"],
          ])
    # Amazon Payments Transaction View (tab-delimited, as exported).
    write("amazon_payments_2026.txt",
          ["date/time", "settlement id", "type", "order id", "sku",
           "description", "quantity", "marketplace", "fulfillment",
           "order city", "order state", "order postal",
           "tax collection model", "product sales",
           "product sales tax", "shipping credits",
           "shipping credits tax", "gift wrap credits",
           "giftwrap credits tax", "promotional rebates",
           "promotional rebates tax", "marketplace withheld tax",
           "selling fees", "fba fees", "other transaction fees",
           "other", "total"],
          [
              ["2026-01-10 08:00:00 PST", "S1", "Order",
               "111-1111111-1111111", "MUG-BLUE", "Ceramic Mug Blue",
               "1", "Amazon.com", "Merchant", "Austin", "TX", "78701",
               "MarketplaceFacilitator", "29.99", "2.40", "5.00",
               "0.40", "0", "0", "0", "0", "2.80", "4.50", "0", "0",
               "0", "30.49"],
              ["2026-02-15 09:30:00 PST", "S2", "Order",
               "111-2222222-2222222", "VASE-SET", "Vase Set",
               "1", "Amazon.com", "Amazon", "Dallas", "TX", "75201",
               "MarketplaceFacilitator", "59.99", "4.80", "8.00",
               "0.64", "0", "0", "0", "0", "5.44", "9.00", "3.50",
               "0", "0", "55.49"],
              ["2026-03-01 10:00:00 PST", "S3", "Refund",
               "111-1111111-1111111", "MUG-BLUE", "Ceramic Mug Blue",
               "1", "Amazon.com", "Merchant", "Austin", "TX", "78701",
               "MarketplaceFacilitator", "-29.99", "-2.40", "-5.00",
               "-0.40", "0", "0", "0", "0", "-2.80", "-4.50", "0",
               "0", "0", "-30.49"],
          ], delimiter="\t")
    # eBay Payments Transaction report.
    write("ebay_payments_2026.csv",
          ["Transaction creation date", "Transaction type",
           "Payout ID", "Order number", "Item number", "Item title",
           "Quantity", "Buyer name", "Item subtotal",
           "Shipping and handling", "Sales tax collected by eBay",
           "Seller collected tax", "Transaction total",
           "Transaction currency", "Fee type", "Fee amount"],
          [
              ["2026-01-08", "Sale", "P1", "12-12345-12345",
               "123456789012", "Vintage Lamp", "1", "Frank",
               "49.99", "8.50", "4.00", "0.00", "62.49", "USD",
               "Final value fee", "6.50"],
              ["2026-02-14", "Sale", "P2", "12-12345-12346",
               "123456789013", "Brass Clock", "1", "Grace",
               "89.99", "0.00", "7.20", "0.00", "97.19", "USD",
               "Final value fee", "11.70"],
              ["2026-03-02", "Refund", "P3", "12-12345-12345",
               "123456789012", "Vintage Lamp", "1", "Frank",
               "-49.99", "-8.50", "-4.00", "0.00", "-62.49", "USD",
               "", "0.00"],
          ])
    # Shopify orders export.
    write("shopify_orders_2026.csv",
          ["Name", "Email", "Financial Status", "Paid at",
           "Fulfillment Status", "Fulfilled at",
           "Accepts Marketing", "Currency", "Subtotal", "Shipping",
           "Taxes", "Discount Codes", "Discount Amount",
           "Tax 1 Name", "Tax 1 Value", "Tax 2 Name", "Tax 2 Value",
           "Lineitem name", "Lineitem quantity", "Lineitem price",
           "Lineitem compare at price", "Lineitem sku",
           "Lineitem requires shipping", "Lineitem taxable",
           "Lineitem fulfillment status", "Billing Name"],
          [
              ["#1001", "a@example.com", "paid",
               "2026-01-15 10:00:00 -0500", "fulfilled",
               "2026-01-16 09:00:00 -0500", "yes", "USD", "29.99",
               "5.00", "2.40", "", "0.00", "State Tax", "2.40", "",
               "", "Ceramic Mug Blue", "1", "29.99", "", "MUG-BLUE",
               "true", "true", "fulfilled", "Alice"],
              ["#1002", "b@example.com", "paid",
               "2026-02-20 11:00:00 -0500", "fulfilled",
               "2026-02-21 09:00:00 -0500", "yes", "USD", "59.99",
               "8.00", "4.80", "", "0.00", "State Tax", "4.80", "",
               "", "Vase Set", "1", "59.99", "", "VASE-SET",
               "true", "true", "fulfilled", "Bob"],
              ["#1002", "b@example.com", "paid",
               "2026-02-20 11:00:00 -0500", "fulfilled",
               "2026-02-21 09:00:00 -0500", "yes", "USD", "59.99",
               "8.00", "4.80", "", "0.00", "State Tax", "4.80", "",
               "", "Gift Wrap", "1", "0.00", "", "WRAP",
               "true", "false", "fulfilled", "Bob"],
              ["#1003", "c@example.com", "refunded",
               "2026-03-05 09:00:00 -0500", "fulfilled",
               "2026-03-06 09:00:00 -0500", "no", "USD", "-29.99",
               "-5.00", "-2.40", "", "0.00", "State Tax", "-2.40", "",
               "", "Ceramic Mug Blue", "1", "-29.99", "", "MUG-BLUE",
               "true", "true", "fulfilled", "Carol"],
          ])
    # Shopify payouts (fees only).
    write("shopify_payouts_2026.csv",
          ["Date", "Payout date", "Gross", "Fees", "Net"],
          [
              ["2026-01-31", "2026-02-02", "37.39", "1.40", "35.99"],
              ["2026-02-28", "2026-03-02", "72.79", "2.70", "70.09"],
          ])
    # A "bad" file: unknown headers + a garbage row (used by tests
    # and the bad screenshot — the app must report, not crash).
    write("bad_unknown_2026.csv",
          ["Foo", "Bar", "Baz"],
          [["2026-01-01", "x", "y"]])
    print("samples written to", OUT)


if __name__ == "__main__":
    main()
