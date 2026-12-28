import frappe
from frappe.tests import IntegrationTestCase

from repairflow.api import act
from repairflow.demo import make_masters, make_ticket
from repairflow.queue import board, dashboard
from repairflow.repairflow.report.repair_turnaround.repair_turnaround import execute


class TestRepairFlow(IntegrationTestCase):
    def setUp(self):
        super().setUp()
        self.company = frappe.db.get_single_value("Global Defaults", "default_company")
        self.customer = make_masters()
        self.serial = f"TEST-{frappe.generate_hash(length=8).upper()}"
        self.ticket = make_ticket(self.company, self.customer, self.serial)
        self.addCleanup(frappe.db.rollback)

    def advance(self, action, note=""):
        result = act(self.ticket.name, action, str(self.ticket.modified), note)
        self.ticket.reload()
        self.assertEqual(self.ticket.status, result["status"])
        return result

    def test_lifecycle(self):
        self.assertEqual(self.ticket.estimate, 1200)
        self.advance("diagnose")
        self.advance("quote")
        quote = frappe.get_doc("Quotation", self.ticket.quotation)
        self.assertEqual(quote.docstatus, 0)
        self.assertEqual(quote.total, 1200)
        with self.assertRaises(frappe.ValidationError):
            self.advance("approve", "Demo approval")
        quote.submit()
        self.advance("approve", "Approval A01")
        self.advance("inspect", "Replaced cables")
        self.advance("fail", "Intermittent fault")
        self.advance("inspect", "Reseated connector")
        self.advance("pass", "Audio stable")
        self.advance("close", "Handover R01")
        self.assertEqual(self.ticket.status, "Closed")
        self.assertEqual(len(self.ticket.events), 9)
        row = next(r for r in dashboard()["tickets"] if r.name == self.ticket.name)
        self.assertEqual(row.status, "Closed")
        self.assertEqual(row.estimate, 1200)
        self.assertEqual(row.target, "On time")
        self.assertIsNotNone(self.ticket.closed_at)
        self.assertIsNone(self.ticket.device_lock)
        make_ticket(self.company, self.customer, self.serial)

    def test_duplicate_serial_and_second_return(self):
        with self.assertRaises(frappe.ValidationError):
            make_ticket(self.company, self.customer, " " + self.serial.lower() + " ")
        self.advance("return", "No repair requested, receipt T01")
        self.ticket = make_ticket(self.company, self.customer, self.serial)
        self.advance("return", "Receipt T02")
        self.assertEqual(self.ticket.status, "Returned Unrepaired")

    def test_stale_action_cannot_duplicate_draft(self):
        self.advance("diagnose")
        stamp = str(self.ticket.modified)
        self.advance("quote")
        before = frappe.db.count("Quotation")
        with self.assertRaises(frappe.TimestampMismatchError):
            act(self.ticket.name, "quote", stamp)
        self.assertEqual(before, frappe.db.count("Quotation"))

    def test_protected_fields(self):
        self.ticket.status = "Closed"
        with self.assertRaises(frappe.ValidationError):
            self.ticket.save()
        self.ticket.reload()
        self.ticket.events[0].note = "Edited history"
        self.ticket.lines[0].amount = 1
        self.ticket.save()
        self.ticket.reload()
        self.assertEqual(self.ticket.events[0].note, "Device received")
        self.assertEqual(self.ticket.lines[0].amount, 700)

    def test_quote_revision(self):
        self.advance("diagnose")
        self.advance("quote")
        self.ticket.lines[0].rate = 800
        with self.assertRaises(frappe.ValidationError):
            self.ticket.save()
        self.ticket.reload()
        self.advance("revise")
        self.assertFalse(self.ticket.quotation)
        self.ticket.lines[0].rate = 800
        self.ticket.save()
        self.assertEqual(self.ticket.estimate, 2100)

    def test_board_and_report(self):
        self.assertIn(self.ticket.name, [row.name for row in board()["tickets"]])
        self.advance("return", "Handover D07")
        self.assertNotIn(self.ticket.name, [row.name for row in board()["tickets"]])
        rows = execute({"company": self.company, "target": "On time"})[1]
        self.assertIn(self.ticket.name, [row.name for row in rows])

    def test_guest_cannot_see_tickets(self):
        try:
            frappe.set_user("Guest")
            with self.assertRaises(frappe.PermissionError):
                board()
            with self.assertRaises(frappe.PermissionError):
                dashboard()
        finally:
            frappe.set_user("Administrator")

    def test_changed_quote_cannot_authorize_work(self):
        self.advance("diagnose")
        self.advance("quote")
        quote = frappe.get_doc("Quotation", self.ticket.quotation)
        quote.items[0].qty = 3
        quote.save()
        quote.submit()
        with self.assertRaises(frappe.ValidationError):
            self.advance("approve", "Unmatched quote")
        self.ticket.reload()
        self.assertEqual(self.ticket.status, "Awaiting Approval")

    def test_technician_access(self):
        user = frappe.get_doc(
            {
                "doctype": "User",
                "email": f"{self.serial.lower()}@example.com",
                "first_name": "Demo Technician",
                "send_welcome_email": 0,
                "roles": [{"role": "Repair Technician"}],
            }
        ).insert()
        try:
            frappe.set_user(user.name)
            self.assertIsNone(dashboard()["billing"])
            self.advance("diagnose")
            with self.assertRaises(frappe.PermissionError):
                self.advance("quote")
        finally:
            frappe.set_user("Administrator")
        self.assertEqual(self.ticket.events[-1].actor, user.name)

    def test_reject_stage_skip_and_fake_timestamps(self):
        self.ticket.due_at = "2099-12-31 00:00:00"
        self.ticket.save()
        self.ticket.reload()
        self.assertEqual((self.ticket.due_at - self.ticket.received_at).total_seconds(), 72 * 3600)
        with self.assertRaises(frappe.PermissionError):
            self.advance("close", "No approval")

    def test_desk_page_and_report_registered(self):
        from frappe.desk.desk_page import get

        self.assertTrue(frappe.get_meta("Repair Ticket").has_field("stage_timeline"))
        page = get("repair-board")
        self.assertIn("window.RepairFlowBoard", page.get("__script") or page.get("script"))
        self.assertEqual(
            frappe.db.get_value("Report", "Repair Turnaround", "report_type"), "Script Report"
        )

    def test_cancelled_quotation_can_be_revised(self):
        self.advance("diagnose")
        self.advance("quote")
        quote = frappe.get_doc("Quotation", self.ticket.quotation)
        quote.submit()
        quote.cancel()
        self.advance("revise")
        self.assertEqual(self.ticket.status, "Diagnosing")
        self.assertIsNone(self.ticket.quotation)

    def test_dashboard_dates_and_unrepaired(self):
        from unittest.mock import patch

        day = str(self.ticket.received_at)[:10]
        self.advance("return", "Collected without service")
        data = dashboard(day, day)
        row = next(r for r in data["tickets"] if r.name == self.ticket.name)
        self.assertEqual(row.status, "Returned Unrepaired")
        self.assertEqual(row.target, "On time")
        self.assertEqual(row.assignees, [])
        self.assertFalse(dashboard(to_date="2000-01-01")["tickets"])
        self.assertFalse(dashboard(from_date="2099-01-01")["tickets"])
        with self.assertRaises(frappe.ValidationError):
            dashboard("2026-02-01", "2026-01-01")
        with self.assertRaises(frappe.ValidationError):
            dashboard("no-date")
        with patch("repairflow.queue.DASHBOARD_LIMIT", 0):
            self.assertEqual(dashboard(day, day), {"too_many": True, "limit": 0})

    def test_assignments_and_report(self):
        task = frappe.get_doc(
            {
                "doctype": "ToDo",
                "allocated_to": "Administrator",
                "description": "Diagnose device",
                "reference_type": "Repair Ticket",
                "reference_name": self.ticket.name,
            }
        ).insert()
        rows = dashboard()["tickets"]
        row = next(r for r in rows if r.name == self.ticket.name)
        self.assertEqual(row.assignees, ["Administrator"])
        self.assertIn(row.name, [t.name for t in execute({"technician": "Administrator"})[1]])
        task.status = "Closed"
        task.save()
        self.assertNotIn(row.name, [t.name for t in execute({"technician": "Administrator"})[1]])

    def test_dashboard_counts_submitted_invoice_lines_only(self):
        from erpnext.accounts.doctype.sales_invoice.sales_invoice import make_sales_return
        from erpnext.selling.doctype.quotation.quotation import make_sales_order
        from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
        from frappe.utils import nowdate

        self.advance("diagnose")
        self.advance("quote")
        frappe.get_doc("Quotation", self.ticket.quotation).submit()
        self.advance("approve", "Approved in person")
        order = make_sales_order(self.ticket.quotation)
        order.delivery_date = nowdate()
        order.insert()
        order.submit()
        invoice = make_sales_invoice(order.name)
        # A separate sale on the same invoice must stay outside this repair.
        invoice.append(
            "items", {"item_code": self.ticket.lines[0].item_code, "qty": 1, "rate": 125}
        )
        invoice.set_missing_values()
        invoice.insert()
        key = self.ticket.name
        self.assertNotIn(key, dashboard()["billing"])
        invoice.submit()
        self.assertEqual(invoice.base_net_total, 1325)
        month = str(invoice.posting_date)[:7]
        self.assertEqual(float(dashboard()["billing"][key][month]), 1200)
        analyst = frappe.get_doc(
            {
                "doctype": "User",
                "email": f"analyst-{self.serial.lower()}@example.com",
                "first_name": "Demo Analyst",
                "send_welcome_email": 0,
                "roles": [
                    {"role": role} for role in ("Repair Manager", "Sales User", "Accounts User")
                ],
            }
        ).insert()
        try:
            frappe.set_user(analyst.name)
            self.assertEqual(float(dashboard()["billing"][key][month]), 1200)
        finally:
            frappe.set_user("Administrator")
        credit = make_sales_return(invoice.name)
        credit.insert()
        credit.submit()
        self.assertEqual(float(dashboard()["billing"][key][month]), 0)
        credit.cancel()
        self.assertEqual(float(dashboard()["billing"][key][month]), 1200)
        invoice.reload()
        invoice.cancel()
        self.assertNotIn(key, dashboard()["billing"])
