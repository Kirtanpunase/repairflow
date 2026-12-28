"""Keep ERPNext responsible for taxes, pricing restrictions and submission."""

import frappe
from frappe.utils import getdate, nowdate

from repairflow.domain import RuleError


def _compare(ticket, quotation):
    fields = ("item_code", "qty", "rate")
    expected = [tuple(row.get(k) for k in fields) for row in ticket.lines]
    actual = [tuple(row.get(k) for k in fields) for row in quotation.items]
    if (
        quotation.company != ticket.company
        or quotation.quotation_to != "Customer"
        or quotation.party_name != ticket.customer
        or quotation.currency != ticket.currency
        or expected != actual
        or any(row.uom != row.stock_uom for row in quotation.items)
        or abs(quotation.total - ticket.estimate) > 0.001
        or quotation.discount_amount
    ):
        raise RuleError(
            "Quotation differs from the estimate. Check customer, currency, lines and discounts."
        )


def create_draft(ticket):
    price_list = frappe.db.get_single_value("Selling Settings", "selling_price_list")
    if not price_list:
        price_list = frappe.db.get_value(
            "Price List", {"enabled": 1, "selling": 1, "currency": ticket.currency}, "name"
        )
    if (
        not price_list
        or frappe.db.get_value("Price List", price_list, "currency") != ticket.currency
    ):
        raise RuleError("Set a selling price list in the company's currency in Selling Settings.")

    quote = frappe.new_doc("Quotation")
    quote.update(
        {
            "quotation_to": "Customer",
            "party_name": ticket.customer,
            "company": ticket.company,
            "transaction_date": nowdate(),
            "currency": ticket.currency,
            "conversion_rate": 1,
            "selling_price_list": price_list,
            "price_list_currency": ticket.currency,
            "plc_conversion_rate": 1,
            "ignore_pricing_rule": 1,
        }
    )
    for row in ticket.lines:
        quote.append(
            "items",
            {
                "item_code": row.item_code,
                "qty": row.qty,
                "rate": row.rate,
                "price_list_rate": row.rate,
                "uom": frappe.db.get_value("Item", row.item_code, "stock_uom"),
            },
        )
    quote.set_missing_values()
    quote.insert()
    _compare(ticket, quote)
    return quote.name


def check_link(ticket, action):
    quote = frappe.get_doc("Quotation", ticket.quotation, for_update=True, check_permission="read")
    if action == "approve":
        if quote.docstatus != 1 or quote.status in ("Lost", "Expired", "Cancelled"):
            raise RuleError("Submit an active quotation before recording customer approval.")
        if quote.valid_till and getdate(quote.valid_till) < getdate(nowdate()):
            raise RuleError("The quotation has expired.")
        _compare(ticket, quote)
    elif quote.docstatus == 1 and quote.status not in ("Lost", "Expired"):
        raise RuleError("Cancel the quotation or mark it lost in ERPNext first.")
