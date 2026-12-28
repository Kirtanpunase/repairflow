/* Shared by Frappe Desk and the offline demo. Render all record values as text. */
window.RepairFlowBoard = function (mount, { load, open }) {
    const { summary, isOpen, technicians } = window.RepairFlowMetrics;
    function el(parent, tag, cls, text) {
        const node = document.createElement(tag);
        if (cls) node.className = "rf-" + cls;
        if (text != null) node.textContent = text;
        parent.append(node);
        return node;
    }
    function button(parent, cls, label, action) {
        const b = el(parent, "button", cls, label);
        b.type = "button";
        b.onclick = action;
        return b;
    }
    function field(parent, title, type) {
        const label = el(parent, "label", "field");
        el(label, "span", "", title);
        const control = el(label, type === "select" ? "select" : "input", "control");
        if (type !== "select") control.type = type;
        return control;
    }
    function options(select, placeholder, values) {
        const value = select.value;
        select.replaceChildren(new Option(placeholder, ""));
        for (const v of new Set(values)) select.add(new Option(v, v));
        if (value && [...select.options].some(o => o.value === value)) select.value = value;
    }
    const money = (amount, currency) => new Intl.NumberFormat("en-IN", {
        style: "currency", currency, minimumFractionDigits: 0, maximumFractionDigits: 2,
    }).format(amount);
    const period = key => new Date(key + "-01T12:00:00").toLocaleDateString("en-GB", {
        month: "short", year: "numeric",
    });
    const iconPaths = [
        "M4 5h16v15H4z M8 3v4m8-4v4M8 11h8m-8 4h5",
        "M3 5h7l2 3h9v12H3z M7 14h10",
        "M12 8v5 M12 16v.3 M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0",
        "m7 12 3 3 7-7 M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0",
        "M12 7v5l3 2 M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0",
        "M14 3a6 6 0 0 0-5 8L3 17a3 3 0 0 0 4 4l6-6a6 6 0 0 0 8-7l-4 4-4-4 4-4z",
        "M12 2 4 5v6q0 7 8 11 8-4 8-11V5z M8 11l3 3 5-5",
        "M5 3h14v18l-3-2-4 2-4-2-3 2z M9 8h6m-6 4h6m-6 4h3",
    ];
    const root = document.createElement("section");
    root.className = "rf-board";
    mount.replaceChildren(root);
    const filters = el(root, "div", "filters");
    const from = field(filters, "Received from", "date");
    const to = field(filters, "Received through", "date");
    const company = field(filters, "Company", "select");
    const technician = field(filters, "Technician / assignee", "select");
    button(filters, "reset", "Reset filters", clear);
    const notice = el(root, "div", "notice");
    notice.setAttribute("role", "status");
    const content = el(root, "div", "content");
    let data, stats, sequence = 0, tab = "Overview", metric = 0, page = 0;
    let selection, cards, list, listTitle, counter, search, stage, deadline, body, empty, pager, clearView;
    const size = 20;

    async function refresh() {
        const request = ++sequence;
        content.hidden = true;
        notice.hidden = false;
        if (from.value && to.value && from.value > to.value) {
            notice.textContent = "Choose an end date on or after the start date.";
            return;
        }
        notice.textContent = "Loading repairs…";
        try {
            const result = await load({ from_date: from.value, to_date: to.value });
            if (request !== sequence) return;
            if (result.too_many) {
                notice.textContent = "More than " + result.limit.toLocaleString("en-IN") +
                    " tickets found. Choose a shorter intake period to see complete totals.";
                return;
            }
            data = result;
            options(company, "All companies", data.tickets.map(t => t.company).sort());
            options(technician, "All assignees", data.tickets.flatMap(technicians).sort());
            update();
            notice.hidden = true;
            content.hidden = false;
        } catch (error) {
            if (request !== sequence) return;
            notice.textContent = "Could not load repairs. Check your access and refresh the board.";
            console.error(error);
        }
    }
    function clear() {
        from.value = to.value = company.value = technician.value = "";
        metric = 0;
        tab = "Overview";
        return refresh();
    }
    from.onchange = to.onchange = refresh;
    company.onchange = technician.onchange = () => { metric = 0; update(); };

    function update() {
        const rows = data.tickets.filter(t => (!company.value || company.value === t.company)
            && (!technician.value || technicians(t).includes(technician.value)));
        stats = summary(rows, data.billing);
        content.replaceChildren();
        const prices = [...stats.estimates].map(([currency, cents]) => money(cents / 100, currency));
        const groups = [
            ["Total repairs", rows], ["Open", stats.open], ["Overdue", stats.target.get("Overdue")],
            ["Completed", stats.status.get("Closed")], ["Awaiting approval", stats.status.get("Awaiting Approval")],
            ["In repair", stats.status.get("In Repair")], ["Quality check", stats.status.get("Quality Check")],
            ["Estimated value", stats.priced, prices.join(" · ") || "—"],
        ];
        const metrics = el(content, "div", "metrics");
        cards = groups.map(([label, group, value], i) => {
            const card = button(metrics, "metric", "", () => select(label, group, i));
            card.dataset.metric = i;
            const icon = el(card, "span", "icon");
            icon.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' + iconPaths[i] + '"/></svg>';
            const pair = el(card, "span", "pair");
            el(pair, "span", "", label);
            el(pair, "strong", "", value || group.length);
            if (i === 7) card.title = "Pre-tax estimates across the selected tickets, grouped by currency";
            return card;
        });
        if (rows.length) {
            const tabs = el(content, "div", "tabs");
            const charts = el(content, "div", "charts");
            const labels = ["Overview", "Team & devices", "Billing"];
            const switches = labels.map(name => button(tabs, "tab", name, () => {
                tab = name;
                drawCharts();
            }));
            function drawCharts() {
                switches.forEach((b, i) => b.setAttribute("aria-pressed", String(labels[i] === tab)));
                charts.replaceChildren();
                charts.dataset.view = tab;
                if (tab === "Overview") overview(charts);
                else if (tab === "Team & devices") team(charts);
                else billing(charts);
            }
            drawCharts();
        }
        buildList();
        if (metric == null) metric = 0;
        select(groups[metric][0], groups[metric][1], metric, false);
    }
    function panel(parent, title, subtitle) {
        const box = el(parent, "section", "panel");
        el(box, "h3", "title", title);
        el(box, "p", "description", subtitle);
        return box;
    }
    function drill(title, rows) {
        select(title, rows, null);
    }
    function bar(parent, label, value, ratio, rows, tone = "teal", title = label) {
        const b = button(parent, "bar", "", () => drill(title, rows));
        b.dataset.tone = tone;
        b.title = title;
        el(b, "span", "bar-label", label);
        const line = el(b, "span", "track");
        el(line, "span", "fill").style.width = (ratio * 100) + "%";
        el(b, "strong", "", value);
        return b;
    }
    function overview(parent) {
        const trend = panel(parent, "Repair activity", "Monthly intake and returns for the selected tickets");
        const series = [["Received", stats.received, "blue"], ["Returned", stats.returned, "teal"]];
        const legend = el(trend, "div", "legend");
        series.forEach(([label, , tone]) => el(legend, "span", "key", label).dataset.tone = tone);
        const months = [...new Set([...stats.received.keys(), ...stats.returned.keys()])].sort();
        const max = Math.max(...series.flatMap(([, group]) => [...group.values()].map(a => a.length)));
        const plot = el(trend, "div", "plot");
        for (const key of months.slice(-6)) {
            const column = el(plot, "div", "month");
            const pair = el(column, "div", "columns");
            for (const [label, group, tone] of series) {
                const rows = group.get(key) || [];
                const title = label + " · " + period(key);
                const b = button(pair, "column", "", () => drill(title, rows));
                b.dataset.tone = tone;
                b.title = title + " · " + rows.length;
                b.setAttribute("aria-label", b.title);
                el(b, "span", "", rows.length);
                el(b, "i", "").style.height = (rows.length / max * 78) + "%";
            }
            el(column, "small", "", period(key));
        }
        if (months.length > 6) el(trend, "small", "hint", "Latest six active months");

        const stages = panel(parent, "By stage", "Current stage of each ticket");
        const active = [...stats.status].filter(([, rows]) => rows.length);
        const high = Math.max(...active.map(([, rows]) => rows.length));
        for (const [label, rows] of active) {
            bar(stages, label, rows.length, rows.length / high, rows, label === "Closed" ? "teal" : "blue");
        }
        const target = panel(parent, "On-time returns", "Includes devices returned unrepaired");
        const count = stats.history.length;
        const onTime = stats.target.get("On time");
        const pc = count ? 100 * onTime.length / count : 0;
        const ring = button(target, "ring", "", () => drill("Return history", stats.history));
        ring.setAttribute("aria-label", "Return history · " + count);
        ring.style.setProperty("--share", pc + "%");
        ring.disabled = !count;
        el(ring, "strong", "", count ? Math.round(pc) + "%" : "—");
        for (const label of ["On time", "Late"]) {
            const group = stats.target.get(label);
            const line = button(target, "result", "", () => drill(label, group));
            el(line, "span", "key", label).dataset.tone = label === "Late" ? "amber" : "teal";
            el(line, "strong", "", group.length);
        }
    }
    function team(parent) {
        function ranked(title, subtitle, groups, tone) {
            const box = panel(parent, title, subtitle);
            const sorted = [...groups].sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0]));
            if (!sorted.length) el(box, "div", "quiet", "No open repairs in this selection.");
            for (const [name, rows] of sorted.slice(0, 6)) {
                bar(box, name, rows.length, rows.length / sorted[0][1].length, rows, tone);
            }
            if (sorted.length > 6) el(box, "small", "hint", "Top six by ticket count");
        }
        ranked("Technician workload", "Open tickets per current assignee. Shared tickets count once per person.",
            stats.workload, "blue");
        ranked("Most serviced models", "All tickets grouped by device model.", stats.models, "teal");
    }
    function billing(parent) {
        const box = panel(parent, "Net invoiced by month",
            "Submitted invoice lines and credits linked through a repair quotation and sales order. Excludes taxes.");
        if (!stats.canBill) {
            el(box, "div", "quiet", "Read access to Sales Orders and Sales Invoices is required.");
        } else if (!stats.billed.size) {
            el(box, "div", "quiet", "No linked invoices are visible for these repairs. Estimates appear separately above.");
        }
        for (const [currency, months] of stats.billed) {
            const amounts = [...months.values()].map(v => v.total);
            el(box, "strong", "total", money(amounts.reduce((a, b) => a + b, 0), currency) + " · " + currency);
            const peak = Math.max(...amounts.map(Math.abs)) || 1;
            for (const [month, { total, rows }] of [...months].sort(([a], [b]) => a.localeCompare(b))) {
                bar(box, period(month), money(total, currency), Math.abs(total) / peak, rows,
                    total < 0 ? "amber" : "teal", "Invoiced · " + period(month) + " · " + currency);
            }
        }
    }

    function buildList() {
        list = el(content, "section", "panel");
        const tools = el(list, "div", "tools");
        const title = el(tools, "div", "heading");
        listTitle = el(title, "h3", "title");
        listTitle.tabIndex = -1;
        counter = el(title, "span", "count");
        counter.setAttribute("aria-live", "polite");
        clearView = button(title, "reset", "Show all", () => select("Total repairs", stats.rows, 0));
        search = el(tools, "input", "control");
        search.type = "search";
        search.placeholder = "Find ticket, customer or serial";
        search.setAttribute("aria-label", "Find a ticket");
        stage = el(tools, "select", "control");
        stage.setAttribute("aria-label", "Stage");
        deadline = el(tools, "select", "control");
        deadline.setAttribute("aria-label", "Return target");
        const area = el(list, "div", "scroll");
        const table = el(area, "table", "table");
        const head = table.createTHead().insertRow();
        for (const label of ["Ticket / Serial", "Customer / Device", "Stage", "Estimate", "Return target", "Assigned to"]) {
            el(head, "th", "", label).scope = "col";
        }
        body = table.createTBody();
        empty = el(list, "div", "empty");
        pager = el(list, "div", "foot");
        stage.onchange = deadline.onchange = search.oninput = () => { page = 0; draw(); };
    }
    function select(label, rows, index, focus = true) {
        metric = index;
        cards.forEach((c, i) => c.setAttribute("aria-pressed", String(i === index)));
        const openRows = rows.filter(isOpen).sort((a, b) => a.minutes_left - b.minutes_left);
        const history = rows.filter(t => !isOpen(t)).sort((a, b) => String(b.closed_at).localeCompare(String(a.closed_at)));
        selection = [...openRows, ...history];
        listTitle.textContent = index === 0 ? "Repair tickets" : label;
        search.value = stage.value = deadline.value = "";
        options(stage, "All stages", [...stats.status.keys()].filter(s => rows.some(t => t.status === s)));
        options(deadline, "All targets", [...stats.target.keys()].filter(s => rows.some(t => t.target === s)));
        page = 0;
        draw();
        if (focus) {
            listTitle.focus({ preventScroll: true });
            list.scrollIntoView({ block: "nearest" });
        }
    }
    function draw() {
        const term = search.value.trim().toLowerCase();
        const matches = selection.filter(t => (!stage.value || stage.value === t.status)
            && (!deadline.value || deadline.value === t.target)
            && [t.name, t.customer, t.device_item, t.serial].some(v => String(v).toLowerCase().includes(term)));
        counter.textContent = matches.length;
        clearView.hidden = metric === 0 && !term && !stage.value && !deadline.value;
        body.replaceChildren();
        empty.hidden = matches.length > 0;
        empty.textContent = !stats.rows.length ? "No tickets in this selection. Try resetting the filters or create a repair."
            : metric === 1 && !stats.open.length ? "No open repairs. Select Show all to view past returns."
            : "No repairs match these filters.";
        const start = page * size;
        for (const t of matches.slice(start, start + size)) {
            const tr = body.insertRow();
            tr.onclick = () => open(t);
            const cell = (label, value) => {
                const td = tr.insertCell();
                td.dataset.label = label;
                if (value != null) td.textContent = value;
                return td;
            };
            const id = cell("Ticket");
            const link = el(id, "button", "link", t.name);
            link.type = "button";
            el(id, "small", "", t.serial);
            const who = cell("Customer");
            el(who, "strong", "", t.customer);
            el(who, "small", "", t.device_item);
            el(cell("Stage"), "span", "pill", t.status).dataset.stage = t.status;
            cell("Estimate", Number(t.estimate) ? money(t.estimate, t.currency) : "—");
            const due = cell("Return target");
            due.dataset.target = t.target;
            const minutes = Math.abs(t.minutes_left);
            const time = minutes < 1 ? "<1m" : minutes < 60 ? minutes + "m" :
                Math.floor(minutes / 60) + "h " + (minutes % 60) + "m";
            const active = isOpen(t);
            el(due, "strong", "due", active ? time + (t.target === "Overdue" ? " late" : " left") : t.target);
            el(due, "small", "", active ? t.priority + " priority" : t.elapsed + " elapsed");
            due.title = active ? "Due " + t.due_at : "Returned " + t.closed_at;
            cell("Assigned to", technicians(t).join(", "));
        }
        pager.replaceChildren();
        el(pager, "span", "", "Open by deadline, then latest returns · Due soon within 6 hours");
        if (matches.length > size) {
            const nav = el(pager, "div", "pagination");
            button(nav, "reset", "Previous", () => { page--; draw(); }).disabled = page === 0;
            el(nav, "span", "", (start + 1) + "–" + Math.min(start + size, matches.length) + " of " + matches.length);
            button(nav, "reset", "Next", () => { page++; draw(); }).disabled = start + size >= matches.length;
        }
    }
    return { refresh, clear };
};
