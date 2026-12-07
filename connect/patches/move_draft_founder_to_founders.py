import frappe

_FOUNDER_FIELDS = ("member_name", "designation", "bio", "photo")


def execute():
	"""Unpublished Listing changes kept the first founder as "founder". The Listing now saves every
	founder as "founders", so the drafted first founder joins the saved co-founders."""
	partners = frappe.get_all("Partner", filters={"profile_draft": ["like", '%"founder"%']}, pluck="name")
	for name in partners:
		draft = frappe.parse_json(frappe.db.get_value("Partner", name, "profile_draft"))
		if "founder" not in draft:
			continue

		founder = draft.pop("founder") or {}
		# An empty founder never changed the team, so it only goes.
		if founder.get("member_name"):
			draft["founders"] = [founder, *_saved_co_founders(name)]
		frappe.db.set_value("Partner", name, "profile_draft", frappe.as_json(draft) if draft else None, update_modified=False)


def _saved_co_founders(partner: str) -> list[dict]:
	saved = frappe.get_all(
		"Partner Team Member",
		filters={"parenttype": "Partner", "parent": partner, "is_founder": 1},
		fields=list(_FOUNDER_FIELDS),
		order_by="idx asc",
	)
	return [{field: row.get(field) or "" for field in _FOUNDER_FIELDS} for row in saved[1:]]
