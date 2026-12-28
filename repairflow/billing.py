"""Read-only sales attribution. Follow ERPNext's line links, never whole invoice totals."""

from collections import defaultdict
from decimal import Decimal

import frappe


def monthly_billing(rows):
    """Return ticket -> posting month -> net amount in the company's currency.

    None means the billing view is unavailable. An empty mapping means there are
    no linked, submitted invoice rows visible to this user.
    """
    if not all(frappe.has_permission(dt, "read") for dt in ("Sales Order", "Sales Invoice")):
        return None

    quotes = {row.quotation: row for row in rows if row.quotation}
    if not quotes:
        return {}

    # Query through the parents to apply the same permissions as Desk list views.
    orders = frappe.get_list(
        "Sales Order",
        fields=[
            "name",
            "company",
            "customer",
            "items.name as line_id",
            "items.prevdoc_docname as quotation",
        ],
        filters=[
            ["docstatus", "=", 1],
            ["Sales Order Item", "prevdoc_docname", "in", list(quotes)],
        ],
        order_by=None,
    )
    by_line = {}
    for order in orders:
        ticket = quotes.get(order.quotation)
        if ticket and (order.company, order.customer) == (ticket.company, ticket.customer):
            by_line[order.line_id] = (order.name, ticket)
    if not by_line:
        return {}

    invoices = frappe.get_list(
        "Sales Invoice",
        fields=[
            "posting_date",
            "company",
            "customer",
            "items.sales_order as order_id",
            "items.so_detail as line_id",
            "items.base_net_amount as amount",
        ],
        filters=[["docstatus", "=", 1], ["Sales Invoice Item", "so_detail", "in", list(by_line)]],
        order_by=None,
    )
    totals = defaultdict(lambda: defaultdict(Decimal))
    for invoice in invoices:
        if invoice.line_id not in by_line:
            continue
        order, ticket = by_line[invoice.line_id]
        if (invoice.order_id, invoice.company, invoice.customer) != (
            order,
            ticket.company,
            ticket.customer,
        ):
            continue
        # Returns have negative net amounts. Keep them in their posting month.
        month = str(invoice.posting_date)[:7]
        totals[ticket.name][month] += Decimal(str(invoice.amount))
    return {ticket: {m: str(v) for m, v in months.items()} for ticket, months in totals.items()}
