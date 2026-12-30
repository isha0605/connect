# Copyright (c) 2026, Isha and contributors
# For license information, please see license.txt

from html import unescape

import frappe
from frappe import _
from frappe.utils import get_datetime, strip_html

from connect.starter_packs.doctype.starter_pack_order.starter_pack_order import site_datetime

# The changes Frappe's Version history records that the Activity tab shows, by DocType.
TRACKED_FIELDS = {
	"Partner Lead": {"stage": "Stage", "assigned_to": "Assigned to", "probability": "Probability"},
	# A lead's history from when each brief was its own lead.
	"Project Quote": {"lead_stage": "Stage", "lead_owner": "Assigned to", "probability": "Probability"},
	"Partner Customer": {"stage": "Stage", "assigned_to": "Assigned to"},
}
USER_FIELDS = ("lead_owner", "assigned_to")


def notes_of(partner: str, customer: str) -> list[dict]:
	"""The partner team's notes on the customer, newest first. Callers check access first."""
	rows = frappe.get_all(
		"Partner Note",
		filters={"partner": partner, "customer": customer},
		fields=["name", "content", "owner", "creation"],
		order_by="creation desc",
	)
	names = _user_names({row.owner for row in rows})
	return [
		{"id": row.name, "text": row.content, "by": row.owner, "by_name": names.get(row.owner), "at": row.creation}
		for row in rows
	]


def add_note(partner: str, customer: str, content: str, quote: str | None = None) -> None:
	content = (content or "").strip()
	if not content:
		frappe.throw(_("Write a note first."))
	# Only the partner's team works with these records; callers have checked the user is on it.
	frappe.get_doc(
		{"doctype": "Partner Note", "partner": partner, "customer": customer, "content": content, "quote": quote}
	).insert(ignore_permissions=True)


def follow_ups_of(partner: str, customer: str) -> list[dict]:
	rows = frappe.get_all(
		"Partner Follow Up",
		filters={"partner": partner, "customer": customer},
		fields=[
			"name", "followed_up_on", "mode", "spoke_to", "notes", "owner", "quote", "creation",
			"title", "meeting_link", "duration_minutes",
		],
		order_by="followed_up_on desc",
	)
	names = _user_names({row.owner for row in rows})
	return [
		{
			"id": row.name,
			"at": row.followed_up_on,
			"mode": row.mode,
			"spoke_to": row.spoke_to,
			"notes": row.notes,
			"by": row.owner,
			"by_name": names.get(row.owner),
			"quote": row.quote,
			"title": row.title,
			"meeting_link": row.meeting_link,
			"duration_minutes": row.duration_minutes,
			"logged_at": row.creation,
		}
		for row in rows
	]


def log_follow_up(
	partner: str, customer: str, values: dict, quote: str | None = None, thread: str | None = None
) -> None:
	"""Logs a follow-up from the dialog: when, how (Call, Demo, Email, Meeting), who picked up,
	notes. With a meeting link it is an invite to a meeting still to come, posted in `thread`."""
	values = frappe._dict(values or {})
	frappe.get_doc(
		{
			"doctype": "Partner Follow Up",
			"partner": partner,
			"customer": customer,
			"followed_up_on": site_datetime(values.followed_up_on),
			"mode": values.mode,
			"spoke_to": (values.spoke_to or "").strip(),
			"notes": (values.notes or "").strip(),
			"quote": quote,
			"title": (values.title or "").strip(),
			"meeting_link": (values.meeting_link or "").strip(),
			"duration_minutes": frappe.utils.cint(values.duration_minutes),
			"thread": thread,
		}
	).insert(ignore_permissions=True)


def file_records(partner: str, customer: str) -> dict[str, list[str]]:
	"""The records whose files are the partner's files on this customer: like notes, files added
	on a lead show on the customer's page, and the other way round."""
	scope = {"partner": partner, "customer": customer}
	return {doctype: frappe.get_all(doctype, filters=scope, pluck="name") for doctype in ("Partner Lead", "Partner Customer")}


def activity_of(
	records: dict[str, list[str]], briefs: list[dict], follow_ups: list[dict], files: dict[str, list[str]] | None = None
) -> list[dict]:
	"""The Activity tab, newest first: each brief arriving, the changes Frappe recorded on the
	`records` ({DocType: [names]}), and the follow-ups logged."""
	entries = [
		{
			"id": f"brief-{brief['name']}",
			"at": brief["at"],
			"by": brief["by"],
			"kind": "created",
			# On a customer's page there are several briefs, so each says which.
			"text": _("sent the brief “{0}”").format(brief["project_name"]) if brief.get("project_name") else _("sent this brief"),
		}
		for brief in briefs
	]
	for doctype, names in records.items():
		entries += _changes(doctype, names)
	entries += _file_entries(files or {})
	entries += [
		{
			"id": f"follow-up-{row['id']}",
			# A meeting's own time is still to come; the entry is for scheduling it.
			"at": row["logged_at"] if row["meeting_link"] else row["at"],
			"by": row["by_name"] or row["by"],
			"kind": "note",
			"text": _follow_up_text(row),
		}
		for row in follow_ups
	]
	return sorted(entries, key=lambda entry: get_datetime(entry["at"]), reverse=True)


