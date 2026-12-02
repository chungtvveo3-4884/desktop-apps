#!/usr/bin/env python3
"""Offline Invoice Generator — desktop GUI (v1.0).

tkinter app, Free/Pro gating, offline, local JSON storage.
Free: 3 invoices per calendar month, Classic PDF template.
Pro ($9.99 one-time, offline licence key): unlimited invoices,
Modern + Minimal templates, logo/signature, batch PDF export.
Licence key format: INVOICE- + 8 hex digits, digit-sum mod 16 == 0.
Test key (screenshots only, never ship): INVOICE-00000000.

Honest limits (also shown in the app footer):
- 1 currency per invoice (default USD, changeable).
- 1 flat tax rate per invoice — no compound tax, no regional tax.
- No recurring invoices, no expense or stock tracking.
- Data stays on this computer (local JSON file).

Demo mode for Store screenshots:
    python3 app.py --screenshot good|bad|pro
"""

import json
import os
import re
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import invoice_gen

APP_TITLE = "Offline Invoice Generator"
APP_VERSION = "1.0.0"
DATA_FILE = "data.json"


def resource_path(name):
    """Find a bundled file: next to the script, the exe, or cwd."""
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (here, os.getcwd(), getattr(sys, "_MEIPASS", here)):
        path = os.path.join(base, name)
        if os.path.exists(path):
            return path
    return os.path.join(here, name)


class ItemDialog(simpledialog.Dialog):
    """Add / edit one line item. Tax rate follows the invoice rate."""

    def __init__(self, parent, item, tax_rate):
        self.item = dict(item)
        self.tax_rate = tax_rate
        self.confirmed = False
        super().__init__(parent, title="Line item")

    def body(self, master):
        ttk.Label(master, text="Description:").grid(row=0, column=0,
                                                    sticky="e")
        self.desc_entry = ttk.Entry(master, width=52)
        self.desc_entry.grid(row=0, column=1, padx=4, pady=2)
        self.desc_entry.insert(0, self.item.get("description", ""))
        ttk.Label(master, text="Quantity:").grid(row=1, column=0,
                                                 sticky="e")
        self.qty_entry = ttk.Entry(master, width=12)
        self.qty_entry.grid(row=1, column=1, sticky="w", padx=4,
                            pady=2)
        self.qty_entry.insert(0, self.item.get("qty", "1"))
        ttk.Label(master, text="Unit price:").grid(row=2, column=0,
                                                   sticky="e")
        self.price_entry = ttk.Entry(master, width=12)
        self.price_entry.grid(row=2, column=1, sticky="w", padx=4,
                              pady=2)
        self.price_entry.insert(0, self.item.get("unit_price", "0.00"))
        ttk.Label(master, text="Tax rate:").grid(row=3, column=0,
                                                 sticky="e")
        ttk.Label(master, text=f"{self.tax_rate}%  (one flat rate "
                  "per invoice)").grid(row=3, column=1, sticky="w",
                                       padx=4, pady=2)
        return self.desc_entry

    def apply(self):
        self.confirmed = True
        self.item["description"] = self.desc_entry.get().strip()
        self.item["qty"] = self.qty_entry.get().strip() or "1"
        self.item["unit_price"] = self.price_entry.get().strip() or "0"
        self.item["tax_rate"] = str(self.tax_rate)


