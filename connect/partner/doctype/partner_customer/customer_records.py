# Copyright (c) 2026, Isha and contributors
# For license information, please see license.txt

import re
from html import unescape

import frappe
from frappe import _
from frappe.utils import get_datetime, strip_html

from connect.partner.doctype.partner_customer.details import picked_packs
from connect.starter_packs.doctype.starter_pack_order.starter_pack_order import site_datetime

# The changes Frappe's Version history records that the Activity tab shows, by DocType.
TRACKED_FIELDS = {
	"Partner Lead": {
		"stage": "stage",
		"assigned_to": "assignee",
		"probability": "probability",
		"project_scope": "scope",
		"users": "expected users",
		"website": "website",
		"state": "state",
		"annual_revenue": "company annual revenue",
		"company_description": "company description",
	},
	# A lead's history from when each brief was its own lead.
	"Project Quote": {"lead_stage": "stage", "lead_owner": "assignee", "probability": "probability"},
	"Partner Customer": {
		"stage": "stage",
		"assigned_to": "assignee",
		"project_scope": "scope",
		"deal_value": "deal value",
		"users": "users",
		"hosting": "hosting",
		"hosting_cost": "hosting cost per month",
		"not_on_cloud_reason": "reason for not using Frappe Cloud",
		"site_url": "site URL",
		"server_name": "server name",
		"cloud_email": "customer's Frappe Cloud email",
		"website": "website",
		"state": "state",
		"annual_revenue": "company annual revenue",
		"company_description": "company description",
	},
}
USER_FIELDS = ("lead_owner", "assigned_to")


def notes_of(partner: str, customer: str) -> list[dict]:
	"""The partner team's notes on the customer, newest first. Callers check access first."""
	rows = frappe.get_all(
		"Partner Note",
		filters={"partner": partner, "customer": customer},
		fields=["name", "title", "content", "pinned", "owner", "creation"],
		order_by="creation desc",
	)
	names = _user_names({row.owner for row in rows})
	return [
		{
			"id": row.name,
			"title": row.title,
			"text": row.content or "",
			"pinned": row.pinned,
			"by": row.owner,
			"by_name": names.get(row.owner) or row.owner,
			"at": row.creation,
		}
		for row in rows
	]


def note_values(title: str, content: str) -> dict:
	title = (title or "").strip()
	if not title:
		frappe.throw(_("Give the note a title."))
	return {"title": title, "content": (content or "").strip()}


def add_note(partner: str, customer: str, title: str, content: str, quote: str | None = None) -> None:
	# Only the partner's team works with these records; callers have checked the user is on it.
	frappe.get_doc(
		{"doctype": "Partner Note", "partner": partner, "customer": customer, "quote": quote, **note_values(title, content)}
	).insert(ignore_permissions=True)


def follow_ups_of(partner: str, customer: str) -> list[dict]:
	rows = frappe.get_all(
		"Partner Follow Up",
		filters={"partner": partner, "customer": customer},
		fields=[
			"name", "followed_up_on", "mode", "spoke_to", "notes", "owner", "quote", "creation",
			"title", "meeting_link", "duration_minutes", "send_invite", "done",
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
			"send_invite": row.send_invite,
			"done": row.done,
			"logged_at": row.creation,
		}
		for row in rows
	]


def follow_up_values(values: dict) -> dict:
	"""What the follow-up and meeting dialogs send, as stored. Only what was sent is returned."""
	cleaned = {
		field: (values[field] or "").strip()
		for field in ("spoke_to", "notes", "title", "meeting_link")
		if field in values
	}
	if values.get("followed_up_on"):
		cleaned["followed_up_on"] = site_datetime(values["followed_up_on"])
	if values.get("mode"):
		cleaned["mode"] = values["mode"]
	for field in ("duration_minutes", "done"):
		if field in values:
			cleaned[field] = frappe.utils.cint(values[field])
	return cleaned


def log_follow_up(
	partner: str, customer: str, values: dict, quote: str | None = None, thread: str | None = None
) -> None:
	"""Logs a follow-up from the dialog: when, how (Call, Demo, Email, Meeting), who picked up,
	notes. One with a duration is a meeting; with `send_invite` it is posted in `thread` too."""
	invite = frappe.utils.cint(values.get("send_invite"))
	frappe.get_doc(
		{
			"doctype": "Partner Follow Up",
			"partner": partner,
			"customer": customer,
			"quote": quote,
			"send_invite": invite,
			"thread": thread if invite else None,
			**follow_up_values(values),
		}
	).insert(ignore_permissions=True)


# Marks a File and its Activity notes as the team's own, apart from what staff attach in the Desk.
TEAM_FILE = "connect_team_file"
# Which File an Activity note is about.
NOTED_FILE = re.compile(r"data-file=['\"]([^'\"]+)")


def file_records(partner: str, customer: str) -> dict[str, list[str]]:
	"""The records whose files are the partner's files on this customer: like notes, files added
	on a lead show on the customer's page, and the other way round."""
	scope = {"partner": partner, "customer": customer}
	return {doctype: frappe.get_all(doctype, filters=scope, pluck="name") for doctype in ("Partner Lead", "Partner Customer")}


