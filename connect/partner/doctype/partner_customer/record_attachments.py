# Copyright (c) 2026, Isha and contributors
# For license information, please see license.txt

import mimetypes
import os
import re
from io import BytesIO
from urllib.parse import quote, urlsplit

import frappe
from frappe import _
from frappe.utils import escape_html, get_url, validate_url
from PIL import Image, ImageOps, UnidentifiedImageError
from pypdf.errors import PyPdfError
from werkzeug.utils import send_file
from werkzeug.wrappers import Response

from connect.partner.doctype.partner_customer.customer_records import (
	TEAM_FILE,
	_user_names,
	file_records,
)

# File allows 140 characters and a disk 255 bytes, and File adds six to a name already taken.
MAX_NAME_LENGTH = 134
MAX_NAME_BYTES = 249

# A larger image is sent as it is: decoding it here could take hundreds of megabytes.
MAX_THUMBNAIL_PIXELS = 30_000_000

# Only types a browser shows without running anything in them. SVG and HTML are downloaded.
INLINE_TYPES = ("application/pdf", "image/gif", "image/jpeg", "image/png", "image/webp")

# Twice the size a row shows it at, for sharp screens.
THUMBNAIL_SIZE = (80, 80)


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

	file_name = _fitted_name(uploaded.filename)
	file = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": file_name,
			"content": content,
			"is_private": 1,
			"attached_to_doctype": row.doctype,
			"attached_to_name": row.name,
			"attached_to_field": TEAM_FILE,
		}
	)
	_hold_note(file)
	try:
		# Only the partner's team works with these records; _get_row has checked the user is on it.
		file.insert(ignore_permissions=True)
	except PyPdfError:
		frappe.throw(_("This PDF is damaged, so it can't be attached."))
	# File renames an upload whose name is taken on disk, by another partner's file even.
	address = file.file_url
	_give_to_the_team(file, file_name=file_name)
	_note_attached(file, quote(address))
	return list_attachments(page, name)


def add_link(page: str, name: str, url: str, title: str = "") -> list[dict]:
	row = _get_row(page, name)
	# File only knows a web address by a lower-case "http".
	# Only the scheme: the rest of an address can be case-sensitive.
	url = re.sub(r"^https?(?=:)", lambda scheme: scheme[0].lower(), (url or "").strip(), flags=re.IGNORECASE)
	url = _with_scheme(url)
	if not _is_web_address(url):
		frappe.throw(_("Enter a web address, like example.com."))

	# File takes this site's own file addresses for files on disk.
	if urlsplit(url).netloc == urlsplit(get_url()).netloc and "/files/" in urlsplit(url).path:
		frappe.throw(_("Attach the file itself instead of a link to it."))
	# File drops slashes from a name, and a typed one keeps both sides of its own.
	title = (title or "").strip().replace("/", "-").replace("\\", "-")
	file_name = _fitted_name(title) if title else _link_name(url)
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
			"attached_to_field": TEAM_FILE,
		}
	)
	_hold_note(file)
	file.insert(ignore_permissions=True)
	_give_to_the_team(file, file_url=url)
	_note_attached(file, url)
	return list_attachments(page, name)


def remove_attachment(page: str, name: str, file: str) -> list[dict]:
	doc = _get_file(page, name, file)
	# Any teammate may delete the team's files; _get_file has checked this is one of them.
	frappe.delete_doc("File", doc.name, ignore_permissions=True)
	return list_attachments(page, name)


def open_attachment(page: str, name: str, file: str, thumbnail: int = 0):
	"""Sends the file itself. The team has no permission on these records, so a private file's
	own URL would only open for whoever uploaded it."""
	doc = _get_file(page, name, file)
	if _is_link(doc.file_url):
		frappe.response.type = "redirect"
		frappe.response.location = doc.file_url
		return None
	if thumbnail and _is_image(doc.file_name) and (small := _thumbnail(doc)):
		return small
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


