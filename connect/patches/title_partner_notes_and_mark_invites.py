import frappe


def execute():
	"""Notes now have a title, taken from their first line. A meeting is now an invite because
	the customer was sent it, not because it has a link."""
	for note in frappe.get_all("Partner Note", filters={"title": ["in", ["", None]]}, fields=["name", "content"]):
		content = (note.content or "").strip()
		first_line = content.split("\n")[0]
		title = first_line if len(first_line) <= 60 else f"{first_line[:57].rstrip()}…"
		# A note that is only its title isn't written out twice.
		values = {"title": title or "Note", "content": "" if content == title else content}
		frappe.db.set_value("Partner Note", note.name, values, update_modified=False)

	follow_up = frappe.qb.DocType("Partner Follow Up")
	frappe.qb.update(follow_up).set(follow_up.send_invite, 1).where(follow_up.meeting_link != "").run()