def activity_of(
	records: dict[str, list[str]], briefs: list[dict], files: dict[str, list[str]] | None = None
) -> list[dict]:
	"""The record's own history, newest first: each brief arriving, the changes Frappe recorded
	on the `records` ({DocType: [names]}), and files. The page adds follow-ups and notes."""
	entries = [
		{
			"id": f"brief-{brief['name']}",
			"at": brief["at"],
			"by": brief["by"],
			"kind": "created",
			"icon": "lucide-zap",
			# On a customer's page there are several briefs, so each says which.
			"text": _("sent the brief “{0}”").format(brief["project_name"]) if brief.get("project_name") else _("sent this brief"),
		}
		for brief in briefs
	]
	for doctype, names in records.items():
		entries += _changes(doctype, names)
	entries += _file_entries(files or {})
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
					"content": ["like", f"%{TEAM_FILE}%"],
				},
				fields=["name", "owner", "creation", "comment_type", "content", "reference_name"],
			)
	users = _user_names({comment.owner for comment in comments})
	verbs = {"Attachment": _("attached {0}"), "Attachment Removed": _("deleted {0}")}
	attached = {file.name: file for file in _attached_files(files)}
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
		fields=["name", "file_url"],
	)


def _file_of(comment, file_name: str, files: dict) -> dict | None:
	"""The File the note was written for, if it's still there."""
	noted = NOTED_FILE.search(comment.content)
	file = files.get(noted.group(1)) if noted else None
	if not file:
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
		fields=["name", "owner", "creation", "data", "docname"],
		order_by="creation asc",
	)
	changes = [
		(version, field, before, after)
		for version in versions
		for field, before, after in (frappe.parse_json(version.data) or {}).get("changed", [])
		if field in tracked
	]
	reasons = {
		version.name: after
		for version in versions
		for field, before, after in (frappe.parse_json(version.data) or {}).get("changed", [])
		if field == "lost_reason" and after
	}
	users = set()
	for version, field, before, after in changes:
		users.add(version.owner)
		if field in USER_FIELDS:
			users.update((before, after))
	names_by_user = _user_names(users)
	entries = [
		entry
		for change in changes
		for entry in _change_entries(change, tracked, names_by_user, reasons.get(change[0].name))
	]
	if doctype != "Project Quote":
		entries += [entry for name in names for entry in _pack_changes(doctype, name, versions)]
	return entries


def _pack_changes(doctype: str, name: str, versions: list) -> list[dict]:
	"""Each change to a lead's or customer's Starter Packs, as the list before and after it. Frappe records
	only the rows added and removed, so the lists are worked back from the packs picked now."""
	changes = []
	after = set(picked_packs(doctype, name))
	for version in reversed([version for version in versions if version.docname == name]):
		data = frappe.parse_json(version.data) or {}
		added, removed = (
			{row["starter_pack"] for field, row in data.get(key, []) if field == "starter_packs"}
			for key in ("added", "removed")
		)
		if added or removed:
			before = (after - added) | removed
			changes.append((version, before, after))
			after = before
	if not changes:
		return []

	# In the catalog's order, as the page lists them.
	packs = frappe.get_all("Starter Pack", fields=["name", "pack_name"], order_by="creation asc")
	shown = lambda keys: ", ".join(pack.pack_name for pack in packs if pack.name in keys) or _("not set")
	users = _user_names({version.owner for version, *_rest in changes})
	return [
		{
			"id": f"{version.name}-packs",
			"at": version.creation,
			"by": users.get(version.owner) or version.owner,
			"kind": "change",
			"field": "Starter Packs",
			"from": shown(before),
			"to": shown(after),
		}
		for version, before, after in changes
	]


def _change_entries(change, tracked: dict, names: dict, lost_reason: str | None) -> list[dict]:
	version, field, before, after = change
	shown = (lambda value: names.get(value) or value) if field in USER_FIELDS else (lambda value: value)
	# Only the CRM's owner webhook changes a lead without a login.
	by = _("CRM") if version.owner == "Guest" else names.get(version.owner) or version.owner
	unset = _("Unassigned") if field in USER_FIELDS else _("not set")
	if field == "company_description":
		# Frappe records a multi-line text with its line breaks as HTML.
		before, after = (str(value or "").replace("<br>", "\n") for value in (before, after))
	entry = {
		"id": f"{version.name}-{field}",
		"at": version.creation,
		"by": by,
		"kind": "change",
		"field": tracked[field],
		"from": shown(before) or unset,
		"to": shown(after) or unset,
	}
	if field in ("stage", "lead_stage") and after == "Lost" and lost_reason:
		entry["note"] = lost_reason
	if field in ("stage", "lead_stage") and after == "Won":
		converted = {"id": f"{version.name}-converted", "kind": "note", "icon": "lucide-zap", "text": _("converted the lead to a deal")}
		return [entry, {**entry, **converted}]
	return [entry]


def _user_names(users: set[str]) -> dict:
	users = {user for user in users if user}
	if not users:
		return {}
	return dict(frappe.get_all("User", filters={"name": ["in", list(users)]}, fields=["name", "full_name"], as_list=True))
