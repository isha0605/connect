# Copyright (c) 2026, Isha and Contributors
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase

from connect.customer.doctype.customer_project.test_hiring import make_buyer, make_partner, make_partner_admin
from connect.partner.doctype.partner_resource.resources import folder_resources, resource_folders
from connect.partner.doctype.partner_resource.test_partner_resource import make_file, make_resource

PARTNER = "_Test Resources Page Partner"
OWNER = "resources.page.owner@example.test"
MEMBER = "resources.page.member@example.test"
LEAVER = "resources.page.leaver@example.test"
BUYER = "resources.page.buyer@example.test"
DECKS = "_Test Page Decks"
BROCHURES = "_Test Page Brochures"
DRAFTS_ONLY = "_Test Page Drafts Only"
EMPTY = "_Test Page Empty"
LINKS = "_Test Page Links"
TEST_FOLDERS = (DECKS, BROCHURES, DRAFTS_ONLY, EMPTY)


def make_folder(name: str, sort_order: int) -> str:
	if not frappe.db.exists("Partner Resource Folder", name):
		frappe.get_doc(
			{"doctype": "Partner Resource Folder", "folder_name": name, "sort_order": sort_order}
		).insert()
	return name


class IntegrationTestResourcesPage(IntegrationTestCase):
	"""What the Resources page shows a partner: folders with published files, and each folder's files."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		make_partner(PARTNER)
		make_partner_admin(PARTNER, MEMBER, access="Member")
		for sort_order, folder in enumerate(TEST_FOLDERS):
			make_folder(folder, sort_order=10 - sort_order)

		make_resource(make_file("zeta.pptx"), folder=DECKS, title="Zeta deck", is_published=1, sort_order=2)
		cls.first = make_resource(
			make_file("alpha.pptx"), folder=DECKS, title="Alpha deck", is_published=1, sort_order=1
		)
		make_resource(make_file("hidden.pptx"), folder=DECKS, title="Hidden deck")
		make_resource(make_file("brochure.zip"), folder=BROCHURES, title="Brochure", is_published=1)
		make_resource(make_file("draft.pptx"), folder=DRAFTS_ONLY, title="Draft")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_a_partner_sees_folders_with_published_files_in_sort_order(self):
		frappe.set_user(MEMBER)
		folders = [row for row in resource_folders() if row["name"] in TEST_FOLDERS]

		self.assertEqual([(row["name"], row["file_count"]) for row in folders], [(BROCHURES, 1), (DECKS, 2)])

	def test_a_folder_lists_its_published_files_with_their_download_links(self):
		frappe.set_user(MEMBER)
		folder = folder_resources(DECKS)

		self.assertEqual([row["title"] for row in folder["files"]], ["Alpha deck", "Zeta deck"])
		first = folder["files"][0]
		self.assertEqual((first["file_type"], first["file_url"]), ("Slides", self.first.file))
		self.assertEqual(
			first["file_size_bytes"], frappe.db.get_value("File", {"file_url": self.first.file}, "file_size")
		)

	def test_a_folder_lists_a_link_with_its_address_and_no_file(self):
		make_folder(LINKS, sort_order=0)
		make_resource(None, folder=LINKS, title="Webinar", link="https://example.com/webinar", is_published=1)

		frappe.set_user(MEMBER)
		row = folder_resources(LINKS)["files"][0]
		self.assertEqual(
			(row["file_type"], row["link"], row["file_url"], row["file_size_bytes"]),
			("Link", "https://example.com/webinar", None, None),
		)

	def test_an_unknown_folder_says_it_does_not_exist(self):
		frappe.set_user(MEMBER)
		with self.assertRaises(frappe.DoesNotExistError):
			folder_resources("_Test No Such Folder")

	def test_someone_removed_from_the_team_sees_no_folders(self):
		owner = make_partner_admin(PARTNER, OWNER)
		make_partner_admin(PARTNER, LEAVER, access="Member")
		frappe.get_doc("Connect Partner Member", {"partner": PARTNER, "user": LEAVER}).remove(owner)

		frappe.set_user(LEAVER)
		self.assertEqual(resource_folders(), [])
		with self.assertRaises(frappe.DoesNotExistError):
			folder_resources(DECKS)

	def test_a_customer_cannot_load_the_page(self):
		make_buyer(BUYER, "_Test Resources Page Customer")

		frappe.set_user(BUYER)
		with self.assertRaises(frappe.PermissionError):
			resource_folders()
