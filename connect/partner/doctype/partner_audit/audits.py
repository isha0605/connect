# Copyright (c) 2026, Isha and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import get_url_to_form, now_datetime

from connect.membership import FULL_ACCESS
from connect.partner.doctype.partner_audit.partner_audit import get_audit_staff
from connect.permissions import _my_partner_with_access

AUDIT_FIELDS = [
	"name",
	"status",
	"mode_of_audit",
	"partner_tier",
	"conducted_by",
	"requested_on",
	"proposed_audit_date",
	"audit_date",
	"audit_report",
]
NON_CONFORMANCE_FIELDS = [
	"name",
	"partner_audit",
	"status",
	"department",
	"statement",
	"description",
	"closure_measures",
	"audit_date",
	"expected_closure",
	"closed_on",
]
ANSWER_FIELDS = ["name", "parent", "answered_by", "answered_on", "note", "evidence"]
# A partner answers a non-conformance while it's still open; the auditor decides the rest.
ANSWERABLE_STATUSES = ("Open", "WIP")


def my_audits() -> list[dict]:
	"""The partner's Audits page: every audit Frappe ran on the caller's partner, newest first, with
	the non-conformances it raised and the team's answers to them. Only the partner's Owners and
	Admins see audits."""
	partner = _my_partner_with_access(frappe.session.user, FULL_ACCESS)

	# Partners have no Desk access to audits, so these reads bypass permissions and are scoped to
	# the caller's own partner instead.
	audits = frappe.get_all("Partner Audit", filters={"partner": partner}, fields=AUDIT_FIELDS, order_by="creation desc")
	if not audits:
		return []

	non_conformances = frappe.get_all(
		"Partner Non Conformance",
		filters={"partner": partner, "partner_audit": ["in", [audit.name for audit in audits]]},
		fields=NON_CONFORMANCE_FIELDS,
		order_by="creation asc",
	)
	answers = _answers_of([row.name for row in non_conformances])
	names = _full_names([audit.conducted_by for audit in audits] + [answer.answered_by for answer in answers])

	answers_by_non_conformance = {}
	for answer in answers:
		answers_by_non_conformance.setdefault(answer.parent, []).append(_answer_dict(answer, names))

	by_audit = {}
	for row in non_conformances:
		row["answers"] = answers_by_non_conformance.get(row.name, [])
		by_audit.setdefault(row.pop("partner_audit"), []).append(row)

	audits.sort(key=_audit_day, reverse=True)
	return [_audit_dict(audit, names, by_audit.get(audit.name, [])) for audit in audits]


def answer_non_conformance(non_conformance: str, note: str, evidence: str | None = None) -> None:
	"""Adds the team's answer to one of their partner's open non-conformances and marks it in
	progress, for the auditor to review. `evidence` is the URL of a private file the caller uploaded."""
	user = frappe.session.user
	partner = _my_partner_with_access(user, FULL_ACCESS)
	note = (note or "").strip()
	if not note:
		frappe.throw(_("Write what you changed."))

	# Partners have no Desk access to non-conformances. This system path changes only one that
	# belongs to the caller's own partner.
	if not frappe.db.exists("Partner Non Conformance", {"name": non_conformance, "partner": partner}):
		frappe.throw(_("Non-conformance not found."), frappe.DoesNotExistError)
	doc = frappe.get_doc("Partner Non Conformance", non_conformance)
	if doc.status not in ANSWERABLE_STATUSES:
		frappe.throw(_("This non-conformance is {0}, so it can't take an answer.").format(_(doc.status)))

	if evidence:
		_attach_evidence(evidence, doc.name, user)
	doc.append("answers", {"answered_by": user, "answered_on": now_datetime(), "note": note, "evidence": evidence})
	doc.status = "WIP"
	doc.flags.ignore_permissions = True
	doc.save()
	_email_answer(doc)


def request_audit(proposed_audit_date: str, mode_of_audit: str) -> str:
	"""Asks Frappe to audit the caller's partner on a date they pick. Partner Audit checks the date
	and that no other audit is still to come."""
	partner = _my_partner_with_access(frappe.session.user, FULL_ACCESS)

	# Partners have no Desk access to audits. This system path creates one for the caller's own partner.
	audit = frappe.get_doc(
		{
			"doctype": "Partner Audit",
			"partner": partner,
			"status": "Requested",
			"proposed_audit_date": proposed_audit_date,
			"mode_of_audit": mode_of_audit,
		}
	)
	audit.insert(ignore_permissions=True)
	return audit.name


