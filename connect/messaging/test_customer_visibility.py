# Copyright (c) 2026
# See license.txt

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from connect.api.messages import get_pinned_messages
from connect.api.threads import get_my_threads, get_thread_member_profiles, get_thread_members, get_thread_messages
from connect.customer.doctype.customer_project.brief import send_brief
from connect.customer.doctype.customer_project.test_hiring import make_buyer, make_partner, make_partner_admin
from connect.customer.doctype.project_quote.leads import get_lead

PARTNER = "_Test Identity Partner"
OWNER = "identity.owner@example.test"
BUYER = "identity.buyer@example.test"
COMPANY = "Identity Buyer Co"


class TestCustomerVisibility(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.addCleanup(frappe.set_user, "Administrator")
		# Each test changes the shared thread; start every test afresh.
		self.addCleanup(frappe.db.rollback)
		# The new-requirement email job runs at once in tests and commits; these tests check data, not mail.
		patch("connect.notifications.frappe.enqueue").start()
		self.addCleanup(patch.stopall)
		make_partner(PARTNER)
		make_partner_admin(PARTNER, OWNER)
		make_buyer(BUYER, COMPANY)

		project = frappe.get_doc(
			{"doctype": "Customer Project", "project_name": "Stock and expiry", "status": "Shared", "user": BUYER}
		).insert(ignore_permissions=True)
		project.db_set("user", BUYER)
		self.thread = send_brief(project, COMPANY, PARTNER)
		self.lead = frappe.db.get_value("Project Quote", {"customer_project": project.name}, "lead")
		self.message = frappe.get_doc(
			{"doctype": "Connect Message", "thread": self.thread, "sender": BUYER, "content": "We use Tally today"}
		).insert(ignore_permissions=True)

	def as_user(self, user):
		frappe.set_user(user)

	def my_thread(self):
		return next(t for t in get_my_threads() if t["name"] == self.thread)

	def test_a_brief_reaches_the_partner_with_the_customers_company(self):
		self.as_user(OWNER)
		thread = self.my_thread()
		self.assertEqual(thread["customer_name"], COMPANY)
		self.assertEqual(thread["last_message_sender"], BUYER)

		messages = get_thread_messages(self.thread)
		self.assertIn(BUYER, {m.sender for m in messages})
		card = next(m for m in messages if m.message_type == "Requirement")
		self.assertIn("company_name", frappe.parse_json(card.content))

		self.assertIn(BUYER, [m["user"] for m in get_thread_members(self.thread)])
		self.assertIn(BUYER, [p["name"] for p in get_thread_member_profiles(self.thread)])
		lead = get_lead(self.lead)["lead"]
		self.assertEqual(lead["company"], COMPANY)
		self.assertEqual(lead["contact"]["email"], BUYER)

	def test_the_partner_reads_the_customer_through_generic_reads(self):
		self.as_user(OWNER)
		self.assertIn(BUYER, frappe.get_list("Connect Message", filters={"thread": self.thread}, pluck="sender"))
		self.assertTrue(frappe.has_permission("Connect Message", "read", doc=self.message.name))
		self.assertIn(BUYER, frappe.get_list("Connect Thread Member", filters={"thread": self.thread}, pluck="user"))

	def test_pins_name_who_pinned(self):
		self.message.db_set({"is_pinned": 1, "pinned_by": BUYER})
		self.as_user(OWNER)
		self.assertEqual(get_pinned_messages(self.thread)[0].pinned_by, BUYER)

	def test_the_customer_sees_the_partner_logo_icon(self):
		frappe.db.set_value("Partner", PARTNER, "logo", "/files/wordmark.png")
		self.as_user(BUYER)
		self.assertEqual(self.my_thread()["partner_logo"], "/files/wordmark.png")

		frappe.db.set_value("Partner", PARTNER, "logo_icon", "/files/icon.png")
		self.assertEqual(self.my_thread()["partner_logo"], "/files/icon.png")
