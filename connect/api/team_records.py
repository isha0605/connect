import frappe

# Whitelisted entry points only: the logic lives in connect/partner/doctype/partner_customer/team_records.py.
from connect.partner.doctype.partner_customer import team_records


@frappe.whitelist(methods=["POST"])
def update_note(page: str, name: str, note: str, title: str, content: str = ""):
	return team_records.update_note(page, name, note, title, content)


@frappe.whitelist(methods=["POST"])
def pin_note(page: str, name: str, note: str, pinned: int):
	return team_records.pin_note(page, name, note, pinned)


@frappe.whitelist(methods=["POST"])
def delete_note(page: str, name: str, note: str):
	return team_records.delete_note(page, name, note)


@frappe.whitelist(methods=["POST"])
def update_follow_up(page: str, name: str, follow_up: str, values: str):
	return team_records.update_follow_up(page, name, follow_up, values)


@frappe.whitelist(methods=["POST"])
def delete_follow_up(page: str, name: str, follow_up: str):
	return team_records.delete_follow_up(page, name, follow_up)
