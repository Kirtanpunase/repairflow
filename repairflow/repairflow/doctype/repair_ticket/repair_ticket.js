// All writes go through the version-checked controller. The form never advances locally.
(() => {
    const stages = {
        Received: ["diagnose", "return"],
        Diagnosing: ["quote", "return"],
        "Awaiting Approval": ["approve", "revise", "return"],
        "In Repair": ["inspect"],
        "Quality Check": ["pass", "fail"],
        "Ready for Return": ["close"],
    };
    const actions = {
        diagnose: [__("Start diagnosis")],
        quote: [__("Create quotation")],
        approve: [__("Record approval"), __("Customer approval reference")],
        revise: [__("Revise estimate")],
        inspect: [__("Send to QC"), __("Work performed")],
        pass: [__("Pass QC"), __("Quality check results")],
        fail: [__("Send for rework"), __("Reason for rework")],
        close: [__("Confirm return"), __("Handover reference")],
        return: [__("Return unrepaired"), __("Reason and handover reference")],
    };

    function perform(frm, action) {
        if (frm.is_dirty()) return frappe.msgprint(__("Save your changes first."));
        const [title, label] = actions[action];
        const args = { ticket: frm.doc.name, modified: frm.doc.modified, action };
        const run = async (note = "") => {
            const { message } = await frappe.call({
                method: "repairflow.api.act", type: "POST", args: { ...args, note }, freeze: true,
            });
            await frm.reload_doc();
            if (action === "quote") frappe.set_route("Form", "Quotation", message.quotation);
        };
        if (label) {
            frappe.prompt([{ fieldname: "note", fieldtype: "Small Text", label, reqd: 1 }],
                ({ note }) => run(note), title, __("Confirm"));
        } else if (action === "revise") {
            frappe.confirm(__("Reopen the estimate? The previous quotation stays in ERPNext. Review old drafts before sending them."), () => run());
        } else {
            run();
        }
    }

    function showTimeline(frm) {
        const host = frm.fields_dict.stage_timeline?.wrapper;
        if (!host) return;
        host.replaceChildren();
        if (!frm.doc.events?.length) return;
        const list = document.createElement("ol");
        list.className = "rf-timeline";
        list.setAttribute("aria-label", __("Service history"));
        for (const event of frm.doc.events) {
            const entry = document.createElement("li");
            const stage = document.createElement("strong");
            stage.textContent = event.stage;
            const time = document.createElement("small");
            time.textContent = frappe.datetime.str_to_user(event.occurred_at);
            entry.append(stage, time);
            if (event === frm.doc.events.at(-1)) entry.setAttribute("aria-current", "step");
            list.append(entry);
        }
        host.append(list);
    }

    function updateTotal(frm) {
        const cents = (frm.doc.lines || []).reduce((sum, row) => sum + Math.round(flt(row.amount) * 100), 0);
        return frm.set_value("estimate", cents / 100);
    }
    async function calculate(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        await frappe.model.set_value(cdt, cdn, "amount", flt(flt(row.qty) * flt(row.rate), 2));
        await updateTotal(frm);
    }

    frappe.ui.form.on("Repair Estimate Line", { qty: calculate, rate: calculate, lines_remove: updateTotal });
    frappe.ui.form.on("Repair Ticket", {
        setup(frm) {
            frappe.require("/assets/repairflow/css/board.css");
            frm.set_query("item_code", "lines", () => ({ filters: { disabled: 0, is_sales_item: 1 } }));
        },
        refresh(frm) {
            const saved = !frm.is_new();
            const editable = !saved || ["Received", "Diagnosing"].includes(frm.doc.status);
            frm.toggle_enable(["serial", "company", "customer", "device_item", "priority"], !saved);
            frm.toggle_enable(["complaint", "diagnosis", "lines"], editable);
            showTimeline(frm);
            if (!saved) return;
            if (["Closed", "Returned Unrepaired"].includes(frm.doc.status)) frm.disable_save();
            const manager = ["Repair Manager", "System Manager"].some(role => frappe.user.has_role(role));
            if (frm.perm[0].write) {
                for (const key of stages[frm.doc.status] || []) {
                    if (!manager && !["diagnose", "inspect"].includes(key)) continue;
                    frm.add_custom_button(actions[key][0], () => perform(frm, key), __("Repair"));
                }
            }
            if (frm.doc.status === "Awaiting Approval") {
                frm.set_intro(__("Review and submit the linked quotation. Record approval only after the customer agrees."), "blue");
            }
            frm.add_custom_button(__("Repair Board"), () => frappe.set_route("repair-board"));
        },
    });
})();
