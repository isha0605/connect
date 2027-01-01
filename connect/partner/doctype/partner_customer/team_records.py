# Copyright (c) 2026, Isha and contributors
# For license information, please see license.txt

"""Changes to the notes and follow-ups a partner's team keeps about a customer, from the
customer's page or one of their leads."""

import frappe
from frappe import _

from connect.partner.doctype.partner_customer.customer_records import follow_up_values, note_values
from connect.partner.doctype.partner_customer.record_attachments import _get_row
from connect.permissions import _check_can_write


def update_note(page: str, name: str, note: str, title: str, content: str = "") -> None:
	_save(_get_record("Partner Note", page, name, note), note_values(title, content))


def pin_note(page: str, name: str, note: str, pinned: int) -> None:
	_save(_get_record("Partner Note", page, name, note), {"pinned": frappe.utils.cint(pinned)})


def delete_note(page: str, name: str, note: str) -> None:
	# _get_record has checked the note is this team's.
	_get_record("Partner Note", page, name, note).delete(ignore_permissions=True)


def update_follow_up(page: str, name: str, follow_up: str, values: dict) -> None:
	doc = _get_record("Partner Follow Up", page, name, follow_up)
	values = follow_up_values(frappe.parse_json(values))
	# Marking a meeting done tells the customer nothing; any other change rewrites their invite.
	if set(values) - {"done"}:
		_check_can_change_invite(doc)
	_save(doc, values)


def delete_follow_up(page: str, name: str, follow_up: str) -> None:
	doc = _get_record("Partner Follow Up", page, name, follow_up)
	# Nobody can post in a closed chat, but the team can still clear the meeting from their list.
	if not _is_chat_closed(doc):
		_check_can_change_invite(doc)
	# _get_record has checked the follow-up is this team's.
	doc.delete(ignore_permissions=True)


def _get_record(doctype: str, page: str, name: str, record: str):
	"""The note or follow-up, if it is on a lead or customer this user may work."""
	row = _get_row(page, name)
	scope = {"name": record, "partner": row.partner, "customer": row.customer}
	if not frappe.db.exists(doctype, scope):
		frappe.throw(_("Record not found."), frappe.DoesNotExistError)
	return frappe.get_doc(doctype, record)


def _save(doc, values: dict) -> None:
	doc.update(values)
	# These are system DocTypes; _get_record checked this user works with the record.
	doc.save(ignore_permissions=True)


def _is_chat_closed(doc) -> bool:
	return bool(doc.thread) and frappe.db.get_value("Connect Thread", doc.thread, "status") == "Closed"


def _check_can_change_invite(doc) -> None:
	"""An invite's card is in the customer's thread, so changing it is writing there."""
	if not doc.send_invite or not doc.thread:
		return

	from connect.messaging.doctype.connect_thread.connect_thread import ensure_partner_member

	ensure_partner_member(doc.thread, frappe.session.user, frappe.session.user)
	_check_can_write(doc.thread, frappe.session.user)
