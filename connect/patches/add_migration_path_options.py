import frappe

MIGRATION_PATHS = [
	"Busy to ERPNext",
	"Microsoft Dynamics to ERPNext",
	"Odoo to ERPNext",
	"Oracle NetSuite to ERPNext",
	"QuickBooks to ERPNext",
	"SAP B1 to ERPNext",
	"SAP to ERPNext",
	"Sage to ERPNext",
	"Spreadsheets to ERPNext",
	"Tally to ERPNext",
	"Xero to ERPNext",
	"Zoho Books to ERPNext",
]


def execute():
	"""Create the migration options a partner can pick on their profile."""
	for title in MIGRATION_PATHS:
		if not frappe.db.exists("Migration Path", title):
			frappe.get_doc({"doctype": "Migration Path", "title": title}).insert()
