"""Shared, permission-aware data source for the Desk page and Script Report."""

import frappe
from frappe.utils import get_datetime, now_datetime

from repairflow.domain import FINAL, timing


def tickets(filters=None, *, open_only=False, limit=None):
    filters = filters or {}
    conditions = {k: filters[k] for k in ("company", "customer", "status") if filters.get(k)}
    if open_only:
        conditions["status"] = ["not in", sorted(FINAL)]
    rows = frappe.get_list(
        "Repair Ticket",
        fields=[
            "name",
            "company",
            "customer",
            "serial",
            "device_item",
            "status",
            "priority",
            "received_at",
            "due_at",
            "closed_at",
            "estimate",
            "currency",
            "quotation",
        ],
        filters=conditions,
        order_by="due_at asc, name asc",
        limit=limit,
    )
    now = now_datetime()
    for row in rows:
        due = get_datetime(row.due_at)
        row.hours, row.target = timing(
            get_datetime(row.received_at),
            due,
            now,
            get_datetime(row.closed_at) if row.closed_at else None,
        )
        row.minutes_left = round((due - now).total_seconds() / 60)
    return [r for r in rows if not filters.get("target") or r.target == filters["target"]]


@frappe.whitelist()
def board() -> dict:
    rows = tickets(open_only=True, limit=501)
    return {"tickets": rows[:500], "truncated": len(rows) > 500}
