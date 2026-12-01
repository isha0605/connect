# Copyright (c) 2026, Isha and Contributors
# See license.txt

import frappe
from frappe.core.doctype.file.utils import find_file_by_url
from frappe.tests import IntegrationTestCase

from connect.customer.doctype.customer_project.test_hiring import make_buyer, make_partner, make_partner_admin
from connect.partner.doctype.partner_resource.partner_resource import get_file_type
from connect.roles import PARTNER_GUEST_ROLE, PARTNER_ROLE

FOLDER = "_Test Pitch decks"
PARTNER = "_Test Resources Partner"
OWNER = "resources.owner@example.test"
MEMBER = "resources.member@example.test"
BUYER = "resources.buyer@example.test"
CHAT_GUEST = "resources.chat.guest@example.test"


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

	def test_a_link_takes_the_place_of_a_file(self):
		resource = make_resource(None, link="https://example.com/webinar")
		self.assertEqual(resource.file_type, "Link")

	def test_a_resource_needs_exactly_one_https_file_or_link(self):
		for file_url, link in (
			(None, None),
			(make_file("both-deck.pptx"), "https://example.com/webinar"),
			(None, "http://example.com/webinar"),
		):
			with self.assertRaises(frappe.ValidationError, msg=(file_url, link)):
				make_resource(file_url, link=link)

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


class IntegrationTestPartnerResourceAccess(IntegrationTestCase):
	"""Everyone on a partner's team reads and downloads published files; nobody else does."""

	def setUp(self):
		make_partner(PARTNER)
		make_partner_admin(PARTNER, OWNER)
		make_partner_admin(PARTNER, MEMBER, access="Member")
		self.published = make_resource(make_file("published-deck.pptx"), is_published=1)
		self.draft = make_resource(make_file("draft-deck.pptx"))

	def tearDown(self):
		frappe.set_user("Administrator")

	def assert_access(self, user, resource, expected):
		self.assertEqual(frappe.has_permission("Partner Resource", "read", resource, user=user), expected)

		names = frappe.get_list("Partner Resource", pluck="name", user=user)
		self.assertEqual(resource.name in names, expected)

		# The same check Frappe runs when someone opens the private file's link.
		frappe.set_user(user)
		self.assertEqual(bool(find_file_by_url(resource.file)), expected)
		frappe.set_user("Administrator")

	def test_any_team_member_reads_and_downloads_a_published_file(self):
		for user in (OWNER, MEMBER):
			self.assert_access(user, self.published, True)
			self.assertTrue(frappe.has_permission("Partner Resource Folder", "read", FOLDER, user=user))

	def test_a_draft_stays_hidden_from_partners(self):
		self.assert_access(MEMBER, self.draft, False)

	def test_someone_removed_from_the_team_loses_access_though_they_keep_the_role(self):
		member = frappe.get_doc("Connect Partner Member", {"partner": PARTNER, "user": MEMBER})
		member.remove(OWNER)

		self.assertIn(PARTNER_ROLE, frappe.get_roles(MEMBER))
		self.assert_access(MEMBER, self.published, False)
		self.assertFalse(frappe.has_permission("Partner Resource Folder", "read", FOLDER, user=MEMBER))

	def test_customers_chat_guests_and_guests_get_nothing(self):
		make_buyer(BUYER, "_Test Resources Customer")
		if not frappe.db.exists("User", CHAT_GUEST):
			frappe.get_doc({"doctype": "User", "email": CHAT_GUEST, "first_name": "Guest"}).insert()
		frappe.get_doc("User", CHAT_GUEST).add_roles(PARTNER_GUEST_ROLE)

		for user in (BUYER, CHAT_GUEST, "Guest"):
			self.assertFalse(frappe.has_permission("Partner Resource", "read", self.published, user=user))
			self.assertFalse(frappe.has_permission("Partner Resource Folder", "read", FOLDER, user=user))

	def test_partners_cannot_add_or_change_files(self):
		for ptype in ("create", "write", "delete"):
			self.assertFalse(frappe.has_permission("Partner Resource", ptype, self.published, user=OWNER))
