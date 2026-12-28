"""Business rules independent of Frappe. All times use the site's local clock."""

from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")
TARGET_HOURS = {"Standard": 72, "Urgent": 24}
FINAL = {"Closed", "Returned Unrepaired"}
MANAGERS = {"Repair Manager", "System Manager"}
STAFF = MANAGERS | {"Repair Technician"}
ACTIONS = {
    "Received": {"diagnose": "Diagnosing", "return": "Returned Unrepaired"},
    "Diagnosing": {"quote": "Awaiting Approval", "return": "Returned Unrepaired"},
    "Awaiting Approval": {
        "approve": "In Repair",
        "revise": "Diagnosing",
        "return": "Returned Unrepaired",
    },
    "In Repair": {"inspect": "Quality Check"},
    "Quality Check": {"fail": "In Repair", "pass": "Ready for Return"},
    "Ready for Return": {"close": "Closed"},
}
MANAGER_ACTIONS = {"quote", "revise", "approve", "pass", "fail", "return", "close"}
EVIDENCE = {
    "approve": "customer approval reference",
    "inspect": "repair work performed",
    "pass": "quality check results",
    "fail": "reason for rework",
    "return": "reason and return reference",
    "close": "handover reference",
}


class RuleError(ValueError):
    """A correctable problem with the requested operation."""


def available_actions(status, roles):
    if not STAFF.intersection(roles):
        return []
    return [
        action
        for action in ACTIONS.get(status, {})
        if action not in MANAGER_ACTIONS or MANAGERS.intersection(roles)
    ]


def transition(status, action, roles, note="", diagnosis="", total=0):
    if action not in available_actions(status, roles):
        raise RuleError("This action is unavailable at the current stage or for your role.")
    if action in EVIDENCE and not (note or "").strip():
        raise RuleError(f"Enter the {EVIDENCE[action]}.")
    if action == "quote" and (not (diagnosis or "").strip() or total <= 0):
        raise RuleError("Enter a diagnosis and a positive estimate before creating a quotation.")
    return ACTIONS[status][action]


def price_line(qty, rate):
    """Repair units are whole units. Currency amounts use two decimals."""
    try:
        units, price = Decimal(str(qty)), Decimal(str(rate))
        if not units.is_finite() or units <= 0 or units != units.to_integral_value():
            raise RuleError("Quantity must be a positive whole number.")
        if not price.is_finite() or price <= 0 or price.quantize(CENT, ROUND_HALF_UP) != price:
            raise RuleError("Rate must be positive with at most two decimal places.")
        return (units * price).quantize(CENT)
    except (InvalidOperation, TypeError) as error:
        raise RuleError("Enter a valid quantity and rate.") from error


def deadline(received, priority):
    if priority not in TARGET_HOURS:
        raise RuleError("Select a valid priority.")
    return received + timedelta(hours=TARGET_HOURS[priority])


def timing(received, due, now, finished=None):
    end = finished or now
    hours = round((end - received).total_seconds() / 3600, 2)
    if finished:
        return hours, "Late" if finished > due else "On time"
    if now > due:
        return hours, "Overdue"
    if due - now <= timedelta(hours=6):
        return hours, "Due soon"
    return hours, "On track"


def elapsed_time(seconds):
    """Format actual elapsed seconds without rounding through decimal hours."""
    minutes, seconds = divmod(max(0, int(seconds)), 60)
    hours, minutes = divmod(minutes, 60)
    days, hours = divmod(hours, 24)
    parts = ((days, "d"), (hours, "h"), (minutes, "m"), (seconds, "s"))
    return " ".join(f"{n}{suffix}" for n, suffix in parts if n) or "0s"
