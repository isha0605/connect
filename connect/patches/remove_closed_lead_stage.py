import frappe


def execute():
	"""Removes the Partner Lead stage "Closed". A lead a partner closed by hand becomes Lost, and a
	CRM status matched to Closed is no longer matched to any stage."""
	lead = frappe.qb.DocType("Partner Lead")
	(
		frappe.qb.update(lead)
		.set(lead.stage, "Lost")
		.set(lead.lost_reason, "Other")
		.where(lead.stage == "Closed")
	).run()

	# An empty stage on a partner's map means the status isn't synced; a default needs a stage.
	status_map = frappe.qb.DocType("Partner CRM Status Map")
	frappe.qb.update(status_map).set(status_map.stage, "").where(status_map.stage == "Closed").run()
	frappe.db.delete("CRM Status Default", {"stage": "Closed"})
