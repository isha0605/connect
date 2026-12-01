import frappe


def execute():
	"""Drops Partner CRM Settings' default lead status. A new CRM lead now starts on the status the
	partner matched to Open, so nothing reads it."""
	if frappe.db.has_column("Partner CRM Settings", "default_lead_status"):
		frappe.db.sql_ddl("alter table `tabPartner CRM Settings` drop column `default_lead_status`")
	frappe.client_cache.delete_value("table_columns::tabPartner CRM Settings")
