# Copyright (c) 2026, Isha and Contributors
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase

from connect.partner.doctype.partner_resource.partner_resource import get_file_type

FOLDER = "_Test Pitch decks"


def make_folder() -> str:
	if not frappe.db.exists("Partner Resource Folder", FOLDER):
		frappe.get_doc({"doctype": "Partner Resource Folder", "folder_name": FOLDER}).insert()
	return FOLDER


def make_file(file_name: str, is_private: int = 1) -> str:
	# Unique content: Frappe hands back an existing File that has the same content.
	content = frappe.generate_hash().encode()
	file = frappe.get_doc(
		{"doctype": "File", "file_name": file_name, "content": content, "is_private": is_private}
	).insert()
	return file.file_url


def make_resource(file_url: str, **values) -> "frappe.model.document.Document":
	return frappe.get_doc(
		{
			"doctype": "Partner Resource",
			"title": "ERPNext overview",
			"folder": make_folder(),
			"file": file_url,
			**values,
		}
	).insert()


class IntegrationTestPartnerResource(IntegrationTestCase):
	"""Files for partners: they must be private, and their type comes from the file name."""

	def test_a_public_file_or_an_outside_link_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			make_resource(make_file("public-deck.pptx", is_private=0))

		with self.assertRaises(frappe.ValidationError):
			make_resource("https://example.com/deck.pdf")

	def test_the_file_type_is_set_from_the_file_name(self):
		for file_name, file_type in (
			("/private/files/overview.PPTX", "Slides"),
			("/private/files/brochure.pdf", "PDF"),
			("/private/files/badge.png", "Image"),
			("/private/files/logos.zip", "ZIP"),
			("/private/files/notes.txt", "Other"),
		):
			self.assertEqual(get_file_type(file_name), file_type, file_name)

	def test_saving_sets_the_type_and_attaches_the_file_so_its_download_follows_this_record(self):
		resource = make_resource(make_file("attached-deck.pptx"))
		self.assertEqual(resource.file_type, "Slides")

		file = frappe.get_doc("File", {"file_url": resource.file})
		self.assertEqual(
			(file.attached_to_doctype, file.attached_to_name), ("Partner Resource", resource.name)
		)
