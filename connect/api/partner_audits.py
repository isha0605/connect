import frappe

# Whitelisted entry points only: the logic lives in connect/partner/doctype/partner_audit/audits.py.


@frappe.whitelist()
def list_my_audits():
	from connect.partner.doctype.partner_audit.audits import my_audits

	return my_audits()


@frappe.whitelist(methods=["GET"])
def download_audit_report(audit):
	from connect.partner.doctype.partner_audit.audits import get_my_audit_report

	return get_my_audit_report(audit)


@frappe.whitelist(methods=["POST"])
def answer_non_conformance(non_conformance, note, evidence=None):
	from connect.partner.doctype.partner_audit.audits import answer_non_conformance

	return answer_non_conformance(non_conformance, note, evidence)


@frappe.whitelist(methods=["POST"])
def request_audit(proposed_audit_date, mode_of_audit):
	from connect.partner.doctype.partner_audit.audits import request_audit

	return request_audit(proposed_audit_date, mode_of_audit)


@frappe.whitelist(methods=["GET"])
def download_answer_evidence(answer):
	from connect.partner.doctype.partner_audit.audits import get_my_answer_evidence

	return get_my_answer_evidence(answer)