def _file_entries(files: dict[str, list[str]]) -> list[dict]:
	"""Files attached and deleted, which Frappe notes as comments on the record."""
	comments = []
	for doctype, names in files.items():
		if names:
			comments += frappe.get_all(
				"Comment",
				filters={
					"reference_doctype": doctype,
					"reference_name": ["in", names],
					"comment_type": ["in", ["Attachment", "Attachment Removed"]],
				},
				fields=["name", "owner", "creation", "comment_type", "content", "reference_name"],
			)
	users = _user_names({comment.owner for comment in comments})
	verbs = {"Attachment": _("attached {0}"), "Attachment Removed": _("deleted {0}")}
	attached = _attached_files(files)
	entries = []
	for comment in comments:
		file_name = unescape(strip_html(comment.content)).strip()
		entry = {
			"id": f"file-{comment.name}",
			"at": comment.creation,
			"by": users.get(comment.owner) or comment.owner,
			"kind": "file",
			"text": verbs[comment.comment_type].format(file_name),
		}
		file = _file_of(comment, file_name, attached) if comment.comment_type == "Attachment" else None
		if file:
			entry["file"] = file
		entries.append(entry)
	return entries


def _attached_files(records: dict[str, list[str]]) -> list:
	names = [name for record_names in records.values() for name in record_names]
	if not names:
		return []
	return frappe.get_all(
		"File",
		filters={"attached_to_doctype": ["in", list(records)], "attached_to_name": ["in", names]},
		fields=["name", "file_name", "file_url", "attached_to_name", "creation"],
	)


def _file_of(comment, file_name: str, files: list) -> dict | None:
	"""The File an "Attachment" comment was written for, if it's still there. The comment doesn't
	name it, so it is the one on that record, by that name, made closest to that moment."""

	def seconds_apart(file) -> float:
		return abs((get_datetime(comment.creation) - get_datetime(file.creation)).total_seconds())

	matches = [
		file
		for file in files
		if file.attached_to_name == comment.reference_name and file.file_name == file_name
	]
	file = min(matches, key=seconds_apart, default=None)
	if not file or seconds_apart(file) >= 5:
		return None
	link = file.file_url if file.file_url.startswith(("http://", "https://")) else None
	return {"id": file.name, "name": file_name, "link": link}


def _changes(doctype: str, names: list[str]) -> list[dict]:
	if not names:
		return []
	tracked = TRACKED_FIELDS[doctype]
	# Version is Frappe's change history; read without permission checks for records the
	# caller has already been checked for.
	versions = frappe.get_all(
		"Version",
		filters={"ref_doctype": doctype, "docname": ["in", names]},
		fields=["name", "owner", "creation", "data"],
		order_by="creation asc",
	)
	changes = [
		(version, field, before, after)
		for version in versions
		for field, before, after in (frappe.parse_json(version.data) or {}).get("changed", [])
		if field in tracked
	]
	users = set()
	for version, field, before, after in changes:
		users.add(version.owner)
		if field in USER_FIELDS:
			users.update((before, after))
	names_by_user = _user_names(users)
	return [entry for change in changes for entry in _change_entries(change, tracked, names_by_user)]


def _change_entries(change, tracked: dict, names: dict) -> list[dict]:
	version, field, before, after = change
	shown = (lambda value: names.get(value) or value) if field in USER_FIELDS else (lambda value: value)
	# Only the CRM's owner webhook changes a lead without a login.
	by = _("CRM") if version.owner == "Guest" else names.get(version.owner) or version.owner
	entry = {
		"id": f"{version.name}-{field}",
		"at": version.creation,
		"by": by,
		"kind": "change",
		"field": tracked[field],
		"from": shown(before) or _("Not set"),
		"to": shown(after) or _("Not set"),
	}
	if field in ("stage", "lead_stage") and after == "Won":
		return [entry, {**entry, "id": f"{version.name}-converted", "kind": "note", "text": _("converted the lead to a deal")}]
	return [entry]


def _follow_up_text(row: dict) -> str:
	if row.get("meeting_link"):
		return _("scheduled the meeting “{0}”").format(row["title"])
	mode = (row["mode"] or "").lower()
	if row["spoke_to"]:
		return _("logged a {0} with {1}").format(mode, row["spoke_to"])
	return _("logged a {0}").format(mode)


def _user_names(users: set[str]) -> dict:
	users = {user for user in users if user}
	if not users:
		return {}
	return dict(frappe.get_all("User", filters={"name": ["in", list(users)]}, fields=["name", "full_name"], as_list=True))
