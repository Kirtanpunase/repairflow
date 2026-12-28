from collections import Counter

from frappe import _

from repairflow.domain import FINAL
from repairflow.queue import tickets


def execute(filters=None):
    rows = tickets(filters)
    columns = [
        {"fieldname": key, "label": label, "fieldtype": ftype, "options": options, "width": width}
        for key, label, ftype, options, width in [
            ("name", _("Ticket"), "Link", "Repair Ticket", 155),
            ("customer", _("Customer"), "Link", "Customer", 180),
            ("serial", _("Serial"), "Data", None, 145),
            ("status", _("Stage"), "Data", None, 165),
            ("target", _("Target"), "Data", None, 105),
            ("elapsed", _("Elapsed"), "Data", None, 140),
            ("received_at", _("Received"), "Datetime", None, 175),
            ("due_at", _("Due"), "Datetime", None, 175),
            ("closed_at", _("Returned"), "Datetime", None, 175),
            ("estimate", _("Estimate"), "Currency", "currency", 130),
            ("quotation", _("Quotation"), "Link", "Quotation", 175),
            ("assigned_to", _("Assigned to"), "Data", None, 190),
            ("company", _("Company"), "Link", "Company", 150),
            ("hours", _("Hours elapsed"), "Float", None, 130),
        ]
    ]
    stages = Counter(row.status for row in rows)
    chart = (
        {
            "type": "bar",
            "data": {
                "labels": list(stages),
                "datasets": [{"name": _("Tickets"), "values": list(stages.values())}],
            },
        }
        if rows
        else None
    )
    summary = [
        {"label": label, "value": value, "indicator": color, "datatype": "Int"}
        for label, value, color in [
            (_("Open"), sum(row.status not in FINAL for row in rows), "Blue"),
            (_("Overdue"), sum(row.target == "Overdue" for row in rows), "Red"),
            (_("Returned on time"), sum(row.target == "On time" for row in rows), "Green"),
            (_("Returned late"), sum(row.target == "Late" for row in rows), "Orange"),
        ]
    ]
    return columns, rows, None, chart, summary