class BusinessDialog(simpledialog.Dialog):
    """Edit the business details printed on every PDF."""

    def __init__(self, parent, business, pro):
        self.business = dict(business)
        self.pro = pro
        super().__init__(parent, title="Business details")

    def body(self, master):
        fields = [("name", "Business name:"), ("email", "Email:"),
                  ("address", "Address:"), ("phone", "Phone:")]
        self.entries = {}
        for row, (key, label) in enumerate(fields):
            ttk.Label(master, text=label).grid(row=row, column=0,
                                               sticky="e")
            entry = ttk.Entry(master, width=48)
            entry.grid(row=row, column=1, padx=4, pady=2)
            entry.insert(0, self.business.get(key, ""))
            self.entries[key] = entry
        row = len(fields)
        ttk.Label(master, text="Logo text (Pro):").grid(
            row=row, column=0, sticky="e")
        self.logo_entry = ttk.Entry(master, width=48)
        self.logo_entry.grid(row=row, column=1, padx=4, pady=2)
        self.logo_entry.insert(0, self.business.get("logo_text", ""))
        if not self.pro:
            self.logo_entry.config(state="disabled")
        row += 1
        ttk.Label(master, text="Signature text (Pro):").grid(
            row=row, column=0, sticky="e")
        self.sig_entry = ttk.Entry(master, width=48)
        self.sig_entry.grid(row=row, column=1, padx=4, pady=2)
        self.sig_entry.insert(0,
                              self.business.get("signature_text", ""))
        if not self.pro:
            self.sig_entry.config(state="disabled")
        return self.entries["name"]

    def apply(self):
        for key, entry in self.entries.items():
            self.business[key] = entry.get().strip()
        self.business["logo_text"] = self.logo_entry.get().strip()
        self.business["signature_text"] = self.sig_entry.get().strip()


