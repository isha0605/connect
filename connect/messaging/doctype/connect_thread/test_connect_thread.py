# Copyright (c) 2026, Isha and Contributors
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase

from connect.customer.doctype.customer_project.test_hiring import make_buyer, make_partner, make_partner_admin

PARTNER = "_Test Close Partner"
CUSTOMER = "_Test Close Customer"
PARTNER_OWNER = "close.partner.owner@example.test"
CUSTOMER_OWNER = "close.customer.owner@example.test"
CUSTOMER_MEMBER = "close.customer.member@example.test"


class TestCloseAndReopenThread(IntegrationTestCase):
	"""An admin of either side closes and reopens the chat; other members cannot."""

	def setUp(self):
		self.addCleanup(frappe.db.rollback)
		make_partner(PARTNER)
		make_partner_admin(PARTNER, PARTNER_OWNER)
		make_buyer(CUSTOMER_OWNER, CUSTOMER)
		frappe.db.set_value("Customer Team Member", {"user": CUSTOMER_OWNER}, "access", "Owner")
		make_buyer(CUSTOMER_MEMBER, CUSTOMER)
		frappe.db.set_value("Customer Team Member", {"user": CUSTOMER_MEMBER}, "access", "Member")
		self.thread = frappe.get_doc(
			{"doctype": "Connect Thread", "customer": CUSTOMER, "partner": PARTNER}
		).insert(ignore_permissions=True)

	def test_a_partner_admin_closes_the_chat(self):
		self.thread.close(PARTNER_OWNER)

		self.assertEqual(self.thread.status, "Closed")
		self.assertEqual(self.thread.closed_by, PARTNER_OWNER)

	def test_a_customer_admin_closes_and_reopens_the_chat(self):
		frappe.set_user(CUSTOMER_OWNER)
		self.addCleanup(frappe.set_user, "Administrator")
		self.thread.close(CUSTOMER_OWNER)
		self.thread.reopen(CUSTOMER_OWNER)

		self.assertEqual(self.thread.status, "Open")
		self.assertIsNone(self.thread.closed_by)
		self.assertIsNone(self.thread.closed_on)

	def test_a_customer_member_cannot_close_the_chat(self):
		with self.assertRaises(frappe.PermissionError):
			self.thread.close(CUSTOMER_MEMBER)

	def test_an_admin_of_another_customer_cannot_close_the_chat(self):
		make_buyer("close.other.owner@example.test", "_Test Close Other Customer")
		frappe.db.set_value("Customer Team Member", {"user": "close.other.owner@example.test"}, "access", "Owner")

		with self.assertRaises(frappe.PermissionError):
			self.thread.close("close.other.owner@example.test")

	def test_an_open_chat_cannot_be_reopened(self):
		with self.assertRaises(frappe.ValidationError):
			self.thread.reopen(PARTNER_OWNER)
