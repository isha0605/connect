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
	"""A file partners download from the Resources page. Frappe sends a private file only to people
	who may read the record it is attached to, so this record's permissions decide who gets it."""

	def validate(self):
		self._check_file_is_private()
		self.file_type = get_file_type(self.file)

	def _check_file_is_private(self):
		# A public file or an outside link can be opened by anyone who has the address.
		if not self.file.startswith("/private/files/"):
			frappe.throw(_("Upload the file as private, so only partners can download it."))


def get_file_type(file_url: str) -> str:
	extension = os.path.splitext(file_url)[1].lower()
	return FILE_TYPE_BY_EXTENSION.get(extension, "Other")