class App(tk.Tk):
    def __init__(self, demo=None):
        super().__init__()
        self.title(f"{APP_TITLE} v{APP_VERSION}")
        self.geometry("1280x800")
        self.pro = False
        self.store = invoice_gen.load_store(resource_path(DATA_FILE))
        self.current = None  # invoice number being edited
        self._build_ui()
        self.refresh_lists()
        if demo:
            self._demo(demo)

    # ------------------------------------------------------------------
    def _build_ui(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text=APP_TITLE,
                  font=("Segoe UI", 16, "bold")).pack(side="left")
        self.pro_label = ttk.Label(top, text="FREE version",
                                   font=("Segoe UI", 11))
        self.pro_label.pack(side="right")

        bar = ttk.Frame(self, padding=(10, 0, 10, 5))
        bar.pack(fill="x")
        self.new_btn = ttk.Button(bar, text="New invoice",
                                  command=self.new_invoice)
        self.new_btn.pack(side="left", padx=2)
        ttk.Button(bar, text="Save invoice",
                   command=self.save_current).pack(side="left", padx=2)
        ttk.Button(bar, text="Export PDF",
                   command=self.export_pdf).pack(side="left", padx=2)
        ttk.Button(bar, text="Mark paid",
                   command=self.mark_paid).pack(side="left", padx=2)
        self.batch_btn = ttk.Button(bar, text="Batch export (Pro)",
                                    command=self.batch_export,
                                    state="disabled")
        self.batch_btn.pack(side="left", padx=2)
        ttk.Button(bar, text="Business details…",
                   command=self.edit_business).pack(side="left", padx=2)

        main = ttk.Frame(self)
        main.pack(fill="both", expand=True)

        left = ttk.Frame(main, padding=(10, 0, 5, 5))
        left.pack(side="left", fill="y")
        ttk.Label(left, text="Customers",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.cust_list = tk.Listbox(left, width=34, height=7)
        self.cust_list.pack(fill="x", pady=2)
        cbtn = ttk.Frame(left)
        cbtn.pack(fill="x")
        ttk.Button(cbtn, text="New customer",
                   command=self.new_customer).pack(side="left", padx=1)
        ttk.Button(cbtn, text="Delete",
                   command=self.delete_customer).pack(side="left",
                                                      padx=1)
        ttk.Label(left, text="Invoices",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w",
                                                      pady=(8, 0))
        self.inv_list = tk.Listbox(left, width=34, height=14)
        self.inv_list.pack(fill="both", expand=True, pady=2)
        self.inv_list.bind("<<ListboxSelect>>", self.on_select_invoice)

        right = ttk.Frame(main, padding=(5, 0, 10, 5))
        right.pack(side="right", fill="both", expand=True)
        form = ttk.Frame(right)
        form.pack(fill="x")
        ttk.Label(form, text="Customer:").grid(row=0, column=0,
                                               sticky="e")
        self.cust_combo = ttk.Combobox(form, width=46,
                                       state="readonly")
        self.cust_combo.grid(row=0, column=1, columnspan=3,
                             sticky="w", padx=4, pady=2)
        ttk.Label(form, text="Invoice no.:").grid(row=0, column=4,
                                                  sticky="e")
        self.num_entry = ttk.Entry(form, width=12, state="readonly")
        self.num_entry.grid(row=0, column=5, sticky="w", padx=4)
        ttk.Label(form, text="Date:").grid(row=1, column=0, sticky="e")
        self.date_entry = ttk.Entry(form, width=14)
        self.date_entry.grid(row=1, column=1, sticky="w", padx=4,
                             pady=2)
        ttk.Label(form, text="Due date:").grid(row=1, column=2,
                                               sticky="e")
        self.due_entry = ttk.Entry(form, width=14)
        self.due_entry.grid(row=1, column=3, sticky="w", padx=4)
        ttk.Label(form, text="Currency:").grid(row=1, column=4,
                                               sticky="e")
        self.cur_combo = ttk.Combobox(
            form, width=8, state="readonly",
            values=sorted(invoice_gen.CURRENCIES))
        self.cur_combo.grid(row=1, column=5, sticky="w", padx=4)
        self.cur_combo.set("USD")
        ttk.Label(form, text="Tax rate %:").grid(row=2, column=0,
                                                 sticky="e")
        self.tax_entry = ttk.Entry(form, width=8)
        self.tax_entry.grid(row=2, column=1, sticky="w", padx=4,
                            pady=2)
        self.tax_entry.insert(0, "0")
        ttk.Label(form, text="Status:").grid(row=2, column=2,
                                             sticky="e")
        self.status_combo = ttk.Combobox(
            form, width=12, state="readonly",
            values=["Draft", "Unpaid", "Paid"])
        self.status_combo.grid(row=2, column=3, sticky="w", padx=4)
        self.status_combo.set("Unpaid")
        ttk.Label(form, text="Template:").grid(row=2, column=4,
                                               sticky="e")
        self.tpl_combo = ttk.Combobox(form, width=12, state="readonly",
                                      values=["classic"])
        self.tpl_combo.grid(row=2, column=5, sticky="w", padx=4)
        self.tpl_combo.set("classic")
        form.columnconfigure(1, weight=1)

        ttk.Label(right, text="Line items",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w",
                                                      pady=(6, 0))
        cols = ("desc", "qty", "unit", "tax", "amount")
        self.tree = ttk.Treeview(right, columns=cols, show="headings",
                                 height=9)
        for col, width in (("desc", 330), ("qty", 70), ("unit", 110),
                           ("tax", 70), ("amount", 130)):
            self.tree.heading(col, text={
                "desc": "Description", "qty": "Qty",
                "unit": "Unit price", "tax": "Tax %",
                "amount": "Amount"}.get(col, col))
            self.tree.column(col, width=width)
        self.tree.pack(fill="x", pady=2)
        self.tree.bind("<<TreeviewSelect>>", self.on_select_item)
        self.item_detail = ttk.Label(
            right, text="Select a line item to see its full text.",
            wraplength=860, justify="left", foreground="#444444")
        self.item_detail.pack(fill="x", pady=(0, 2))
        ibtn = ttk.Frame(right)
        ibtn.pack(fill="x")
        ttk.Button(ibtn, text="Add item",
                   command=self.add_item).pack(side="left", padx=1)
        ttk.Button(ibtn, text="Edit item",
                   command=self.edit_item).pack(side="left", padx=1)
        ttk.Button(ibtn, text="Remove item",
                   command=self.remove_item).pack(side="left", padx=1)

        ttk.Label(right, text="Notes:").pack(anchor="w", pady=(6, 0))
        self.notes_text = tk.Text(right, height=2, width=100)
        self.notes_text.pack(fill="x")

        self.totals_label = ttk.Label(
            right, text="Subtotal: —    Tax: —    Total: —",
            font=("Segoe UI", 12, "bold"))
        self.totals_label.pack(anchor="e", pady=(6, 0))

        keybar = ttk.Frame(self, padding=(10, 0, 10, 5))
        keybar.pack(fill="x")
        ttk.Label(keybar, text="Licence key:").pack(side="left")
        self.key_entry = ttk.Entry(keybar, width=24)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(keybar, text="Activate Pro",
                   command=self.activate).pack(side="left", padx=2)
        ttk.Label(keybar, text="Pro $9.99 one-time — unlimited "
                  "invoices, 3 PDF templates, logo/signature, batch "
                  "export.").pack(side="left", padx=8)

        self.status = ttk.Label(
            self, text="Create a customer, then a new invoice.",
            padding=(10, 0, 10, 2))
        self.status.pack(fill="x")
        ttk.Label(
            self, text="Honest limits: 1 currency per invoice \u00b7 "
            "1 flat tax rate per invoice (no compound or regional "
            "tax) \u00b7 no recurring invoices \u00b7 no expense or "
            "stock tracking. Data stays on this computer.",
            padding=(10, 0, 10, 8), foreground="#666666",
            wraplength=1260).pack(fill="x")

    # ------------------------------------------------------------------
    def _cust_display(self, customer):
        return f"{customer['name']} ({customer['id']})"

    def _cust_id_from_display(self, display):
        if "(" in display and display.endswith(")"):
            return display.rsplit("(", 1)[1][:-1]
        return ""

    def refresh_lists(self):
        self.cust_list.delete(0, "end")
        for c in self.store.get("customers", []):
            self.cust_list.insert("end", self._cust_display(c))
        self.cust_combo["values"] = [self._cust_display(c)
                                     for c in self.store["customers"]]
        self.inv_list.delete(0, "end")
        for inv in self.store.get("invoices", []):
            totals = invoice_gen.invoice_totals(inv)
            cust = invoice_gen.get_customer(self.store,
                                            inv["customer_id"])
            name = cust["name"] if cust else "?"
            text = (f"{inv['number']}  {name}  "
                    f"{invoice_gen.format_money(totals['total'], inv.get('currency', 'USD'))}  "
                    f"{inv.get('status', '')}")
            self.inv_list.insert("end", text)

    def _read_form(self):
        items = []
        for iid in self.tree.get_children():
            values = self.tree.item(iid, "values")
            # Strip currency symbols / separators from formatted money.
            price = re.sub(r"[^\d.\-]", "",
                           values[2].replace(",", ""))
            items.append({"description": values[0], "qty": values[1],
                          "unit_price": price,
                          "tax_rate": values[3].rstrip("%")})
        return {"number": self.num_entry.get(),
                "date": self.date_entry.get().strip(),
                "due_date": self.due_entry.get().strip(),
                "customer_id": self._cust_id_from_display(
                    self.cust_combo.get()),
                "currency": self.cur_combo.get() or "USD",
                "tax_rate": self.tax_entry.get().strip() or "0",
                "items": items,
                "notes": self.notes_text.get("1.0", "end").strip(),
                "status": self.status_combo.get() or "Unpaid",
                "template": self.tpl_combo.get() or "classic"}

    def _fill_form(self, inv):
        self.current = inv["number"]
        self.num_entry.config(state="normal")
        self.num_entry.delete(0, "end")
        self.num_entry.insert(0, inv["number"])
        self.num_entry.config(state="readonly")
        for entry, value in ((self.date_entry, inv["date"]),
                             (self.due_entry, inv["due_date"]),
                             (self.tax_entry, inv["tax_rate"])):
            entry.delete(0, "end")
            entry.insert(0, value)
        cust = invoice_gen.get_customer(self.store,
                                        inv["customer_id"])
        self.cust_combo.set(self._cust_display(cust) if cust else "")
        self.cur_combo.set(inv.get("currency", "USD"))
        self.status_combo.set(inv.get("status", "Unpaid"))
        self.tpl_combo.set(inv.get("template", "classic"))
        self.notes_text.delete("1.0", "end")
        self.notes_text.insert("1.0", inv.get("notes", ""))
        self._refresh_items(inv)
        self._update_totals(inv)

    def _refresh_items(self, inv):
        for child in self.tree.get_children():
            self.tree.delete(child)
        currency = inv.get("currency", "USD")
        for item in inv.get("items", []):
            amount = invoice_gen.money(
                invoice_gen.line_amount(item), currency)
            self.tree.insert("", "end", values=(
                item["description"], item["qty"],
                invoice_gen.format_money(
                    invoice_gen.to_decimal(item["unit_price"]),
                    currency),
                f"{item['tax_rate']}%",
                invoice_gen.format_money(amount, currency)))
        self.item_detail.config(
            text="Select a line item to see its full text.")

    def _update_totals(self, inv):
        totals = invoice_gen.invoice_totals(inv)
        currency = inv.get("currency", "USD")
        self.totals_label.config(
            text=f"Subtotal: {invoice_gen.format_money(totals['subtotal'], currency)}"
                 f"    Tax ({inv.get('tax_rate', '0')}%): "
                 f"{invoice_gen.format_money(totals['tax'], currency)}"
                 f"    Total: {invoice_gen.format_money(totals['total'], currency)}")

    def _current_invoice_obj(self):
        if not self.current:
            return None
        for inv in self.store.get("invoices", []):
            if inv["number"] == self.current:
                return inv
        return None

    # ------------------------------------------------------------------
    def new_customer(self):
        name = simpledialog.askstring("New customer",
                                      "Customer name:")
        if not name:
            return
        email = simpledialog.askstring("New customer",
                                       "Email (optional):") or ""
        address = simpledialog.askstring("New customer",
                                         "Address (optional):") or ""
        cust = invoice_gen.add_customer(self.store, name, email,
                                        address)
        invoice_gen.save_store(self.store, resource_path(DATA_FILE))
        self.refresh_lists()
        self.status.config(text=f"Customer added: {cust['name']} "
                           f"({cust['id']}).")

    def delete_customer(self):
        selection = self.cust_list.curselection()
        if not selection:
            messagebox.showinfo("No customer",
                                "Select a customer first.")
            return
        cust = self.store["customers"][selection[0]]
        ok, msg = invoice_gen.delete_customer(self.store, cust["id"])
        if not ok:
            messagebox.showerror("Cannot delete", msg)
            return
        invoice_gen.save_store(self.store, resource_path(DATA_FILE))
        self.refresh_lists()
        self.status.config(text=f"Deleted customer {cust['name']}.")

    def new_invoice(self, quiet=False):
        if not self.store.get("customers"):
            if not quiet:
                messagebox.showinfo("No customer",
                                    "Add a customer first.")
            self.status.config(text="Add a customer first.")
            return
        reached, used = invoice_gen.free_limit_reached(self.store)
        if reached and not self.pro:
            text = (f"Free limit reached: {used}/"
                    f"{invoice_gen.FREE_INVOICES_PER_MONTH} invoices "
                    "used this month. Upgrade to Pro ($9.99 one-time) "
                    "for unlimited invoices.")
            if not quiet:
                messagebox.showinfo("Free limit reached", text)
            self.status.config(text=text)
            return
        cust = self.store["customers"][0]
        inv = invoice_gen.create_invoice(
            self.store, cust["id"], currency="USD", tax_rate="0",
            items=[])
        invoice_gen.save_store(self.store, resource_path(DATA_FILE))
        self.refresh_lists()
        self._fill_form(inv)
        self.status.config(
            text=f"New invoice {inv['number']} created. Add line "
                 "items, then Export PDF.")

    def save_current(self):
        inv = self._current_invoice_obj()
        if inv is None:
            messagebox.showinfo("No invoice",
                                "Open or create an invoice first.")
            return
        form = self._read_form()
        if form["customer_id"] and invoice_gen.get_customer(
                self.store, form["customer_id"]) is None:
            messagebox.showerror("Unknown customer",
                                 "Select a customer from the list.")
            return
        if not invoice_gen.set_invoice_tax_rate(inv,
                                                form["tax_rate"]):
            messagebox.showerror("Bad tax rate",
                                 "Tax rate must be a number (0–100).")
            return
        for key in ("date", "due_date", "customer_id", "currency",
                    "notes", "status", "template"):
            inv[key] = form[key]
        inv["items"] = [invoice_gen.normalise_item(it,
                                                   inv["tax_rate"])
                        for it in form["items"]]
        errors = invoice_gen.validate_invoice(inv, self.store)
        if errors:
            messagebox.showerror("Cannot save",
                                 "\n".join(errors))
            return
        invoice_gen.save_store(self.store, resource_path(DATA_FILE))
        self.refresh_lists()
        self._fill_form(inv)
        self.status.config(text=f"Invoice {inv['number']} saved.")

    def on_select_invoice(self, _event):
        selection = self.inv_list.curselection()
        if not selection:
            return
        inv = self.store["invoices"][selection[0]]
        self._fill_form(inv)
        self.status.config(text=f"Opened invoice {inv['number']}.")

    def on_select_item(self, _event):
        selection = self.tree.selection()
        if not selection:
            return
        values = self.tree.item(selection[0], "values")
        self.item_detail.config(
            text=f"Selected: {values[0]}  —  Qty {values[1]} x "
                 f"{values[2]}  (Tax {values[3]})  = {values[4]}")

    def add_item(self):
        if self._current_invoice_obj() is None:
            messagebox.showinfo("No invoice",
                                "Open or create an invoice first.")
            return
        form = self._read_form()
        dialog = ItemDialog(self, invoice_gen.blank_item(),
                            form["tax_rate"])
        if dialog.confirmed:
            inv = self._current_invoice_obj()
            inv["items"].append(invoice_gen.normalise_item(
                dialog.item, inv["tax_rate"]))
            self._refresh_items(inv)
            self._update_totals(inv)

    def edit_item(self):
        selection = self.tree.selection()
        if not selection or self._current_invoice_obj() is None:
            messagebox.showinfo("No item",
                                "Select a line item first.")
            return
        index = self.tree.index(selection[0])
        inv = self._current_invoice_obj()
        dialog = ItemDialog(self, inv["items"][index],
                            inv["tax_rate"])
        if not dialog.confirmed:
            return
        inv["items"][index] = invoice_gen.normalise_item(
            dialog.item, inv["tax_rate"])
        self._refresh_items(inv)
        self._update_totals(inv)

    def remove_item(self):
        selection = self.tree.selection()
        if not selection or self._current_invoice_obj() is None:
            messagebox.showinfo("No item",
                                "Select a line item first.")
            return
        index = self.tree.index(selection[0])
        inv = self._current_invoice_obj()
        del inv["items"][index]
        self._refresh_items(inv)
        self._update_totals(inv)

    def mark_paid(self):
        inv = self._current_invoice_obj()
        if inv is None:
            messagebox.showinfo("No invoice",
                                "Open or create an invoice first.")
            return
        inv["status"] = "Paid"
        invoice_gen.save_store(self.store, resource_path(DATA_FILE))
        self.refresh_lists()
        self._fill_form(inv)
        self.status.config(text=f"Invoice {inv['number']} marked "
                           "as Paid.")

    def export_pdf(self):
        inv = self._current_invoice_obj()
        if inv is None:
            messagebox.showinfo("No invoice",
                                "Open or create an invoice first.")
            return
        form = self._read_form()
        inv["notes"] = form["notes"]
        inv["status"] = form["status"]
        inv["template"] = form["template"]
        errors = invoice_gen.validate_invoice(inv, self.store)
        if errors:
            messagebox.showerror("Cannot export",
                                 "\n".join(errors))
            return
        path = filedialog.asksaveasfilename(
            title="Save invoice PDF",
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
            initialfile=f"{inv['number']}.pdf")
        if not path:
            return
        cust = invoice_gen.get_customer(self.store,
                                        inv["customer_id"])
        invoice_gen.export_pdf(inv, cust, self.store.get("business",
                                                         {}),
                               path, inv["template"])
        self.status.config(text=f"Exported PDF: {path}")

    def batch_export(self):
        if not self.pro:
            messagebox.showinfo("Pro feature",
                                "Batch export is a Pro feature "
                                "($9.99 one-time).")
            return
        folder = filedialog.askdirectory(title="Choose export folder")
        if not folder:
            return
        paths = invoice_gen.batch_export(
            self.store, folder,
            self.tpl_combo.get() or "classic")
        self.status.config(text=f"Exported {len(paths)} invoice PDF(s) "
                           f"to {folder}")

    def edit_business(self):
        dialog = BusinessDialog(self, self.store.get("business", {}),
                                self.pro)
        self.store["business"] = dialog.business
        invoice_gen.save_store(self.store, resource_path(DATA_FILE))
        self.status.config(text="Business details saved.")

    def activate(self):
        key = self.key_entry.get()
        if invoice_gen.validate_key(key):
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.batch_btn.config(state="normal")
            self.tpl_combo["values"] = list(invoice_gen.TEMPLATES)
            self.status.config(text="Pro unlocked. Unlimited "
                               "invoices, 3 PDF templates, logo/"
                               "signature, batch export.")
        else:
            messagebox.showerror("Invalid key",
                                 "That licence key is not valid.")

    # ------------------------------------------------------------------
    def _demo(self, mode):
        if mode == "good":
            self.store = invoice_gen.load_store(
                resource_path(os.path.join("samples",
                                           "sample_good.json")))
            self.refresh_lists()
            inv = self.store["invoices"][0]
            self._fill_form(inv)
            self.status.config(text="Free version — sample invoice "
                               "INV-0001: 3 line items, 10% tax, "
                               "total $1,155.00. Export PDF to save.")
        elif mode == "bad":
            self.store = invoice_gen.load_store(
                resource_path(os.path.join("samples",
                                           "sample_limit.json")))
            self.refresh_lists()
            inv = self.store["invoices"][0]
            self._fill_form(inv)
            self.new_btn.config(state="disabled")
            self.status.config(
                text="Free limit reached: 3/3 invoices used in "
                     "December 2026. Upgrade to Pro ($9.99 one-time) "
                     "for unlimited invoices.")
        elif mode == "pro":
            self.pro = True
            self.pro_label.config(text="PRO version — unlocked")
            self.batch_btn.config(state="normal")
            self.tpl_combo["values"] = list(invoice_gen.TEMPLATES)
            self.store = invoice_gen.load_store(
                resource_path(os.path.join("samples",
                                           "sample_good.json")))
            self.refresh_lists()
            inv = self.store["invoices"][0]
            self._fill_form(inv)
            self.tpl_combo.set("modern")
            self.status.config(text="Pro: unlimited invoices; Modern "
                               "template selected; batch export and "
                               "logo/signature enabled.")
        self.update_idletasks()


def main():
    demo = None
    if len(sys.argv) > 2 and sys.argv[1] == "--screenshot":
        demo = sys.argv[2]
    app = App(demo=demo)
    app.mainloop()


if __name__ == "__main__":
    main()