def _thumbnail(doc) -> Response | None:
	"""The image scaled down for its row, so a list doesn't download every photo in full.
	None for one that can't be read as an image; it is then sent as it is."""
	try:
		with Image.open(doc.get_full_path()) as original:
			# A large JPEG is decoded already scaled down.
			original.draft("RGB", THUMBNAIL_SIZE)
			if original.width * original.height > MAX_THUMBNAIL_PIXELS:
				return None
			# A phone photo says which way up it is in its EXIF data, which a resize drops.
			image = ImageOps.fit(ImageOps.exif_transpose(original), THUMBNAIL_SIZE)
			content = BytesIO()
			image.convert("RGBA").save(content, "WEBP")
	except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
		return None
	return Response(content.getvalue(), mimetype="image/webp")


def _hold_note(file) -> None:
	"""File notes the name and address it is inserted with, neither of which is final here, so
	_note_attached writes the Activity note instead."""
	file.create_attachment_record = lambda: None


def _note_attached(file, address: str) -> None:
	link = (
		f"<a href='{escape_html(address)}' target='_blank' data-fieldname='{TEAM_FILE}' data-file='{file.name}'>"
		f"{escape_html(file.file_name)}</a>"
	)
	frappe.get_doc(file.attached_to_doctype, file.attached_to_name).add_comment("Attachment", link)


def _give_to_the_team(file, **values) -> None:
	"""Frappe's download route lets a File's owner in whatever their team says now, so the uploader
	stops being the owner. `modified_by` still names them."""
	file.db_set({"owner": "Administrator", **values}, update_modified=False)


def _fitted_name(file_name: str) -> str:
	"""The name as File will keep it: without folders, short enough, with its extension, and
	without the angle brackets that Frappe's HTML cleaning would cut out with the text in them."""
	file_name = os.path.basename(file_name.replace("\\", "/")).translate(str.maketrans("<>", "()"))
	stem, extension = os.path.splitext(file_name)
	while len(stem + extension) > MAX_NAME_LENGTH or len((stem + extension).encode()) > MAX_NAME_BYTES:
		if stem:
			stem = stem[:-1]
		else:
			extension = extension[:-1]
	return stem + extension


def _with_scheme(url: str) -> str:
	"""An address typed without "https://", such as www.example.com, is a web address."""
	host = url.split("/")[0]
	# An "@" there makes it an email address, not a site.
	if re.match(r"[a-z][a-z0-9+.-]*:", url, re.IGNORECASE) or "." not in host or "@" in host:
		return url
	return f"https://{url}"


def _is_web_address(url: str) -> bool:
	try:
		host = urlsplit(url).hostname
	except ValueError:
		return False
	if not host or any(character.isspace() for character in url):
		return False
	return bool(validate_url(url, valid_schemes=["http", "https"]))


def _link_name(url: str) -> str:
	"""The site and the last part of the address. File drops slashes from a name."""
	address = urlsplit(url)
	site = address.netloc.removeprefix("www.")
	last = address.path.rstrip("/").rsplit("/", 1)[-1]
	# Every shared document ends like this, which tells none apart.
	if last in ("edit", "view"):
		last = ""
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


def _files_of(row, **filters) -> list:
	"""The team's files on every record this partner keeps for the customer, newest first.
	Not what staff attach from the Desk."""
	files = []
	for doctype, names in file_records(row.partner, row.customer).items():
		if not names:
			continue
		files += frappe.get_all(
			"File",
			filters={
				"attached_to_doctype": doctype,
				"attached_to_name": ["in", names],
				"attached_to_field": TEAM_FILE,
				**filters,
			},
			fields=["name", "file_name", "file_url", "file_size", "modified_by", "creation"],
		)
	return sorted(files, key=lambda file: file.creation, reverse=True)


def _get_file(page: str, name: str, file: str):
	if not _files_of(_get_row(page, name), name=file):
		frappe.throw(_("File not found."), frappe.DoesNotExistError)
	return frappe.get_doc("File", file)


def _is_link(file_url: str) -> bool:
	return (file_url or "").startswith(("http://", "https://"))


def _is_image(file_name: str) -> bool:
	mime_type = mimetypes.guess_type(file_name)[0]
	return mime_type in INLINE_TYPES and mime_type.startswith("image/")
