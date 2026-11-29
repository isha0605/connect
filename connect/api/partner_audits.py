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