def get_my_audit_report(audit: str) -> None:
	"""Sends the report file of one of the caller's partner's audits as a download."""
	partner = _my_partner_with_access(frappe.session.user, FULL_ACCESS)
	report = frappe.db.get_value("Partner Audit", {"name": audit, "partner": partner}, "audit_report")
	if not report:
		frappe.throw(_("This audit has no report."), frappe.DoesNotExistError)
	_send_file(report)


def get_my_answer_evidence(answer: str) -> None:
	"""Sends the evidence file of one of the team's answers as a download, so every Owner and Admin
	can open it, not only whoever uploaded it."""
	partner = _my_partner_with_access(frappe.session.user, FULL_ACCESS)
	row = frappe.db.get_value(
		"Partner Non Conformance Answer",
		{"name": answer, "parenttype": "Partner Non Conformance"},
		["parent", "evidence"],
		as_dict=True,
	)
	is_mine = row and frappe.db.get_value("Partner Non Conformance", row.parent, "partner") == partner
	if not is_mine or not row.evidence:
		frappe.throw(_("This answer has no evidence."), frappe.DoesNotExistError)
	_send_file(row.evidence)


def _send_file(file_url: str) -> None:
	file = frappe.get_doc("File", {"file_url": file_url})
	frappe.local.response.filename = file.file_name
	frappe.local.response.filecontent = file.get_content()
	frappe.local.response.type = "download"


def _attach_evidence(file_url: str, non_conformance: str, user: str) -> None:
	"""Attaches a private file the caller uploaded and nothing else uses yet, so nobody can hand in
	someone else's file as evidence."""
	name = frappe.db.get_value(
		"File", {"file_url": file_url, "owner": user, "is_private": 1, "attached_to_name": ["is", "not set"]}
	)
	if not name:
		frappe.throw(_("Upload the evidence again."))
	frappe.db.set_value(
		"File",
		name,
		{"attached_to_doctype": "Partner Non Conformance", "attached_to_name": non_conformance, "attached_to_field": "answers"},
	)


def _email_answer(doc) -> None:
	frappe.sendmail(
		recipients=get_audit_staff(doc.partner, doc.auditor),
		subject=_("{0} answered a non-conformance").format(doc.partner_name or doc.partner),
		template="connect_notice",
		args={
			"tag": _("Partner audit"),
			"heading": _("{0} answered a non-conformance").format(doc.partner_name or doc.partner),
			"rows": [(_("Non-conformance"), doc.statement)],
			"paragraphs": [_("Review the answer, then close the non-conformance or set it back to Open.")],
			"action": {"label": _("Open it"), "link": get_url_to_form(doc.doctype, doc.name)},
		},
		reference_doctype=doc.doctype,
		reference_name=doc.name,
	)


def _answers_of(non_conformances: list) -> list:
	if not non_conformances:
		return []
	return frappe.get_all(
		"Partner Non Conformance Answer",
		filters={"parenttype": "Partner Non Conformance", "parent": ["in", non_conformances]},
		fields=ANSWER_FIELDS,
		order_by="answered_on asc",
	)


def _answer_dict(answer: dict, names: dict) -> dict:
	return {
		"name": answer.name,
		"answered_on": answer.answered_on,
		"answered_by": names.get(answer.answered_by),
		"note": answer.note,
		"evidence_name": answer.evidence.rsplit("/", 1)[-1] if answer.evidence else None,
	}


def _audit_dict(audit: dict, names: dict, non_conformances: list) -> dict:
	report = audit.pop("audit_report")
	conducted_by = audit.pop("conducted_by")
	return {
		**audit,
		"auditor": names.get(conducted_by),
		"has_report": bool(report),
		"non_conformances": non_conformances,
	}


def _audit_day(audit: dict) -> str:
	"""The day an audit is listed under: when it ran, else the day the partner asked for."""
	return str(audit.audit_date or audit.proposed_audit_date or audit.requested_on or "")


def _full_names(users: list) -> dict:
	"""{user: full name} for the users given, in one query."""
	users = list({user for user in users if user})
	if not users:
		return {}
	rows = frappe.get_all("User", filters={"name": ["in", users]}, fields=["name", "full_name"])
	return {row.name: row.full_name or row.name for row in rows}
