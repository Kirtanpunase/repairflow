# RepairFlow

**After-sales service management for ERPNext v16** · Python · Frappe · JavaScript · MariaDB

A repair shop receives a headset with intermittent audio. The technician estimates two cables at ₹350 each and ₹500 for labour. RepairFlow creates a ₹1,200 draft Quotation in ERPNext. A manager records the customer's approval, checks the completed work and logs the handover. If audio still cuts out, the same ticket goes back for rework with the failed check in its history.

### Try it in a browser

Download or clone the repository and open [docs/demo.html](docs/demo.html) in your browser. Select **Overdue**, filter by **Awaiting Approval** and open the headset ticket. The preview uses eight fictional records and the same board renderer as Desk. It runs offline. Use the installed app for live records and workflow actions.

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
- The **Repair Board** shows up to 500 open tickets, earliest deadline first. **Repair Turnaround** reports elapsed hours and outcomes for open and returned tickets. Both use permission-aware queries.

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

If you already have a local Git checkout, use its absolute path in place of the URL. Start the development server with `bench start` if needed. Sign in to the site and search Desk for **Repair Ticket**, **Repair Board** or **Repair Turnaround**. The page route is `/desk/repair-board`.

### Demo data and tests

Run the following only on a disposable test site. The sample command creates one fictional Customer, three non-stock Items, three tickets and one draft Quotation. It skips existing sample serials. The integration tests also exercise quotation submission and cancellation.

```bash
bench --site "$SITE" set-config allow_tests true
bench --site "$SITE" execute repairflow.demo.seed
bench --site "$SITE" run-tests --app repairflow --skip-before-tests
```

For a quick check from the repository root, run `python -m unittest discover -s tests -v`. These business-rule tests have no third-party dependencies. The GitHub Actions job runs them and checks Python, JSON and JavaScript syntax. Run the integration suite separately in Bench.

### Roles

| Role | Access |
| --- | --- |
| Repair Technician | Register devices, edit early estimates, start diagnosis and send repaired devices for QC. |
| Repair Manager | Technician actions plus quotation creation, approval recording, revisions, QC decisions and returns. |
| System Manager | All repair actions and demo setup. |

Grant the required ERPNext permissions for linked masters separately. Users creating or submitting quotations also need the corresponding ERPNext Quotation permissions. Use the Administrator account for a first demo on an isolated site.

### Scope and design decisions

Device serials are customer-provided text. The app links the model to Item without adding the device to company stock. It leaves stock movements, invoicing and payments to ERPNext. The estimate uses positive whole quantities, stock units and two-decimal rates in company currency. Taxes are reviewed on the ERPNext Quotation. Recording approval captures a staff-entered reference. It does not contact the customer.

Targets run continuously in site-local time from intake through handover. Standard repairs have 72 hours and urgent ones have 24. Waiting for customer approval counts toward that time. The final six hours are marked **Due soon**. A returned ticket keeps its final turnaround even when the report is rerun.

### Code map

- [Business rules](repairflow/domain.py) and [ticket controller](repairflow/repairflow/doctype/repair_ticket/repair_ticket.py)
- [Transition endpoint](repairflow/api.py) and [ERPNext quotation mapping](repairflow/quotations.py)
- [Board data](repairflow/queue.py), [renderer](repairflow/public/js/board.js) and [turnaround report](repairflow/repairflow/report/repair_turnaround/repair_turnaround.py)
- [Integration tests](repairflow/test_integration.py) and [standalone tests](tests/test_domain.py)

Built by Kirtan Punase. Released under [GPL-3.0-or-later](LICENSE).
