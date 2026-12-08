import frappe

from connect.partner.short_name import short_company_name


def execute():
	"""Gives every existing partner the short name a new save would fill in."""
	partners = frappe.get_all(
		"Partner",
		filters={"short_name": ["is", "not set"]},
		fields=["name", "company_name"],
	)
	for partner in partners:
		frappe.db.set_value(
			"Partner", partner.name, "short_name", short_company_name(partner.company_name), update_modified=False
		)
