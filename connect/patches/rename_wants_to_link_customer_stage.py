import frappe


def execute():
	"""Renames the Partner Customer stage "Wants to link" to "Awaiting approval"."""
	customer = frappe.qb.DocType("Partner Customer")
	(
		frappe.qb.update(customer)
		.set(customer.stage, "Awaiting approval")
		.where(customer.stage == "Wants to link")
	).run()
