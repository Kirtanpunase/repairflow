/* The Desk page and local demo share this renderer. User data is assigned via textContent. */
window.RepairFlowBoard = function (mount, data, onOpen) {
    const root = document.createElement("section");
    root.className = "rf-board";
    mount.replaceChildren(root);
    const tickets = data.tickets;
    const element = (parent, tag, cls, text) => {
        const el = document.createElement(tag);
        if (cls) el.className = "rf-" + cls;
        if (text != null) el.textContent = text;
        parent.append(el);
        return el;
    };
    const kinds = ["All open", "Overdue", "Due soon", "On track"];
    const glyphs = [
        "M4 4h16v16H4z M8 9h8 M8 14h5",
        "M12 8v5 M12 16v.3 M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0",
        "M12 7v5l3 2 M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0",
        "m7 12 3 3 7-7 M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0",
    ];
    let selected = 0;
    if (data.truncated) element(root, "p", "warning", "Showing the first 500 open repairs by due time. See the report for all tickets.");
    const metrics = element(root, "div", "metrics");
    const cards = kinds.map((label, i) => {
        const card = element(metrics, "button", "metric");
        card.type = "button";
        card.dataset.kind = i;
        const n = tickets.filter(t => !i || t.target === label).length;
        const icon = element(card, "span", "icon");
        icon.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' + glyphs[i] + '"/></svg>';
        const summary = element(card, "span", "summary");
        element(summary, "span", "", label);
        element(summary, "strong", "", n);
        card.onclick = () => { selected = i; draw(); };
        return card;
    });
    const panel = element(root, "div", "panel");
    const tools = element(panel, "div", "tools");
    const heading = element(tools, "div", "heading");
    element(heading, "strong", "", "Service queue");
    const counter = element(heading, "span", "count");
    counter.setAttribute("aria-live", "polite");
    const search = element(tools, "input", "search");
    search.type = "search";
    search.placeholder = "Find ticket, customer or serial";
    search.setAttribute("aria-label", search.placeholder);
    const stage = element(tools, "select", "stage");
    stage.setAttribute("aria-label", "Stage");
    stage.add(new Option("All stages", ""));
    [...new Set(tickets.map(t => t.status))].sort().forEach(s => stage.add(new Option(s, s)));
    const area = element(panel, "div", "scroll");
    const table = element(area, "table", "table");
    const head = table.createTHead().insertRow();
    ["Ticket", "Customer / Device", "Stage", "Estimate", "Time to return", ""].forEach(
        s => element(head, "th", "", s)
    );
    const body = table.createTBody();
    const empty = element(panel, "div", "empty", "No repairs match these filters.");
    const foot = element(panel, "div", "foot");
    element(foot, "span", "", "Earliest due first");
    element(foot, "span", "", "Due soon = 6 hours or less");
    function draw() {
        cards.forEach((c, i) => c.setAttribute("aria-pressed", String(selected === i)));
        const query = search.value.trim().toLowerCase();
        const matching = tickets.filter(t => (!selected || t.target === kinds[selected]) &&
            (!stage.value || stage.value === t.status) &&
            [t.name, t.customer, t.device_item, t.serial].some(v => String(v).toLowerCase().includes(query)));
        counter.textContent = String(matching.length);
        body.replaceChildren();
        empty.hidden = matching.length > 0;
        for (const t of matching) {
            const row = body.insertRow();
            row.onclick = () => onOpen(t);
            const first = row.insertCell();
            const open = element(first, "button", "link", t.name);
            open.type = "button";
            element(first, "small", "", t.serial);
            const who = row.insertCell();
            element(who, "strong", "", t.customer);
            element(who, "small", "", t.device_item);
            const pill = element(row.insertCell(), "span", "pill", t.status);
            pill.dataset.stage = t.status;
            const amount = row.insertCell();
            amount.textContent = !t.estimate ? "—" : new Intl.NumberFormat("en-IN", {
                style: "currency", currency: t.currency, minimumFractionDigits: 0, maximumFractionDigits: 2,
            }).format(t.estimate);
            const due = row.insertCell();
            due.dataset.kind = kinds.indexOf(t.target);
            const m = Math.abs(t.minutes_left);
            const text = m < 60 ? m + "m" : Math.floor(m / 60) + "h " + (m % 60) + "m";
            element(due, "strong", "due", text + (t.target === "Overdue" ? " late" : " left"));
            element(due, "small", "", t.priority + " priority");
            element(row.insertCell(), "span", "arrow", "›");
        }
    }
    stage.onchange = search.oninput = draw;
    draw();
};
