frappe.query_reports["Repair Turnaround"] = {
    filters: [
        { fieldname: "from_date", label: __("Received from"), fieldtype: "Date" },
        { fieldname: "to_date", label: __("Received through"), fieldtype: "Date" },
        { fieldname: "technician", label: __("Assigned to"), fieldtype: "Link", options: "User" },
        { fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company" },
        { fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer" },
        { fieldname: "status", label: __("Stage"), fieldtype: "Select",
            options: ["", "Received", "Diagnosing", "Awaiting Approval", "In Repair", "Quality Check",
                "Ready for Return", "Closed", "Returned Unrepaired"] },
        { fieldname: "target", label: __("Target"), fieldtype: "Select",
            options: ["", "Overdue", "Due soon", "On track", "Late", "On time"] },
    ],
};
