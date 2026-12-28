import frappe
from frappe.model.document import Document
from frappe.utils import get_datetime, now_datetime

from repairflow import quotations
from repairflow.domain import FINAL, RuleError, deadline, price_line, transition


def _lines(doc):
    return [(line.item_code, line.qty, line.rate) for line in doc.lines]


class RepairTicket(Document):
    def validate(self):
        try:
            self._validate_ticket()
        except RuleError as error:
            frappe.throw(str(error))

    def _validate_ticket(self):
        previous = self.get_doc_before_save()
        self.serial = (self.serial or "").strip().upper()
        if not self.serial or not (self.complaint or "").strip():
            raise RuleError("Enter the serial and reported issue.")
        if previous:
            self._check_edits(previous)
            # Never trust timestamps, quotations or history submitted by clients.
            self.received_at = previous.received_at
            self.closed_at = previous.closed_at
            self.quotation = previous.quotation
            self.set("events", previous.events)
        else:
            if self.status and self.status != "Received":
                raise RuleError("A new repair must start at Received.")
            self.received_at = now_datetime().replace(microsecond=0)
            self.status = "Received"
            self.quotation = self.closed_at = None
            self.set("events", [])
            self._record("Device received")

        self.currency = frappe.db.get_value("Company", self.company, "default_currency")
        self.due_at = deadline(get_datetime(self.received_at), self.priority)
        total = 0
        seen = set()
        for line in self.lines:
            if line.item_code in seen:
                raise RuleError("Merge repeated items into a single estimate line.")
            seen.add(line.item_code)
            amount = price_line(line.qty, line.rate)
            line.amount = float(amount)
            total += amount
        self.estimate = float(total)

        # A tuple is assigned only by the server on a freshly loaded document.
        pending = self.flags.pop("repairflow_action", None)
        if isinstance(pending, tuple) and previous:
            self._advance(*pending)
        self.device_lock = None if self.status in FINAL else self.serial
        if self.device_lock:
            owner = frappe.db.get_value("Repair Ticket", {"device_lock": self.device_lock}, "name")
            if owner and owner != self.name:
                raise RuleError("This serial already has an open repair.")

    def _check_edits(self, old):
        if old.status in FINAL:
            raise RuleError("A returned ticket is locked. Create a new ticket for another repair.")
        if self.status != old.status:
            raise RuleError("Use the repair actions to change stage.")
        if any(
            self.has_value_changed(f)
            for f in ("serial", "customer", "company", "device_item", "priority")
        ):
            raise RuleError("Serial, customer, company, model and priority are fixed at intake.")
        if old.status not in ("Received", "Diagnosing") and (
            _lines(self) != _lines(old)
            or self.has_value_changed("complaint")
            or self.has_value_changed("diagnosis")
        ):
            raise RuleError("The submitted estimate and diagnosis are locked.")

    def _advance(self, action, note):
        next_status = transition(
            self.status, action, frappe.get_roles(), note, self.diagnosis, self.estimate
        )
        if action == "quote":
            self.quotation = quotations.create_draft(self)
            note = f"Draft quotation {self.quotation} created"
        elif self.status == "Awaiting Approval":
            quotations.check_link(self, action)
            note = f"{self.quotation} · {note or 'Estimate reopened'}"
            if action == "revise":
                self.quotation = None
        elif action == "fail":
            note = f"QC failed · {note}"
        self.status = next_status
        if next_status in FINAL:
            self.closed_at = now_datetime().replace(microsecond=0)
        self._record(note)

    def _record(self, note):
        self.append(
            "events",
            {
                "occurred_at": now_datetime().replace(microsecond=0),
                "stage": self.status,
                "actor": frappe.session.user,
                "note": note,
            },
        )
