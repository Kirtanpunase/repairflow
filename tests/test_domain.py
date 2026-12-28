from datetime import datetime, timedelta
from decimal import Decimal
from unittest import TestCase

from repairflow.domain import (
    FINAL,
    RuleError,
    available_actions,
    deadline,
    elapsed_time,
    price_line,
    timing,
    transition,
)

MANAGER = {"Repair Manager"}
TECH = {"Repair Technician"}
START = datetime(2026, 6, 1, 10)


class TestRepairs(TestCase):
    def test_currency(self):
        self.assertEqual(price_line(3, "199.95"), Decimal("599.85"))
        self.assertEqual(price_line(3, 0.1), Decimal("0.30"))

    def test_invalid_lines(self):
        for qty, rate in [
            (0, 100),
            (-1, 10),
            (1, 0),
            (0.5, 10),
            (1, 1.001),
            (1, "NaN"),
            ("", 2),
            (2, "inf"),
        ]:
            with self.subTest(qty=qty, rate=rate), self.assertRaises(RuleError):
                price_line(qty, rate)

    def test_closed_is_locked(self):
        for stage in FINAL:
            self.assertEqual(available_actions(stage, MANAGER), [])

    def test_technician_cannot_approve_or_pass(self):
        self.assertEqual(available_actions("Quality Check", TECH), [])
        with self.assertRaises(RuleError):
            transition("Awaiting Approval", "approve", TECH, "ref 001")

    def test_manager_control_and_evidence(self):
        with self.assertRaises(RuleError):
            transition("Received", "pass", MANAGER, "all good")
        with self.assertRaises(RuleError):
            transition("Quality Check", "pass", MANAGER, "  ")
        self.assertEqual(transition("Quality Check", "fail", MANAGER, "noise"), "In Repair")

    def test_quote_requires_diagnosis_and_estimate(self):
        for text, amount in [("", 100), ("Fault", 0)]:
            with self.assertRaises(RuleError):
                transition("Diagnosing", "quote", MANAGER, diagnosis=text, total=amount)

    def test_due_thresholds(self):
        due = deadline(START, "Urgent")
        self.assertEqual(due - START, timedelta(days=1))
        self.assertEqual(deadline(START, "Standard") - START, timedelta(days=3))
        self.assertEqual(timing(START, due, START), (0, "On track"))
        self.assertEqual(timing(START, due, due - timedelta(hours=6)), (18, "Due soon"))
        self.assertEqual(timing(START, due, due + timedelta(minutes=1))[1], "Overdue")

    def test_finished_time_is_frozen(self):
        due = deadline(START, "Urgent")
        later = due + timedelta(days=10)
        self.assertEqual(timing(START, due, later, due), (24, "On time"))
        self.assertEqual(timing(START, due, later, due + timedelta(hours=1)), (25, "Late"))

    def test_elapsed_seconds_do_not_round_through_hours(self):
        self.assertEqual(elapsed_time(163), "2m 43s")
        self.assertEqual(elapsed_time(0), "0s")
        self.assertEqual(elapsed_time(90061.3), "1d 1h 1m 1s")
