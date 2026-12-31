# Copyright (c) 2026
# See license.txt

from io import BytesIO
from unittest.mock import patch
from urllib.parse import quote

import frappe
from frappe.core.doctype.file.utils import find_file_by_url
from frappe.tests import IntegrationTestCase
from PIL import Image
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Request

from connect.customer.doctype.customer_project.brief import send_brief
from connect.customer.doctype.customer_project.test_hiring import make_buyer, make_partner, make_partner_admin
from connect.customer.doctype.project_quote.leads import get_lead
from connect.partner.doctype.partner_customer.record_attachments import (
	add_attachment,
	add_link,
	list_attachments,
	open_attachment,
	remove_attachment,
)

PARTNER = "_Test Files Partner"
OTHER_PARTNER = "_Test Files Other Partner"
OWNER = "files.owner@example.test"
TEAMMATE = "files.sales@example.test"
OTHER_OWNER = "files.other@example.test"
BUYER = "files.buyer@example.test"


class TestRecordAttachments(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(frappe.db.rollback)
		patch("connect.notifications.frappe.enqueue").start()
		patch("connect.auth.invitations.send_invitation").start()
		self.addCleanup(patch.stopall)
		for partner, owner in ((PARTNER, OWNER), (OTHER_PARTNER, OTHER_OWNER)):
			make_partner(partner)
			make_partner_admin(partner, owner)
		make_partner_admin(PARTNER, TEAMMATE, "Sales")
		make_buyer(BUYER, "Files Buyer Co")
		self.lead = self.make_lead()

	def make_lead(self):
		project = frappe.get_doc(
			{"doctype": "Customer Project", "project_name": "Files", "status": "Shared", "user": BUYER}
		).insert(ignore_permissions=True)
		project.db_set("user", BUYER)
		customer = frappe.db.get_value("Customer Team Member", {"user": BUYER}, "customer")
		send_brief(project, customer, PARTNER)
		return frappe.db.get_value("Project Quote", {"customer_project": project.name}, "lead")

	def notes(self):
		return frappe.get_all(
			"Comment",
			filters={"reference_name": self.lead, "comment_type": "Attachment"},
			pluck="content",
			order_by="creation asc",
		)

	def add(self, filename="scope.txt", content=b"Scope of work"):
		builder = EnvironBuilder(method="POST", data={"file": (BytesIO(content), filename)})
		with patch.object(frappe.local, "request", Request(builder.get_environ()), create=True):
			return add_attachment("lead", self.lead)

	def open_file(self, file):
		request = Request(EnvironBuilder().get_environ())
		with patch.object(frappe.local, "request", request, create=True):
			response = open_attachment("lead", self.lead, file)
		response.direct_passthrough = False
		return response.get_data(), response.headers["Content-Disposition"]

	def test_a_teammate_can_list_open_and_delete_a_file(self):
		frappe.set_user(OWNER)
		file = self.add()[0]

		frappe.set_user(TEAMMATE)
		self.assertEqual([row["name"] for row in list_attachments("lead", self.lead)], ["scope.txt"])
		content, disposition = self.open_file(file["id"])
		self.assertEqual(content, b"Scope of work")
		self.assertTrue(disposition.startswith("attachment"))
		self.assertEqual(remove_attachment("lead", self.lead, file["id"]), [])

	def test_the_customer_and_other_partners_are_refused(self):
		frappe.set_user(OWNER)
		file = self.add()[0]

		for user in (BUYER, OTHER_OWNER):
			frappe.set_user(user)
			for action in (
				lambda: list_attachments("lead", self.lead),
				lambda: open_attachment("lead", self.lead, file["id"]),
				lambda: remove_attachment("lead", self.lead, file["id"]),
				lambda: self.add(),
			):
				self.assertRaises((frappe.PermissionError, frappe.DoesNotExistError), action)

	def test_a_file_from_elsewhere_cannot_be_reached_through_a_lead(self):
		other = frappe.get_doc(
			{"doctype": "File", "file_name": "elsewhere.txt", "content": b"Private", "is_private": 1}
		).insert(ignore_permissions=True)

		frappe.set_user(OWNER)
		self.assertRaises(frappe.DoesNotExistError, open_attachment, "lead", self.lead, other.name)
		self.assertRaises(frappe.DoesNotExistError, remove_attachment, "lead", self.lead, other.name)

	def test_a_long_name_is_shortened_and_keeps_its_extension(self):
		frappe.set_user(OWNER)
		name = self.add(filename="a" * 200 + ".txt")[0]["name"]

		self.assertEqual((len(name), name[-4:]), (134, ".txt"))

	def test_a_damaged_pdf_says_why_it_was_refused(self):
		frappe.set_user(OWNER)

		with self.assertRaisesRegex(frappe.ValidationError, "damaged"):
			self.add(filename="broken.pdf", content=b"%PDF-1.4 not really")

	def test_attaching_and_deleting_show_in_the_leads_activity(self):
		frappe.set_user(OWNER)
		remove_attachment("lead", self.lead, self.add()[0]["id"])

		texts = [
			entry["text"] for entry in get_lead(self.lead)["lead"]["activity"] if entry["kind"] == "file"
		]
		self.assertCountEqual(texts, ["attached scope.txt", "deleted scope.txt"])

	def test_activity_links_a_file_only_while_it_is_attached(self):
		frappe.set_user(OWNER)
		file = self.add()[0]["id"]

		def entries():
			return [entry for entry in get_lead(self.lead)["lead"]["activity"] if entry["kind"] == "file"]

		self.assertEqual(entries()[0]["file"], {"id": file, "name": "scope.txt", "link": None})
		remove_attachment("lead", self.lead, file)
		self.assertEqual([entry.get("file") for entry in entries()], [None, None])

	def test_a_web_link_can_be_attached_and_nothing_else_as_one(self):
		frappe.set_user(OWNER)
		row = add_link("lead", self.lead, "https://example.com/docs/scope.pdf")[0]

		self.assertEqual(
			(row["name"], row["link"]), ("example.com · scope.pdf", "https://example.com/docs/scope.pdf")
		)
		encoded = "https://example.com/share?q=a%26b&x=1%232"
		self.assertEqual(add_link("lead", self.lead, encoded)[0]["link"], encoded)
		own_file = frappe.utils.get_url("/private/files/other.pdf")
		for url in ("javascript:alert(1)", "/private/files/other.pdf", own_file):
			self.assertRaises(frappe.ValidationError, add_link, "lead", self.lead, url)

		frappe.set_user(BUYER)
		self.assertRaises(frappe.PermissionError, add_link, "lead", self.lead, "https://example.com")

	def test_someone_removed_from_the_team_loses_the_files_they_added(self):
		frappe.set_user(TEAMMATE)
		file = self.add()[0]["id"]
		link = add_link("lead", self.lead, "https://example.com/private")[0]["id"]
		frappe.db.set_value("Connect Partner Member", {"user": TEAMMATE, "partner": PARTNER}, "is_removed", 1)

		for name in (file, link):
			for ptype in ("read", "delete"):
				self.assertFalse(frappe.has_permission("File", ptype, name, user=TEAMMATE))
		for user in (BUYER, OTHER_OWNER):
			self.assertFalse(frappe.has_permission("File", "read", link, user=user))
		self.assertTrue(frappe.has_permission("File", "read", file, user="Administrator"))
		# The /private/files route asks File itself, not the has_permission hooks.
		file_url = frappe.db.get_value("File", file, "file_url")
		frappe.set_user(TEAMMATE)
		self.assertIsNone(find_file_by_url(file_url))

	def test_a_link_can_be_attached_where_public_uploads_are_limited(self):
		frappe.db.set_single_value("System Settings", "only_allow_system_managers_to_upload_public_files", 1)
		self.addCleanup(frappe.clear_cache)
		frappe.set_user(OWNER)

		for _ in range(2):
			rows = add_link("lead", self.lead, "https://example.com/shared")

		self.assertEqual([row["by_name"] for row in rows], [frappe.utils.get_fullname(OWNER)] * 2)
		self.assertEqual(
			remove_attachment("lead", self.lead, rows[0]["id"])[0]["link"], "https://example.com/shared"
		)

	def test_names_keep_their_symbols_and_other_scripts(self):
		frappe.set_user(OWNER)
		file = self.add(filename="P&L <draft> योजना.txt")[0]

		self.assertEqual(file["name"], "P&L (draft) योजना.txt")
		self.assertIn("filename*=UTF-8''", self.open_file(file["id"])[1])
		texts = [
			entry["text"] for entry in get_lead(self.lead)["lead"]["activity"] if entry["kind"] == "file"
		]
		self.assertEqual(texts, ["attached P&L (draft) योजना.txt"])

	def test_an_image_row_gets_a_small_copy(self):
		photo = BytesIO()
		Image.new("RGB", (900, 600), "red").save(photo, "JPEG")
		frappe.set_user(OWNER)
		file = self.add(filename="photo.jpg", content=photo.getvalue())[0]["id"]

		request = Request(EnvironBuilder().get_environ())
		with patch.object(frappe.local, "request", request, create=True):
			response = open_attachment("lead", self.lead, file, thumbnail=1)

		self.assertEqual(Image.open(BytesIO(response.get_data())).size, (80, 80))

	def test_a_name_already_taken_is_kept_as_given(self):
		frappe.set_user(OWNER)
		self.add(filename="taken.txt", content=b"First")
		files = self.add(filename="taken.txt", content=b"Second")

		self.assertEqual([file["name"] for file in files], ["taken.txt", "taken.txt"])
		self.assertEqual(self.open_file(files[0]["id"])[0], b"Second")
		entries = [entry for entry in get_lead(self.lead)["lead"]["activity"] if entry["kind"] == "file"]
		self.assertEqual([entry["text"] for entry in entries], ["attached taken.txt"] * 2)
		self.assertEqual({entry["file"]["id"] for entry in entries}, {file["id"] for file in files})

	def test_files_that_could_run_scripts_are_downloaded_not_shown(self):
		frappe.set_user(OWNER)
		for filename in ("page.html", "drawing.svg"):
			file = self.add(filename=filename, content=b"<svg onload=alert(1)></svg>")[0]["id"]

			self.assertTrue(self.open_file(file)[1].startswith("attachment"), filename)

	def test_an_upper_case_web_address_can_be_attached(self):
		frappe.set_user(OWNER)

		row = add_link("lead", self.lead, "HTTPS://example.com/a")[0]

		self.assertEqual(row["link"], "https://example.com/a")

	def test_an_empty_file_says_why_it_was_refused(self):
		frappe.set_user(OWNER)

		with self.assertRaisesRegex(frappe.ValidationError, "empty"):
			self.add(content=b"")

	def test_a_file_added_on_a_lead_shows_on_the_customers_page(self):
		frappe.set_user(OWNER)
		file = self.add()[0]["id"]

		frappe.set_user("Administrator")
		customer = frappe.db.get_value("Customer Team Member", {"user": BUYER}, "customer")
		record = frappe.db.get_value("Partner Customer", {"partner": PARTNER, "customer": customer})
		if not record:
			record = (
				frappe.get_doc({"doctype": "Partner Customer", "partner": PARTNER, "customer": customer})
				.insert(ignore_permissions=True)
				.name
			)

		# Finance works with customers and not with leads.
		make_partner_admin(PARTNER, "files.finance@example.test", "Finance")
		frappe.set_user("files.finance@example.test")
		self.assertRaises(frappe.PermissionError, list_attachments, "lead", self.lead)
		self.assertEqual([row["id"] for row in list_attachments("customer", record)], [file])

		frappe.set_user(OWNER)
		self.assertEqual([row["id"] for row in list_attachments("customer", record)], [file])
		self.assertEqual(remove_attachment("customer", record, file), [])

	def test_a_long_or_quoted_name_can_be_attached_twice(self):
		frappe.set_user(OWNER)
		for name in ("q" * 136 + ".txt", "é" * 130 + ".txt", "Bob's scope.txt"):
			self.add(name, b"first")
			latest = self.add(name, b"second")[0]
			self.assertTrue(latest["name"].endswith(".txt"))
			# The note opens the file that was just added, not the earlier one of that name.
			address = frappe.db.get_value("File", latest["id"], "file_url")
			self.assertIn(quote(address), self.notes()[-1])

	def test_a_name_with_folders_keeps_only_its_last_part(self):
		frappe.set_user(OWNER)
		self.assertEqual(self.add("../../etc/passwd.txt")[0]["name"], "passwd.txt")

	def test_an_address_without_a_usable_host_is_refused(self):
		frappe.set_user(OWNER)
		for url in ("http://[abc", "https:///nohost", "https://exa mple.com/x"):
			with self.assertRaises(frappe.ValidationError):
				add_link("lead", self.lead, url)

	def test_what_staff_attach_from_the_desk_stays_with_staff(self):
		internal = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": "internal review.txt",
				"content": b"staff only",
				"is_private": 1,
				"attached_to_doctype": "Partner Lead",
				"attached_to_name": self.lead,
			}
		).insert(ignore_permissions=True)

		frappe.set_user(OWNER)
		self.assertEqual(list_attachments("lead", self.lead), [])
		with self.assertRaises(frappe.DoesNotExistError):
			open_attachment("lead", self.lead, internal.name)
		self.assertNotIn("internal review", str(get_lead(self.lead)["lead"]["activity"]))

	def test_an_address_without_a_scheme_and_a_typed_name_are_kept(self):
		frappe.set_user(OWNER)
		row = add_link("lead", self.lead, "www.example.com/plan/view")[0]
		self.assertEqual((row["name"], row["link"]), ("example.com", "https://www.example.com/plan/view"))
		self.assertEqual(
			add_link("lead", self.lead, "example.com/doc", "Scope v1/v2")[0]["name"], "Scope v1-v2"
		)

	def test_only_the_scheme_is_lowered_and_an_email_is_not_a_link(self):
		frappe.set_user(OWNER)
		link = add_link("lead", self.lead, "example.com/AbC?t=10:30")[0]["link"]
		self.assertEqual(link, "https://example.com/AbC?t=10:30")
		with self.assertRaises(frappe.ValidationError):
			add_link("lead", self.lead, "john@example.com")
