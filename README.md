# RepairFlow

**After-sales service management for ERPNext v16** · Python · Frappe · JavaScript · MariaDB

A repair shop receives a headset with intermittent audio. The technician estimates two cables at ₹350 each and ₹500 for labour. RepairFlow creates a ₹1,200 draft Quotation in ERPNext. A manager records the customer's approval, checks the completed work and logs the handover. If audio still cuts out, the same ticket goes back for rework with the failed check in its history.

### Try it in a browser

Download or clone the repository and open [docs/demo.html](docs/demo.html) in your browser. Select **Overdue**, filter by **Awaiting Approval** and open the headset ticket. The preview uses 26 fictional records and the same board renderer as Desk. It runs offline. Use the installed app for live records and workflow actions.

### Repair dashboard

**Repair Board** opens with all tickets. Select **Completed** to find a past handover, or **Open** to prioritise work by deadline. Choose a chart bar or a return outcome to inspect its exact tickets. Search by customer, model, serial or ticket ID. On phones, each result appears as a record with labelled fields.

| View | What to look for |
| --- | --- |
| Overview | Intake and returns in the latest six active months, current stage counts and the percentage of devices returned by their deadline. |
| Team & devices | The six busiest current Frappe assignees by open tickets and the six most frequently serviced models. Use **Assign** in the ticket sidebar to allocate work. Shared tickets count once per assignee. |
| Billing | Monthly net invoiced amounts, split by company currency. Only linked lines on submitted Sales Invoices count. Linked credit notes reduce the amount in their posting month. |

Both date filters apply to the intake time, including the first and last day in the site timezone. Company and assignee filters narrow the same group. The charts show returns and invoices for those tickets even if they occurred after the selected intake period. Stage, target and search narrow only the list. For more than 5,000 matching tickets, shorten the intake period to get complete totals. The list shows 20 tickets per page.

**Completed** counts successful repairs marked Closed. **Returned Unrepaired** contributes to return timing and history separately. **Estimated value** sums pre-tax estimates for the selected tickets, including closed ones, grouped by currency. To see billed amounts, follow the standard ERPNext path from the linked Quotation to Sales Order to Sales Invoice. A submitted quote alone generates no billing. The chart reads visible invoice item net amounts before tax, including discounts, and excludes unrelated items on mixed invoices. It does not track cash collections.

### How it works

| Stage | What the team does | Next stage |
| --- | --- | --- |
| Received | Record the company, customer, model, printed serial, priority and complaint. | Diagnosing |
| Diagnosing | Record the fault and enter rates for parts and labour. Create a draft Quotation. | Awaiting Approval |
| Awaiting Approval | Review and submit the Quotation in ERPNext, then record the customer's approval reference. | In Repair |
| In Repair | Record the work performed. | Quality Check |
| Quality Check | Record a pass or the reason for failure. | Ready for Return or In Repair |
| Ready for Return | Record the handover reference. | Closed |

A manager can return a device unrepaired before work begins. The ticket keeps the reason. To revise an estimate, reopen it from **Awaiting Approval**. A currently active submitted quotation must first be cancelled or marked lost in ERPNext. A revision keeps the old reference in history. Review superseded drafts in ERPNext so they are never sent by mistake.

### What the app enforces

- A unique database field allows only one open ticket per normalized serial across the site. Returning the device releases the serial for a future repair.
- The server calculates each amount and the subtotal. A manager can record approval only for a submitted, active quotation with matching customer, company, currency, item lines, units, rates and subtotal.
- A locked row and the form's modification timestamp protect against a second click or a stale tab creating a second quotation. A failed request rolls back both changes.
- The server records the actor, time, stage and evidence for each transition. Editing the form cannot rewrite previous events or skip a stage.
- The **Repair Board** and **Repair Turnaround** use permission-aware queries. The report shows elapsed time down to seconds, retains decimal hours for exports and supports intake dates and current assignee filters.

### Install on a development site

