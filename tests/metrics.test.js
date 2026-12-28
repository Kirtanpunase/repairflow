const { test } = require("node:test");
const assert = require("node:assert/strict");
const { summary } = require("../repairflow/public/js/metrics.js");

const base = {
    name: "RF-1", received_at: "2026-11-30 13:00:00", device_item: "Radio",
    status: "In Repair", target: "Overdue", assignees: ["A", "B"], estimate: 0.1, currency: "INR",
};
const closed = { ...base, name: "RF-2", closed_at: "2026-12-01", status: "Closed",
    target: "On time", estimate: 0.2 };
const returned = { ...closed, name: "RF-3", status: "Returned Unrepaired", target: "Late",
    estimate: 100, currency: "USD" };

test("closed and unrepaired are separate and both count as returns", () => {
    const s = summary([base, closed, returned], {});
    assert.deepEqual(s.open, [base]);
    assert.deepEqual(s.history, [closed, returned]);
    assert.deepEqual(s.status.get("Closed"), [closed]);
    assert.equal(s.received.get("2026-11").length, 3);
    assert.equal(s.returned.get("2026-12").length, 2);
    assert.deepEqual(s.target.get("Late"), [returned]);
    assert.equal(s.models.get("Radio").length, 3);
});

test("each active assignee gets workload credit, with a separate unassigned group", () => {
    const free = { ...base, name: "RF-4", assignees: [], estimate: 0 };
    const s = summary([base, closed, free], null);
    assert.equal(s.workload.get("A").length, 1);
    assert.deepEqual(s.workload.get("B"), [base]);
    assert.deepEqual(s.workload.get("Unassigned"), [free]);
    assert.equal(s.open.length, 2);
    assert.equal(s.canBill, false);
    assert.equal(s.priced.length, 2);
});

test("estimates, invoices, credits and currencies stay separate", () => {
    const s = summary([base, closed, returned], {
        "RF-1": { "2026-12": "0.10" }, "RF-2": { "2026-12": "1200", "2027-01": "-600" },
        "RF-9": { "2026-12": "9999" },
    });
    assert.equal(s.estimates.get("INR"), 30);
    assert.equal(s.estimates.get("USD"), 10000);
    assert.equal(s.billed.size, 1);
    assert.equal(s.billed.get("INR").get("2026-12").total, 1200.1);
    assert.deepEqual(s.billed.get("INR").get("2027-01"), { total: -600, rows: [closed] });
});

test("a ticket with a quote but no submitted invoice has no billed amount", () => {
    const s = summary([{ ...closed, quotation: "Q-1" }], {});
    assert.equal(s.billed.size, 0);
    assert.equal(s.canBill, true);
    assert.equal(summary([], {}).rows.length, 0);
});
