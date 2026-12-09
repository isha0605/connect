import frappe


def execute():
	"""A partner's decline now loses its lead as "Declined the brief", which names what happened.
	Leads lost the old way move to it."""
	lead = frappe.qb.DocType("Partner Lead")
	(
		frappe.qb.update(lead)
		.set(lead.lost_reason, "Declined the brief")
		.where(lead.lost_reason == "Not taking new clients")
	).run()
