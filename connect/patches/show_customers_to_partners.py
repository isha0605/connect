import frappe


def execute():
	"""Partners now always see who the customer is. A CRM Lead made while its customer was
	anonymous gets their name and contact details, then the reveal flag is dropped."""
	if not frappe.db.has_column("Connect Thread", "is_customer_revealed"):
		return

	Thread = frappe.qb.DocType("Connect Thread")
	anonymous_leads = (
		frappe.qb.from_(Thread)
		.select(Thread.name)
		.where(Thread.is_customer_revealed == 0)
		.where(Thread.crm_lead_id.isnotnull())
		.run(pluck=True)
	)
	for thread in anonymous_leads:
		frappe.enqueue(
			"connect.crm_integration.sync_lead_identity", queue="short", enqueue_after_commit=True, thread=thread
		)

	frappe.db.sql_ddl("alter table `tabConnect Thread` drop column `is_customer_revealed`")
	frappe.client_cache.delete_value("table_columns::tabConnect Thread")
