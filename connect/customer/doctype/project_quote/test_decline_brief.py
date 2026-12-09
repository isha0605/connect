# Copyright (c) 2026, Isha and contributors
# See license.txt

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from connect.api.projects import decline_brief, list_quotes, quotable_briefs, send_quote
from connect.customer.doctype.customer_project.brief import send_brief
from connect.customer.doctype.customer_project.project_notifications import send_partner_declined_email
from connect.customer.doctype.customer_project.test_hiring import make_buyer, make_partner, make_partner_admin, sent_email
from connect.customer.doctype.project_quote.leads import get_lead
from connect.customer.doctype.project_quote.test_leads import make_member

PARTNER = "_Test Decline Partner"
OTHER_PARTNER = "_Test Decline Other Partner"
OWNER = "decline.owner@example.test"
SALES = "decline.sales@example.test"
FINANCE = "decline.finance@example.test"
OTHER_OWNER = "decline.other.owner@example.test"
BUYER = "decline.buyer@example.test"


class IntegrationTestDeclineBrief(IntegrationTestCase):
	"""A partner's owners and sales say "Not interested" to a brief before they quote on it."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(frappe.db.rollback)
		# Notification emails and CRM syncs are queued; these tests check the brief, not them.
		patch("frappe.enqueue").start()
		self.addCleanup(patch.stopall)
		for partner, owner in ((PARTNER, OWNER), (OTHER_PARTNER, OTHER_OWNER)):
			make_partner(partner)
			make_partner_admin(partner, owner)
		make_member(PARTNER, SALES)
		make_member(PARTNER, FINANCE, "Finance")
		make_buyer(BUYER, "Decline Buyer Co")
		self.customer = frappe.db.get_value("Customer Team Member", {"user": BUYER}, "customer")
		self.project = self.make_project("Batch tracking")
		self.thread = send_brief(self.project, self.customer, PARTNER)
		self.quote = frappe.db.get_value("Project Quote", {"customer_project": self.project.name}, "name")

	def make_project(self, name):
		project = frappe.get_doc(
			{"doctype": "Customer Project", "project_name": name, "status": "Shared"}
		).insert(ignore_permissions=True)
		# before_insert stamps whoever is logged in, which is the Administrator here.
		project.db_set("user", BUYER)
		return project

	def decline_as(self, user, quote=None, reasons=("Fully booked right now",), note=None):
		frappe.set_user(user)
		try:
			decline_brief(quote or self.quote, list(reasons), note)
		finally:
			frappe.set_user("Administrator")

	def test_declining_tells_the_customer_and_loses_the_lead(self):
		self.decline_as(SALES)

		quote = frappe.get_doc("Project Quote", self.quote)
		self.assertEqual(quote.status, "Partner Declined")
		self.assertEqual(
			frappe.db.get_value("Partner Lead", quote.lead, ["stage", "lost_reason"]), ("Lost", "Declined the brief")
		)
		self.assertEqual(quote.partner_declined_reasons, "Fully booked right now")

		frappe.set_user(BUYER)
		rows = list_quotes(self.project.name)
		self.assertEqual([(row.partner, row.status) for row in rows], [(PARTNER, "Partner Declined")])

	def test_a_declined_brief_cannot_be_quoted_or_declined_again(self):
		self.decline_as(OWNER)

		frappe.set_user(OWNER)
		self.assertEqual(quotable_briefs(self.thread), [])
		self.assertRaises(frappe.ValidationError, send_quote, self.quote, 400000, 6)
		self.assertRaises(frappe.ValidationError, decline_brief, self.quote, ["Other"])

	def test_the_customer_reads_the_reasons_and_note(self):
		# A note has no length limit: it is a chat message.
		note = "We need 12 weeks. " * 30
		self.decline_as(SALES, reasons=["Timeline too short", "Budget too low"], note=note)

		notice = frappe.get_last_doc("Connect Message", {"thread": self.thread, "message_type": "System"})
		self.assertEqual(notice.customer_content, "_Test Decline Partner declined · Budget too low, Timeline too short")
		self.assertEqual(
			notice.content, f"{frappe.utils.get_fullname(SALES)} declined · Budget too low, Timeline too short"
		)
		message = frappe.get_last_doc("Connect Message", {"thread": self.thread, "message_type": "Text"})
		self.assertEqual((message.sender, message.content), (SALES, note.strip()))
		self.assertGreater(message.creation, notice.creation)

		frappe.set_user(OWNER)
		lead = frappe.db.get_value("Project Quote", self.quote, "lead")
		self.assertEqual(get_lead(lead)["lead"]["declined_reason"], "Budget too low, Timeline too short")

		frappe.set_user(BUYER)
		row = list_quotes(self.project.name)[0]
		self.assertEqual(row.partner_declined_reasons, "Budget too low\nTimeline too short")
		self.assertEqual(row.partner_declined_note, note.strip())

	def test_a_decline_rings_one_bell(self):
		# The project notification announces it; the line and the note ring no bell of their own.
		project_notice = "connect.customer.doctype.customer_project.project_notifications.notify_customer"
		with patch("connect.notifications._notify_by_bell") as bell, patch(project_notice) as notice:
			self.decline_as(SALES, reasons=["Budget too low"], note="Our minimum is 10L")
		self.assertEqual((notice.call_count, bell.call_count), (1, 0))

	def queued_emails(self, action) -> list[str]:
		with patch("frappe.enqueue") as enqueue:
			action()
		return [call.args[0].rsplit(".", 1)[-1] for call in enqueue.call_args_list if call.args]

	def test_the_customer_is_emailed_the_partners_reasons(self):
		jobs = self.queued_emails(lambda: self.decline_as(SALES, reasons=["Budget too low"], note="Our minimum is 10L"))
		self.assertIn("send_partner_declined_email", jobs)

		mail, html = sent_email(send_partner_declined_email, self.quote)
		self.assertEqual(mail["recipients"], [BUYER])
		self.assertEqual(mail["subject"], "_Test Decline Partner isn't taking up Batch tracking")
		for part in ("Budget too low", "Our minimum is 10L", "Open your project"):
			self.assertIn(part, html)

	def test_a_new_quote_is_emailed_to_the_customer(self):
		frappe.set_user(OWNER)
		jobs = self.queued_emails(lambda: send_quote(self.quote, 400000, 6))
		self.assertIn("send_new_quote_email", jobs)

	def test_a_reason_is_needed(self):
		for reasons in ([], ["Too busy"]):
			self.assertRaisesRegex(frappe.ValidationError, "why you're not interested", self.decline_as, OWNER, reasons=reasons)
		self.assertEqual(frappe.db.get_value("Project Quote", self.quote, "status"), "Awaiting")

	def test_a_quoted_brief_cannot_be_declined(self):
		frappe.set_user(OWNER)
		send_quote(self.quote, 400000, 6)

		self.assertRaises(frappe.ValidationError, decline_brief, self.quote, ["Other"])

	def test_only_the_partners_owners_and_sales_decline(self):
		for user in (FINANCE, OTHER_OWNER, BUYER):
			frappe.set_user(user)
			self.assertRaises(frappe.PermissionError, decline_brief, self.quote, ["Other"])
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Project Quote", self.quote, "status"), "Awaiting")

	def test_another_open_brief_keeps_the_lead(self):
		second = self.make_project("Payroll")
		send_brief(second, self.customer, PARTNER)

		self.decline_as(OWNER)

		lead = frappe.db.get_value("Project Quote", self.quote, "lead")
		self.assertEqual(frappe.db.get_value("Partner Lead", lead, "stage"), "Open")

	def test_the_lead_shows_which_cards_can_be_answered(self):
		frappe.set_user(OWNER)
		lead = frappe.db.get_value("Project Quote", self.quote, "lead")
		card = next(m for m in get_lead(lead)["lead"]["messages"] if m["kind"] == "brief")
		self.assertEqual((card["quote"], card["can_answer"]), (self.quote, True))

		decline_brief(self.quote, ["Other"])

		card = next(m for m in get_lead(lead)["lead"]["messages"] if m["kind"] == "brief")
		self.assertFalse(card["can_answer"])