Use a separate Bench with Frappe and ERPNext v16.60 or later in the v16 series. This project was exercised with Frappe 16.68.0, ERPNext 16.64.1, Python 3.14 and MariaDB 11.8. For a new environment, start with the [Frappe installation guide](https://docs.frappe.io/framework/user/en/installation). Finish the ERPNext setup wizard, including company and selling price list, before loading sample records.

From your Bench directory, set the site name and supply the HTTPS clone URL for this repository when prompted.

```bash
SITE=repairflow.localhost
read -r -p "RepairFlow Git clone URL: " REPO_URL
bench get-app "$REPO_URL"
bench --site "$SITE" install-app repairflow
bench build --app repairflow
bench --site "$SITE" clear-cache
```

If you already have a local Git checkout, use its absolute path in place of the URL. Start the development server with `bench start` if needed. Sign in to the site and search Desk for **Repair Ticket**, **Repair Board** or **Repair Turnaround**. Open **Repair Board** from the RepairFlow sidebar.

### Upgrade a v0.1 development site

After checking out the updated app code, use the following commands in the Bench directory. Replace the site name if needed. Existing tickets need no manual changes.

```bash
SITE=repairflow.localhost
bench --site "$SITE" backup
bench --site "$SITE" migrate
bench build --app repairflow
bench --site "$SITE" clear-cache
```

Reload Desk and open **Repair Board**. A single on-time closed repair with an estimate of ₹1,200 should show one total, zero open, one completed and ₹1,200 estimated. Select **Completed** to reopen the read-only history. The ticket form uses a full-width estimate table and a timeline of the actual stage changes, including repeated checks.

### Demo data and tests

Run the following only on a disposable test site. The sample command creates one fictional Customer, three non-stock Items, three tickets and one draft Quotation. It skips existing sample serials. The integration tests also exercise quotation submission, a mixed invoice, a credit note and cancellations.

```bash
bench --site "$SITE" set-config -p allow_tests 1
bench --site "$SITE" execute repairflow.demo.seed
bench --site "$SITE" run-tests --app repairflow --skip-before-tests
bench --site "$SITE" set-config -p allow_tests 0
```

From the repository root, run `python -m unittest discover -s tests -v` and `node --test tests/metrics.test.js` for the standalone business rules and dashboard metrics. Both test suites use standard libraries. The GitHub Actions job runs them and checks Python, JSON and JavaScript syntax. Run the integration suite separately in Bench.

### Roles

| Role | Access |
| --- | --- |
| Repair Technician | Register devices, edit early estimates, start diagnosis and send repaired devices for QC. |
| Repair Manager | Technician actions plus quotation creation, approval recording, revisions, QC decisions and returns. |
| System Manager | All repair actions and demo setup. |

Grant the required ERPNext permissions for linked masters separately. Users creating or submitting quotations also need the corresponding ERPNext Quotation permissions. Billing requires read access to Sales Order and Sales Invoice. ERPNext user permissions also scope the rows included in those amounts.

### Scope and design decisions

Device serials are customer-provided text. The app links the model to Item without adding the device to company stock. It leaves stock movements, invoicing and payments to ERPNext. The estimate uses positive whole quantities, stock units and two-decimal rates in company currency. Taxes are reviewed on the ERPNext Quotation. Recording approval captures a staff-entered reference. It does not contact the customer.

Targets run continuously in site-local time from intake through handover. Standard repairs have 72 hours and urgent ones have 24. Waiting for customer approval counts toward that time. The final six hours are marked **Due soon**. A returned ticket keeps its final turnaround even when the report is rerun.

### Code map

- [Business rules](repairflow/domain.py) and [ticket controller](repairflow/repairflow/doctype/repair_ticket/repair_ticket.py)
- [Transition endpoint](repairflow/api.py) and [ERPNext quotation mapping](repairflow/quotations.py)
- [Board data](repairflow/queue.py), [billing](repairflow/billing.py), [dashboard metrics](repairflow/public/js/metrics.js), [renderer](repairflow/public/js/board.js) and [turnaround report](repairflow/repairflow/report/repair_turnaround/repair_turnaround.py)
- [Integration tests](repairflow/test_integration.py) and [standalone tests](tests/test_domain.py)

Built by Kirtan Punase. Released under [GPL-3.0-or-later](LICENSE).
