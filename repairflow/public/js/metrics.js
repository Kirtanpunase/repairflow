/* The Desk page and offline demo use the same ticket groups for charts and drill-downs. */
(() => {
    const stages = ["Received", "Diagnosing", "Awaiting Approval", "In Repair", "Quality Check",
        "Ready for Return", "Closed", "Returned Unrepaired"];
    const isOpen = t => !["Closed", "Returned Unrepaired"].includes(t.status);
    const technicians = t => t.assignees.length ? t.assignees : ["Unassigned"];
    const month = value => String(value).slice(0, 7);
    const add = (map, key, row) => {
        if (!map.has(key)) map.set(key, []);
        map.get(key).push(row);
    };

    function summary(rows, billing) {
        const status = new Map(stages.map(s => [s, []]));
        const target = new Map(["Overdue", "Due soon", "On track", "On time", "Late"].map(s => [s, []]));
        const received = new Map(), returned = new Map(), workload = new Map(), models = new Map();
        const estimates = new Map(), billed = new Map();
        const open = [], priced = [], history = [];
        for (const t of rows) {
            add(status, t.status, t);
            add(target, t.target, t);
            add(received, month(t.received_at), t);
            add(models, t.device_item, t);
            if (isOpen(t)) {
                open.push(t);
                for (const name of technicians(t)) add(workload, name, t);
            } else {
                history.push(t);
                add(returned, month(t.closed_at), t);
            }
            if (Number(t.estimate) > 0) {
                priced.push(t);
                // Sum two-decimal estimates as integer minor units, per currency.
                const cents = Math.round(Number(t.estimate) * 100);
                estimates.set(t.currency, (estimates.get(t.currency) || 0) + cents);
            }
            if (billing && Object.hasOwn(billing, t.name)) {
                for (const [period, value] of Object.entries(billing[t.name])) {
                    if (!billed.has(t.currency)) billed.set(t.currency, new Map());
                    const amounts = billed.get(t.currency);
                    if (!amounts.has(period)) amounts.set(period, { total: 0, rows: [] });
                    const entry = amounts.get(period);
                    entry.total += Number(value);
                    entry.rows.push(t);
                }
            }
        }
        return { rows, open, priced, history, estimates, status, target, received, returned,
            workload, models, billed, canBill: billing != null };
    }

    const api = { summary, isOpen, technicians };
    if (typeof module !== "undefined" && module.exports) module.exports = api;
    else window.RepairFlowMetrics = api;
})();
