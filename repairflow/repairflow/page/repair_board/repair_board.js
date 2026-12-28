frappe.pages["repair-board"].on_page_load = function (wrapper) {
    const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Repair Board"), single_column: true });
    const container = document.createElement("div");
    page.main.append(container);
    const assets = frappe.require(["/assets/repairflow/css/board.css", "/assets/repairflow/js/board.js"]);
    let sequence = 0;
    wrapper.loadTickets = async () => {
        const request = ++sequence;
        await assets;
        const { message } = await frappe.call("repairflow.queue.board");
        if (request !== sequence) return;
        window.RepairFlowBoard(container, message, ticket => frappe.set_route("Form", "Repair Ticket", ticket.name));
    };
    if (frappe.model.can_create("Repair Ticket")) {
        page.set_primary_action(__("New repair"), () => frappe.new_doc("Repair Ticket"), "add");
    }
    page.set_secondary_action(__("Refresh"), wrapper.loadTickets);
    page.add_inner_button(__("Turnaround report"), () => frappe.set_route("query-report", "Repair Turnaround"));
};
frappe.pages["repair-board"].on_page_show = function (wrapper) {
    return wrapper.loadTickets();
};
