"""Shared, permission-aware data source for the Desk page and Script Report."""

import json
from datetime import date, datetime, time

import frappe
from frappe.utils import get_datetime, now_datetime

from repairflow.billing import monthly_billing
from repairflow.domain import FINAL, elapsed_time, timing

DASHBOARD_LIMIT = 5000


def _conditions(filters, open_only):
    conditions = [[k, "=", filters[k]] for k in ("company", "customer", "status") if filters.get(k)]
    if open_only:
        conditions.append(["status", "not in", sorted(FINAL)])
    try:
        start, end = (
            date.fromisoformat(filters[k]) if filters.get(k) else None
            for k in ("from_date", "to_date")
        )
    except TypeError, ValueError:
        frappe.throw("Use dates in YYYY-MM-DD format.")
    if start and end and start > end:
        frappe.throw("The first intake date must be on or before the last date.")
    if start:
        conditions.append(["received_at", ">=", datetime.combine(start, time.min)])
    if end:
        conditions.append(["received_at", "<=", datetime.combine(end, time.max)])
    return conditions


def tickets(filters=None, *, open_only=False, limit=None):
    filters = filters or {}
    frappe.has_permission("Repair Ticket", "read", throw=True)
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
            "_assign",
        ],
        filters=_conditions(filters, open_only),
        order_by="due_at asc, name asc",
        limit=limit,
    )
    now = now_datetime()
    result = []
    for row in rows:
        # The Assign sidebar maintains this JSON list of active ToDo assignees.
        row.assignees = sorted(set(json.loads(row.pop("_assign", None) or "[]")))
        if filters.get("technician") and filters["technician"] not in row.assignees:
            continue
        row.assigned_to = ", ".join(row.assignees)
        due, received = get_datetime(row.due_at), get_datetime(row.received_at)
        closed = get_datetime(row.closed_at) if row.closed_at else None
        row.hours, row.target = timing(received, due, now, closed)
        row.elapsed = elapsed_time(((closed or now) - received).total_seconds())
        row.minutes_left = round((due - now).total_seconds() / 60)
        if not filters.get("target") or row.target == filters["target"]:
            result.append(row)
    return result


@frappe.whitelist()
def board() -> dict:
    """Keep the original open-queue API for existing consumers."""
    rows = tickets(open_only=True, limit=501)
    return {"tickets": rows[:500], "truncated": len(rows) > 500}


@frappe.whitelist()
def dashboard(from_date: str | None = None, to_date: str | None = None) -> dict:
    """Return a complete intake cohort, or request a narrower range before showing totals."""
    rows = tickets({"from_date": from_date, "to_date": to_date}, limit=DASHBOARD_LIMIT + 1)
    if len(rows) > DASHBOARD_LIMIT:
        return {"too_many": True, "limit": DASHBOARD_LIMIT}
    return {"tickets": rows, "billing": monthly_billing(rows)}
