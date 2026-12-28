"""Explicit, repeatable sample data for an isolated development site."""

import frappe

from repairflow.api import act

MODEL = "RF-DEMO-HEADSET"
PART = "RF-DEMO-CABLE"
LABOUR = "RF-DEMO-SERVICE"
CUSTOMER = "RepairFlow Demo Customer"


def make_masters():
    customer = frappe.db.get_value("Customer", {"customer_name": CUSTOMER}, "name")
    if not customer:
        customer = (
            frappe.get_doc(
                {
                    "doctype": "Customer",
                    "customer_name": CUSTOMER,
                    "customer_type": "Individual",
                    "customer_group": frappe.db.get_value(
                        "Customer Group", {"is_group": 0}, "name"
                    ),
                    "territory": frappe.db.get_value("Territory", {"is_group": 0}, "name"),
                }
            )
            .insert()
            .name
        )
    for code, title in [
        (MODEL, "Studio headset"),
        (PART, "Cable assembly"),
        (LABOUR, "Bench service"),
    ]:
        if not frappe.db.exists("Item", code):
            frappe.get_doc(
                {
                    "doctype": "Item",
                    "item_code": code,
                    "item_name": title,
                    "stock_uom": "Nos",
                    "item_group": frappe.db.get_value("Item Group", {"is_group": 0}, "name"),
                    "is_stock_item": 0,
                    "is_sales_item": 1,
                }
            ).insert()
    return customer


def make_ticket(company, customer, serial, priority="Standard"):
    return frappe.get_doc(
        {
            "doctype": "Repair Ticket",
            "company": company,
            "customer": customer,
            "serial": serial,
            "priority": priority,
            "device_item": MODEL,
            "complaint": "Audio cuts out when the cable moves.",
            "diagnosis": "Intermittent cable connection at the left ear cup.",
            "lines": [
                {"item_code": PART, "qty": 2, "rate": 350},
                {"item_code": LABOUR, "qty": 1, "rate": 500},
            ],
        }
    ).insert()


def seed():
    """Run from Bench on a demo site. No quotation is submitted or emailed."""
    frappe.only_for("System Manager")
    if not (frappe.conf.developer_mode or frappe.conf.allow_tests):
        frappe.throw("Use a separate development or test site.")
    company = frappe.db.get_single_value("Global Defaults", "default_company")
    if not company:
        frappe.throw("Finish ERPNext setup and set a default company first.")
    customer = make_masters()
    result = []
    for serial, priority, actions in [
        ("RF-SAMPLE-101", "Standard", []),
        ("RF-SAMPLE-102", "Urgent", ["diagnose"]),
        ("RF-SAMPLE-103", "Standard", ["diagnose", "quote"]),
    ]:
        if not frappe.db.exists("Repair Ticket", {"serial": serial}):
            doc = make_ticket(company, customer, serial, priority)
            for action in actions:
                act(doc.name, action, str(doc.modified))
                doc.reload()
            result.append((doc.name, doc.status, doc.quotation))
    return result
