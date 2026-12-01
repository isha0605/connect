# Copyright (c) 2026, Isha and Contributors
# See license.txt

import os

import frappe
from frappe import _
from frappe.model.document import Document

FILE_TYPE_BY_EXTENSION = {
	".pdf": "PDF",
	".ppt": "Slides",
	".pptx": "Slides",
	".odp": "Slides",
	".key": "Slides",
	".png": "Image",
	".jpg": "Image",
	".jpeg": "Image",
	".svg": "Image",
	".webp": "Image",
	".zip": "ZIP",
}


class PartnerResource(Document):
	"""A file or a link partners open from the Resources page. Frappe sends a private file only to
	people who may read the record it is attached to, so this record's permissions decide who gets it."""

	def validate(self):
		self._check_file_or_link()
		self.file_type = "Link" if self.link else get_file_type(self.file)

	def _check_file_or_link(self):
		if not self.file and not self.link:
			frappe.throw(_("Add a file or a link."))

		if self.file and self.link:
			frappe.throw(_("Add a file or a link, not both."))

		# A public file, or an outside address in the file field, opens for anyone who has it.
		if self.file and not self.file.startswith("/private/files/"):
			frappe.throw(_("Upload the file as private, so only partners can download it."))

		if self.link and not self.link.startswith("https://"):
			frappe.throw(_("Add a link that starts with https://."))


def get_file_type(file_url: str) -> str:
	extension = os.path.splitext(file_url)[1].lower()
	return FILE_TYPE_BY_EXTENSION.get(extension, "Other")
