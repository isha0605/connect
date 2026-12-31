import frappe

from connect.partner.doctype.partner_customer import record_attachments


@frappe.whitelist()
def list_attachments(page: str, name: str):
	return record_attachments.list_attachments(page, name)


@frappe.whitelist(methods=["POST"])
def add_attachment(page: str, name: str):
	return record_attachments.add_attachment(page, name)


@frappe.whitelist(methods=["POST"])
def add_link(page: str, name: str, url: str, title: str = ""):
	return record_attachments.add_link(page, name, url, title)


@frappe.whitelist(methods=["POST"])
def remove_attachment(page: str, name: str, file: str):
	return record_attachments.remove_attachment(page, name, file)


@frappe.whitelist()
def open_attachment(page: str, name: str, file: str, thumbnail: int = 0):
	return record_attachments.open_attachment(page, name, file, thumbnail)
