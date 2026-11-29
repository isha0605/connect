# Copyright (c) 2026, Isha and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from connect.membership import FULL_ACCESS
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


def my_audits() -> list[dict]:
	"""The partner's Audits page: every audit Frappe ran on the caller's partner, newest first, with
	the non-conformances it raised. Only the partner's Owners and Admins see audits."""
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
	auditors = _full_names([audit.conducted_by for audit in audits])

	by_audit = {}
	for row in non_conformances:
		by_audit.setdefault(row.pop("partner_audit"), []).append(row)

	audits.sort(key=_audit_day, reverse=True)
	return [_audit_dict(audit, auditors, by_audit.get(audit.name, [])) for audit in audits]


def get_my_audit_report(audit: str) -> None:
	"""Sends the report file of one of the caller's partner's audits as a download."""
	partner = _my_partner_with_access(frappe.session.user, FULL_ACCESS)
	report = frappe.db.get_value("Partner Audit", {"name": audit, "partner": partner}, "audit_report")
	if not report:
		frappe.throw(_("This audit has no report."), frappe.DoesNotExistError)

	file = frappe.get_doc("File", {"file_url": report})
	frappe.local.response.filename = file.file_name
	frappe.local.response.filecontent = file.get_content()
	frappe.local.response.type = "download"


def _audit_dict(audit: dict, auditors: dict, non_conformances: list) -> dict:
	report = audit.pop("audit_report")
	conducted_by = audit.pop("conducted_by")
	return {
		**audit,
		"auditor": auditors.get(conducted_by),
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
