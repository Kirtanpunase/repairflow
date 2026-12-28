import frappe
from frappe.utils import get_datetime

from repairflow.domain import available_actions


@frappe.whitelist(methods=["POST"])
def act(ticket: str, action: str, modified: str, note: str = "") -> dict:
    """Lock the ticket and fail stale submissions before any quotation is inserted."""
    doc = frappe.get_doc("Repair Ticket", ticket, for_update=True, check_permission="write")
    if get_datetime(modified) != get_datetime(doc.modified):
        frappe.throw(
            "The ticket changed. Reload it before continuing.", frappe.TimestampMismatchError
        )
    if action not in available_actions(doc.status, frappe.get_roles()):
        frappe.throw("Action unavailable for this stage or role.", frappe.PermissionError)
    if len(note) > 500:
        frappe.throw("Limit evidence to 500 characters.")
    doc.flags.repairflow_action = (action, note.strip())
    doc.save()
    return {"name": doc.name, "status": doc.status, "quotation": doc.quotation}
