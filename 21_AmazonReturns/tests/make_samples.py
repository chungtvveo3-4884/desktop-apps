#!/usr/bin/env python3
"""Generate sample CSV files for Amazon Returns Tracker tests.

Run from the 21_AmazonReturns folder:
    python3 tests/make_samples.py
Writes samples/sample_fbm_rma.csv, sample_fba_returns.csv,
sample_reimbursements.csv, sample_adjustments.csv.

The sample set is one small coherent story, all dates in
December 2026:
  - FBM: 3 RMAs (one comfortably in time, one due soon, one
    already overdue on the label clock).
  - FBA: 4 returns; 2 have matching reimbursements, 2 do not
    (orders 112-7654321-0099887 and 114-5566778-1122334). The
    returns report carries no price column, so the amount owed
    on the 2 unreimbursed orders is genuinely unknown from the
    files — the app shows it as unknown, never as $0.
  - Adjustments: 2 rows backing the lost/damaged-unit story.
"""

import os

SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")

FBM_RMA_CSV = """order_id,sku,item_name,order_value,request_date,received_date,label_cost,return_reason,status
111-2223334-5556667,B08STICKER01,Vinyl Sticker Pack,2.98,2026-12-01,,7.33,Changed mind,awaiting_label
112-7654321-0099887,B07MUG1234,Handmade Ceramic Mug,29.99,2026-11-28,,7.33,Item arrived damaged,awaiting_label
113-4455667-9988776,B09CABLE99,USB-C Cable 2m,12.50,2026-11-24,2026-11-29,7.33,Wrong item sent,item_received
"""

FBA_RETURNS_CSV = """order-id,return-date,sku,asin,fnsku,item-name,quantity,return-reason,return-comments,disposition
111-2223334-5556667,2026-12-01,B08STICKER01,B08STICKER01,X001STICKER,Vinyl Sticker Pack,1,Changed mind,,Sellable
112-7654321-0099887,2026-11-27,B07MUG1234,B07MUG1234,X001MUG1234,Handmade Ceramic Mug,1,Item arrived damaged,Cracked in transit,Customer damaged
113-4455667-9988776,2026-11-25,B09CABLE99,B09CABLE99,X001CABLE99,USB-C Cable 2m,1,Wrong item sent,,Sellable
114-5566778-1122334,2026-11-20,B10LAMP777, B10LAMP777,X001LAMP777,Desk Lamp,1,Defective,Does not turn on,Defective
"""

REIMBURSEMENTS_CSV = """date,order-id,sku,asin,product-name,quantity,amount,reason,transaction-type
2026-12-02,111-2223334-5556667,B08STICKER01,B08STICKER01,Vinyl Sticker Pack,1,2.98,Customer return,Reimbursement
2026-11-30,113-4455667-9988776,B09CABLE99,B09CABLE99,USB-C Cable 2m,1,12.50,Customer return,Reimbursement
"""

ADJUSTMENTS_CSV = """date,fnsku,sku,asin,product-name,quantity,reason,disposition
2026-11-28,X001MUG1234,B07MUG1234,B07MUG1234,Handmade Ceramic Mug,-1,Damaged at warehouse,Unsellable
2026-11-21,X001LAMP777,B10LAMP777,B10LAMP777,Desk Lamp,-1,Lost in warehouse,Unsellable
"""

FILES = {
    "sample_fbm_rma.csv": FBM_RMA_CSV,
    "sample_fba_returns.csv": FBA_RETURNS_CSV,
    "sample_reimbursements.csv": REIMBURSEMENTS_CSV,
    "sample_adjustments.csv": ADJUSTMENTS_CSV,
}


def main():
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    for name, text in FILES.items():
        with open(os.path.join(SAMPLES_DIR, name), "w",
                  encoding="utf-8", newline="") as fh:
            fh.write(text)
    print("samples written")


if __name__ == "__main__":
    main()
