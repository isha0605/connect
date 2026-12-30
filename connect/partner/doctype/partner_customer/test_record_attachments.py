# Copyright (c) 2026
# See license.txt

from io import BytesIO
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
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

	def add(self, filename="scope.txt", content=b"Scope of work"):
		builder = EnvironBuilder(method="POST", data={"file": (BytesIO(content), filename)})
		with patch.object(frappe.local, "request", Request(builder.get_environ()), create=True):
			return add_attachment("lead", self.lead)

	def test_a_teammate_can_list_open_and_delete_a_file(self):
		frappe.set_user(OWNER)
		file = self.add()[0]

		frappe.set_user(TEAMMATE)
		self.assertEqual([row["name"] for row in list_attachments("lead", self.lead)], ["scope.txt"])
		open_attachment("lead", self.lead, file["id"])
		self.assertEqual(frappe.response.filecontent, b"Scope of work")
		self.assertEqual(frappe.response.display_content_as, "attachment")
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

		self.assertEqual((len(name), name[-4:]), (140, ".txt"))

	def test_a_damaged_pdf_says_why_it_was_refused(self):
		frappe.set_user(OWNER)

		with self.assertRaisesRegex(frappe.ValidationError, "damaged"):
			self.add(filename="broken.pdf", content=b"%PDF-1.4 not really")

	def test_attaching_and_deleting_show_in_the_leads_activity(self):
		frappe.set_user(OWNER)
		remove_attachment("lead", self.lead, self.add()[0]["id"])

		texts = [entry["text"] for entry in get_lead(self.lead)["lead"]["activity"] if entry["kind"] == "file"]
		self.assertCountEqual(texts, ["attached scope.txt", "deleted scope.txt"])

	def test_a_web_link_can_be_attached_and_nothing_else_as_one(self):
		frappe.set_user(OWNER)
		row = add_link("lead", self.lead, "https://example.com/docs/scope.pdf")[0]

		self.assertEqual((row["name"], row["link"]), ("scope.pdf", "https://example.com/docs/scope.pdf"))
		for url in ("javascript:alert(1)", "/private/files/other.pdf"):
			self.assertRaises(frappe.ValidationError, add_link, "lead", self.lead, url)

		frappe.set_user(BUYER)
		self.assertRaises(frappe.PermissionError, add_link, "lead", self.lead, "https://example.com")
