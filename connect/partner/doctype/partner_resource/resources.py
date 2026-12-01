# Copyright (c) 2026, Isha and contributors
# For license information, please see license.txt

from collections import Counter

import frappe
from frappe import _

FILE_FIELDS = ["name", "title", "file_type", "file", "link"]


def resource_folders() -> list[dict]:
	"""The Resources page: the folders that hold a file the caller can see, in sort order, each with
	its number of files. Partners see published files only (see connect.permissions)."""
	file_count = Counter(frappe.get_list("Partner Resource", pluck="folder"))
	folders = frappe.get_list(
		"Partner Resource Folder",
		fields=["name", "description"],
		order_by="sort_order asc, folder_name asc",
	)
	return [
		{**folder, "file_count": file_count[folder.name]} for folder in folders if file_count[folder.name]
	]


def folder_resources(folder: str) -> dict:
	"""One folder on the Resources page: its files and links in sort order, with the private link
	that downloads each file."""
	found = frappe.get_list(
		"Partner Resource Folder", filters={"name": folder}, fields=["name", "description"]
	)
	if not found:
		frappe.throw(_("This folder doesn't exist."), frappe.DoesNotExistError)

	files = frappe.get_list(
		"Partner Resource",
		filters={"folder": folder},
		fields=FILE_FIELDS,
		order_by="sort_order asc, title asc",
	)
	sizes = _file_sizes([row.file for row in files if row.file])
	return {
		**found[0],
		"files": [
			{
				"name": row.name,
				"title": row.title,
				"file_type": row.file_type,
				"file_url": row.file,
				"file_size_bytes": sizes.get(row.file),
				"link": row.link,
			}
			for row in files
		],
	}


def _file_sizes(file_urls: list[str]) -> dict[str, int]:
	if not file_urls:
		return {}

	# Partners can't list File records. These links come from resources the caller may read, and
	# the read is limited to the copies attached to Partner Resources.
	rows = frappe.get_all(
		"File",
		filters={"file_url": ["in", file_urls], "attached_to_doctype": "Partner Resource"},
		fields=["file_url", "file_size"],
	)
	return {row.file_url: row.file_size for row in rows}
