# Copyright (c) 2026, Isha and contributors
# For license information, please see license.txt

import mimetypes
import os

import frappe
from frappe import _
from pypdf.errors import PyPdfError

from connect.partner.doctype.partner_customer.customer_records import _user_names

# File's own limit; a longer name is refused.
MAX_NAME_LENGTH = 140

# Only types a browser shows without running anything in them. SVG and HTML are downloaded.
INLINE_TYPES = ("application/pdf", "image/gif", "image/jpeg", "image/png", "image/webp")


def list_attachments(page: str, name: str) -> list[dict]:
	"""The partner team's files on the customer, newest first."""
	files = _files_of(_get_row(page, name))
	names = _user_names({file.owner for file in files})
	return [
		{
			"id": file.name,
			"name": file.file_name,
			"size": file.file_size,
			"at": file.creation,
			"by_name": names.get(file.owner),
			"is_image": _is_image(file.file_name),
		}
		for file in files
	]


def add_attachment(page: str, name: str) -> list[dict]:
	row = _get_row(page, name)
	uploaded = frappe.request.files.get("file") if frappe.request else None
	if not uploaded:
		frappe.throw(_("No file was uploaded."))

	file = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": _fitted_name(uploaded.filename),
			"content": uploaded.stream.read(),
			"is_private": 1,
			"attached_to_doctype": row.doctype,
			"attached_to_name": row.name,
		}
	)
	try:
		# Only the partner's team works with these records; _get_row has checked the user is on it.
		file.insert(ignore_permissions=True)
	except PyPdfError:
		frappe.throw(_("This PDF is damaged, so it can't be attached."))
	return list_attachments(page, name)


def remove_attachment(page: str, name: str, file: str) -> list[dict]:
	doc = _get_file(page, name, file)
	# Any teammate may delete the team's files; _get_file has checked this is one of them.
	frappe.delete_doc("File", doc.name, ignore_permissions=True)
	return list_attachments(page, name)


def open_attachment(page: str, name: str, file: str) -> None:
	"""Sends the file itself. The team has no permission on these records, so a private file's
	own URL would only open for whoever uploaded it."""
	doc = _get_file(page, name, file)
	mime_type = mimetypes.guess_type(doc.file_name)[0]
	with open(doc.get_full_path(), "rb") as content:
		frappe.response.filecontent = content.read()
	frappe.response.filename = doc.file_name
	frappe.response.content_type = mime_type
	frappe.response.display_content_as = "inline" if mime_type in INLINE_TYPES else "attachment"
	frappe.response.type = "download"


def _fitted_name(file_name: str) -> str:
	"""The name shortened to what File takes, keeping the extension."""
	stem, extension = os.path.splitext(file_name)
	return stem[: MAX_NAME_LENGTH - len(extension)] + extension


def _get_row(page: str, name: str):
	"""The lead or customer, checked as its own page checks it."""
	# leads.py and customers.py both import from this folder, so they are imported here.
	if page == "lead":
		from connect.customer.doctype.project_quote.leads import _get_lead_row

		return _get_lead_row(name).update({"doctype": "Partner Lead"})
	if page == "customer":
		from connect.partner.doctype.partner_customer.customers import _get_customer_row

		return _get_customer_row(name).update({"doctype": "Partner Customer"})
	frappe.throw(_("Record not found."), frappe.DoesNotExistError)


def _files_of(row) -> list:
	"""Like notes and follow-ups, files belong to the customer: the ones added on their lead show
	on their customer page, and the other way round."""
	records = {row.doctype: [row.name]}
	if row.customer:
		scope = {"partner": row.partner, "customer": row.customer}
		for doctype in ("Partner Lead", "Partner Customer"):
			records[doctype] = frappe.get_all(doctype, filters=scope, pluck="name")

	files = []
	for doctype, names in records.items():
		if not names:
			continue
		files += frappe.get_all(
			"File",
			filters={"attached_to_doctype": doctype, "attached_to_name": ["in", names]},
			fields=["name", "file_name", "file_size", "owner", "creation"],
		)
	return sorted(files, key=lambda file: file.creation, reverse=True)


def _get_file(page: str, name: str, file: str):
	if file not in {row.name for row in _files_of(_get_row(page, name))}:
		frappe.throw(_("File not found."), frappe.DoesNotExistError)
	return frappe.get_doc("File", file)


def _is_image(file_name: str) -> bool:
	mime_type = mimetypes.guess_type(file_name)[0]
	return mime_type in INLINE_TYPES and mime_type.startswith("image/")
