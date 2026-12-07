# Copyright (c) 2026
# See license.txt

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from connect.customer.doctype.customer_project.customer_project import set_quote_status
from connect.customer.doctype.customer_project.project_notifications import send_quote_declined_email
from connect.customer.doctype.customer_project.test_hiring import make_buyer, make_partner, make_partner_admin

PARTNER = "_Test Decline Partner"
BUYER = "decline.buyer@example.test"
PARTNER_ADMIN = "decline.partner.admin@example.test"
EMAIL_JOB = "connect.customer.doctype.customer_project.project_notifications.send_quote_declined_email"


class TestQuoteDecline(IntegrationTestCase):
	"""The customer setting a quote aside: the partner's lead is lost and they're emailed why;
	Restore takes it back."""

	def setUp(self):
		from connect.starter_packs.doctype.starter_pack_order.implementation import get_or_open_thread

		frappe.set_user("Administrator")
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(frappe.db.rollback)
		make_partner(PARTNER)
		make_partner_admin(PARTNER, PARTNER_ADMIN)
		make_buyer(BUYER, "Decline Buyer Co")
		customer = frappe.db.get_value("Customer Team Member", {"user": BUYER}, "customer")
		self.thread = get_or_open_thread(customer, PARTNER, BUYER)
		self.quote = self.make_quote("ERP rollout")
		self.lead = frappe.db.get_value("Project Quote", self.quote, "lead")
		self.enqueue = patch("connect.customer.doctype.customer_project.project_notifications.frappe.enqueue").start()
		self.addCleanup(patch.stopall)

	def make_quote(self, project_name, status="Quoted"):
		project = frappe.get_doc(
			{"doctype": "Customer Project", "project_name": project_name, "status": "Shared", "user": BUYER}
		).insert(ignore_permissions=True)
		project.db_set("user", BUYER)
		return frappe.get_doc(
			{
				"doctype": "Project Quote", "customer_project": project.name, "partner": PARTNER,
				"thread": self.thread, "status": status, "amount": 875000, "currency": "INR", "timeline_weeks": 8,
			}
		).insert(ignore_permissions=True).name

	def decide(self, status, reason=None, note=None, quote=None):
		frappe.set_user(BUYER)
		try:
			return set_quote_status(quote or self.quote, status, reason, note)
		finally:
			frappe.set_user("Administrator")

	def lead_state(self):
		return frappe.db.get_value("Partner Lead", self.lead, ["stage", "lost_reason"])

	def emailed(self):
		return [call.kwargs["user"] for call in self.enqueue.call_args_list if call.args[0] == EMAIL_JOB]

	def test_a_reason_is_required(self):
		with self.assertRaisesRegex(frappe.ValidationError, "why you're not interested"):
			self.decide("Not Interested")

	def test_not_interested_loses_the_lead_and_emails_the_partner(self):
		self.decide("Not Interested", ["Timeline doesn't work", "Over our budget"], "Too far over our budget")

		self.assertEqual(self.lead_state(), ("Lost", "Customer declined the quote"))
		quote = frappe.db.get_value("Project Quote", self.quote, ["not_interested_reason", "not_interested_note"])
		self.assertEqual(quote, ("Over our budget\nTimeline doesn't work", "Too far over our budget"))
		self.assertIn(PARTNER_ADMIN, self.emailed())

	def last_system_line(self):
		return frappe.get_all(
			"Connect Message",
			filters={"thread": self.thread, "message_type": "System"},
			fields=["content", "customer_content"],
			order_by="creation desc",
			limit=1,
		)[0]

	def test_the_chat_line_is_worded_for_each_side(self):
		self.decide("Not Interested", ["Timeline doesn't work", "Over our budget"], "Too far over our budget")

		line = self.last_system_line()
		self.assertEqual(
			line.content,
			"Decline Buyer Co has chosen not to move forward with your quote. "
			"Reason: Over our budget, Timeline doesn't work · Note: Too far over our budget",
		)
		buyer = frappe.utils.get_fullname(BUYER)
		self.assertEqual(line.customer_content, f"{buyer} isn't taking this forward · Over our budget, Timeline doesn't work")

	def test_each_side_sees_its_own_preview(self):
		from connect.api.threads import get_my_threads

		self.decide("Not Interested", ["Over our budget"])

		def preview(user):
			frappe.set_user(user)
			return next(t["last_message"] for t in get_my_threads() if t["name"] == self.thread)

		self.assertEqual(preview(BUYER), f"{frappe.utils.get_fullname(BUYER)} isn't taking this forward · Over our budget")
		self.assertIn("has chosen not to move forward", preview(PARTNER_ADMIN))

	def test_restore_tells_both_sides(self):
		self.decide("Not Interested", ["Over our budget"])
		self.decide("Quoted")

		line = self.last_system_line()
		self.assertEqual(line.content, "Decline Buyer Co is considering your quote again.")
		self.assertEqual(line.customer_content, f"{frappe.utils.get_fullname(BUYER)} is taking this forward again")

	def test_the_lost_lead_shows_the_customers_reasons(self):
		from connect.customer.doctype.project_quote.leads import get_lead

		self.decide("Not Interested", ["Not the right fit", "Over our budget"], "Went with a local firm")
		frappe.set_user(PARTNER_ADMIN)
		lead = get_lead(self.lead)["lead"]

		self.assertEqual(lead["declined_reason"], "Over our budget, Not the right fit")
		self.assertEqual(lead["declined_note"], "Went with a local firm")
		self.assertEqual(lead["requirements"][0]["status_label"], "Customer declined the quote")

	def test_another_open_requirement_keeps_the_lead_but_still_emails(self):
		self.make_quote("HR rollout")
		self.decide("Not Interested", ["Timeline doesn't work"])

		self.assertNotEqual(self.lead_state()[0], "Lost")
		self.assertIn(PARTNER_ADMIN, self.emailed())

	def test_restore_reopens_a_lead_lost_to_the_decline(self):
		self.decide("Not Interested", ["Over our budget"])
		self.decide("Quoted")

		self.assertEqual(self.lead_state(), ("Open", None))
		quote = frappe.db.get_value("Project Quote", self.quote, ["not_interested_reason", "not_interested_note"])
		self.assertEqual(quote, (None, None))

	def test_restore_leaves_a_lead_the_partner_closed_themselves(self):
		self.decide("Not Interested", ["Over our budget"])
		frappe.db.set_value("Partner Lead", self.lead, "lost_reason", "No budget")
		self.decide("Quoted")

		self.assertEqual(self.lead_state(), ("Lost", "No budget"))

	def test_the_email_names_the_quote_and_the_reasons(self):
		self.decide("Not Interested", ["Went with another partner", "Over our budget"], "Went with a local firm")

		with patch("connect.customer.doctype.customer_project.project_notifications.frappe.sendmail") as sendmail:
			send_quote_declined_email(PARTNER_ADMIN, self.quote)

		mail = sendmail.call_args.kwargs
		self.assertEqual(mail["subject"], "Decline Buyer Co declined your quote for ERP rollout")
		for part in ("₹8,75,000", "8 weeks", "Over our budget, Went with another partner", "Went with a local firm", self.lead):
			self.assertIn(part, str(mail["args"]))

	def test_a_reason_outside_the_list_is_refused(self):
		with self.assertRaisesRegex(frappe.ValidationError, "why you're not interested"):
			self.decide("Not Interested", ["Over our budget", "Too slow"])

	def test_a_reason_that_isnt_text_is_refused(self):
		with self.assertRaisesRegex(frappe.ValidationError, "why you're not interested"):
			self.decide("Not Interested", '[{"reason": "Price"}]')

	def test_each_side_is_notified_in_its_own_wording(self):
		teammate = "decline.teammate@example.test"
		make_buyer(teammate, "Decline Buyer Co")
		frappe.get_doc(
			{
				"doctype": "Connect Thread Member", "thread": self.thread, "user": teammate, "side": "Customer",
				"added_by": BUYER,
			}
		).insert(ignore_permissions=True)

		with patch("connect.notifications.enqueue_create_notification") as notify:
			self.decide("Not Interested", ["Over our budget"])

		subjects = {user: call.args[1]["subject"] for call in notify.call_args_list for user in call.args[0]}
		self.assertIn("has chosen not to move forward", subjects[PARTNER_ADMIN])
		self.assertIn("isn't taking this forward", subjects[teammate])

	def test_the_customers_preview_is_cut_like_any_other(self):
		from connect.api.threads import get_my_threads

		self.decide("Not Interested", ["Project on hold"], "x" * 280)
		frappe.db.set_value("Connect Message", self.last_message_name(), "customer_content", "y" * 400)

		frappe.set_user(BUYER)
		preview = next(t["last_message"] for t in get_my_threads() if t["name"] == self.thread)
		self.assertEqual(len(preview), 140)

	def last_message_name(self):
		return frappe.db.get_value("Connect Thread", self.thread, "last_message")

	def test_the_lost_lead_is_sent_to_the_partners_crm(self):
		with (
			patch("connect.crm_stage_sync.queue_stage_sync") as stage_sync,
			patch("connect.crm_partner_leads.queue_partner_lead_sync") as lead_sync,
		):
			self.decide("Not Interested", ["Not the right fit"])

		self.assertEqual(stage_sync.call_args.args[0].stage, "Lost")
		self.assertIn(self.lead, [call.args[0] for call in lead_sync.call_args_list])
