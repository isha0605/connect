# Copyright (c) 2026, Isha and contributors
# For license information, please see license.txt

import mimetypes
import os
from urllib.parse import urlsplit

import frappe
from frappe import _
from frappe.utils import get_url, validate_url
from pypdf.errors import PyPdfError
from werkzeug.utils import send_file

from connect.partner.doctype.connect_partner_member.connect_partner_member import CUSTOMER_ACCESS, LEAD_ACCESS
from connect.partner.doctype.partner_customer.customer_records import _user_names, file_records
from connect.permissions import _has_partner_access

# File's own limit; a longer name is refused.
MAX_NAME_LENGTH = 140

# Only types a browser shows without running anything in them. SVG and HTML are downloaded.
INLINE_TYPES = ("application/pdf", "image/gif", "image/jpeg", "image/png", "image/webp")

# Who may reach a record's files, by the DocType they are attached to.
FILE_ACCESS = {"Partner Lead": LEAD_ACCESS, "Partner Customer": CUSTOMER_ACCESS}


def has_file_permission(doc, ptype=None, user=None, debug=False) -> bool:
	"""Frappe lets whoever uploaded a File keep it for good; a teammate who has left must not.
	Deny-only, as has_permission hooks are: every other File passes."""
	levels = FILE_ACCESS.get(doc.attached_to_doctype)
	if not levels or not doc.attached_to_name:
		return True
	partner = frappe.db.get_value(doc.attached_to_doctype, doc.attached_to_name, "partner")
	# A File left behind by a record that is gone is Frappe's own to judge.
	if not partner or _has_partner_access(partner, user, levels):
		return True
	# Staff who can read the record in Desk keep their usual access.
	return frappe.has_permission(doc.attached_to_doctype, "read", doc.attached_to_name, user=user)


def list_attachments(page: str, name: str) -> list[dict]:
	"""The partner team's files on the customer, newest first."""
	files = _files_of(_get_row(page, name))
	names = _user_names({file.modified_by for file in files})
	return [
		{
			"id": file.name,
			"name": file.file_name,
			"size": file.file_size,
			"at": file.creation,
			"by_name": names.get(file.modified_by),
			"is_image": not _is_link(file.file_url) and _is_image(file.file_name),
			"link": file.file_url if _is_link(file.file_url) else None,
		}
		for file in files
	]


def add_attachment(page: str, name: str) -> list[dict]:
	row = _get_row(page, name)
	uploaded = frappe.request.files.get("file") if frappe.request else None
	if not uploaded:
		frappe.throw(_("No file was uploaded."))
	content = uploaded.stream.read()
	if not content:
		frappe.throw(_("This file is empty, so it can't be attached."))

	file = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": _fitted_name(uploaded.filename),
			"content": content,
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
	_give_to_the_team(file)
	return list_attachments(page, name)


def add_link(page: str, name: str, url: str) -> list[dict]:
	row = _get_row(page, name)
	url = (url or "").strip()
	if not validate_url(url, valid_schemes=["http", "https"]):
		frappe.throw(_("Enter a link that starts with http:// or https://."))

	# File takes this site's own file addresses for files on disk.
	if urlsplit(url).netloc == urlsplit(get_url()).netloc and "/files/" in urlsplit(url).path:
		frappe.throw(_("Attach the file itself instead of a link to it."))
	file_name = _link_name(url)
	# Only the partner's team works with these records; _get_row has checked the user is on it.
	file = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": file_name,
			# Private, so it can be attached where public uploads are limited. File refuses a
			# private URL another row holds, and decodes %26 and the like, so the address as typed
			# is written after the insert.
			"file_url": f"{url}#{frappe.generate_hash()}",
			"is_private": 1,
			"attached_to_doctype": row.doctype,
			"attached_to_name": row.name,
		}
	).insert(ignore_permissions=True)
	_give_to_the_team(file, file_url=url)
	return list_attachments(page, name)


def remove_attachment(page: str, name: str, file: str) -> list[dict]:
	doc = _get_file(page, name, file)
	# Any teammate may delete the team's files; _get_file has checked this is one of them.
	frappe.delete_doc("File", doc.name, ignore_permissions=True)
	return list_attachments(page, name)


def open_attachment(page: str, name: str, file: str):
	"""Sends the file itself. The team has no permission on these records, so a private file's
	own URL would only open for whoever uploaded it."""
	doc = _get_file(page, name, file)
	if _is_link(doc.file_url):
		frappe.response.type = "redirect"
		frappe.response.location = doc.file_url
		return None
	mime_type = mimetypes.guess_type(doc.file_name)[0] or "application/octet-stream"
	# Streams from disk and answers range requests, which Safari needs to play video.
	return send_file(
		doc.get_full_path(),
		frappe.request.environ,
		mimetype=mime_type,
		as_attachment=mime_type not in INLINE_TYPES,
		download_name=doc.file_name,
		conditional=True,
	)


def _give_to_the_team(file, **values) -> None:
	"""Frappe's download route lets a File's owner in whatever their team says now, so the uploader
	stops being the owner. `modified_by` still names them."""
	file.db_set({"owner": "Administrator", **values}, update_modified=False)


def _fitted_name(file_name: str) -> str:
	"""The name as File will keep it: short enough, with its extension, and without the angle
	brackets that Frappe's HTML cleaning would otherwise cut out along with the text in them."""
	file_name = file_name.translate(str.maketrans("<>", "()"))
	stem, extension = os.path.splitext(file_name)
	return (stem[: max(MAX_NAME_LENGTH - len(extension), 0)] + extension)[:MAX_NAME_LENGTH]


def _link_name(url: str) -> str:
	"""The site and the last part of the address. File drops slashes from a name."""
	address = urlsplit(url)
	site = address.netloc.removeprefix("www.")
	last = address.path.rstrip("/").rsplit("/", 1)[-1]
	return _fitted_name(f"{site} · {last}" if last else site)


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
	"""The files on every record this partner keeps for the customer, newest first."""
	records = file_records(row.partner, row.customer) or {row.doctype: [row.name]}

	files = []
	for doctype, names in records.items():
		if not names:
			continue
		files += frappe.get_all(
			"File",
			filters={"attached_to_doctype": doctype, "attached_to_name": ["in", names]},
			fields=["name", "file_name", "file_url", "file_size", "modified_by", "creation"],
		)
	return sorted(files, key=lambda file: file.creation, reverse=True)


def _get_file(page: str, name: str, file: str):
	if file not in {row.name for row in _files_of(_get_row(page, name))}:
		frappe.throw(_("File not found."), frappe.DoesNotExistError)
	return frappe.get_doc("File", file)


def _is_link(file_url: str) -> bool:
	return (file_url or "").startswith(("http://", "https://"))


def _is_image(file_name: str) -> bool:
	mime_type = mimetypes.guess_type(file_name)[0]
	return mime_type in INLINE_TYPES and mime_type.startswith("image/")
