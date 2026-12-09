# Copyright (c) 2026, Isha and contributors
# See license.txt

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from connect.api.projects import hire_partner, quotable_briefs, quote_card_statuses, send_quote
from connect.customer.doctype.customer_project.brief import send_brief
from connect.customer.doctype.customer_project.project_notifications import quote_amount
from connect.customer.doctype.customer_project.test_hiring import make_buyer, make_partner, make_partner_admin
from connect.customer.doctype.project_quote.test_leads import make_member

PARTNER = "_Test Quote Partner"
OTHER_PARTNER = "_Test Quote Other Partner"
OWNER = "quote.owner@example.test"
SALES = "quote.sales@example.test"
FINANCE = "quote.finance@example.test"
OTHER_OWNER = "quote.other.owner@example.test"
BUYER = "quote.buyer@example.test"


class IntegrationTestSendQuote(IntegrationTestCase):
	"""A partner's owners and sales quote on a brief from the chat, until the customer answers."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(frappe.db.rollback)
		# Notification emails and CRM syncs are queued; these tests check the quote, not them.
		patch("frappe.enqueue").start()
		self.addCleanup(patch.stopall)
		for partner, owner in ((PARTNER, OWNER), (OTHER_PARTNER, OTHER_OWNER)):
			make_partner(partner)
			make_partner_admin(partner, owner)
		make_member(PARTNER, SALES)
		make_member(PARTNER, FINANCE, "Finance")
		make_buyer(BUYER, "Quote Buyer Co")
		customer = frappe.db.get_value("Customer Team Member", {"user": BUYER}, "customer")
		project = frappe.get_doc(
			{"doctype": "Customer Project", "project_name": "Batch tracking", "status": "Shared", "user": BUYER}
		).insert(ignore_permissions=True)
		self.thread = send_brief(project, customer, PARTNER)
		self.quote = frappe.db.get_value("Project Quote", {"customer_project": project.name}, "name")

	def quote_as(self, user, amount=400000, weeks=6, note="Includes data migration.", brochure=None):
		frappe.set_user(user)
		try:
			return send_quote(self.quote, amount, weeks, note, brochure)["message"]
		finally:
			frappe.set_user("Administrator")

	def upload_as(self, user, file_name="proposal.pdf"):
		"""A file the user staged in the chat composer, not yet on any message."""
		frappe.set_user(user)
		try:
			return frappe.get_doc(
				{"doctype": "File", "file_name": file_name, "content": b"%PDF-1.4 brochure", "is_private": 1}
			).insert(ignore_permissions=True).file_url
		finally:
			frappe.set_user("Administrator")

	def test_sales_quotes_from_the_chat(self):
		frappe.set_user(SALES)
		self.assertEqual([brief.project_name for brief in quotable_briefs(self.thread)], ["Batch tracking"])
		frappe.set_user("Administrator")

		message = self.quote_as(SALES)

		card = frappe.get_doc("Connect Message", message)
		self.assertEqual((card.message_type, card.sender, card.thread), ("Quote", SALES, self.thread))
		self.assertEqual(frappe.parse_json(card.content)["amount"], 400000)
		quote = frappe.get_doc("Project Quote", self.quote)
		self.assertEqual((quote.status, quote.amount, quote.timeline_weeks), ("Quoted", 400000, 6))
		self.assertEqual(quote.quote_message, message)
		# whoever quotes is in the thread, to answer the customer's questions
		self.assertTrue(frappe.db.exists("Connect Thread Member", {"thread": self.thread, "user": SALES, "is_removed": 0}))

	def test_a_quote_is_in_its_partners_currency(self):
		frappe.db.set_value("Partner", OTHER_PARTNER, "currency", "USD")
		customer = frappe.db.get_value("Customer Team Member", {"user": BUYER}, "customer")
		project = frappe.get_doc(
			{"doctype": "Customer Project", "project_name": "Dealer portal", "status": "Shared", "user": BUYER}
		).insert(ignore_permissions=True)
		thread = send_brief(project, customer, OTHER_PARTNER)

		quote = frappe.db.get_value("Project Quote", {"customer_project": project.name}, ["name", "currency"], as_dict=True)
		self.assertEqual(quote.currency, "USD")
		self.assertEqual(frappe.db.get_value("Project Quote", self.quote, "currency"), "INR")

		frappe.set_user(OTHER_OWNER)
		card = frappe.get_doc("Connect Message", send_quote(quote.name, 4800, 6, "")["message"])
		self.assertEqual(frappe.parse_json(card.content)["currency"], "USD")
		# the hire dialog shows the quote in its currency
		frappe.set_user("Administrator")
		self.assertEqual(quote_card_statuses(thread)[card.name]["currency"], "USD")

	def test_quote_amounts_show_their_currency(self):
		self.assertEqual(quote_amount(400000, "INR"), "₹4,00,000")
		self.assertEqual(quote_amount(4800, "USD"), "$4,800")

	def test_a_quote_changes_until_the_customer_answers(self):
		first = self.quote_as(OWNER)
		second = self.quote_as(OWNER, amount=350000, weeks=8, note="")
		self.assertNotEqual(first, second)
		self.assertEqual(frappe.db.get_value("Project Quote", self.quote, ["status", "amount"]), ("Quoted", 350000))

		frappe.db.set_value("Project Quote", self.quote, "status", "Interested")
		self.assertRaises(frappe.ValidationError, self.quote_as, OWNER)
		frappe.set_user(OWNER)
		self.assertEqual(quotable_briefs(self.thread), [])

	def test_only_the_partners_owners_and_sales_quote(self):
		for user in (FINANCE, OTHER_OWNER, BUYER):
			self.assertRaises(frappe.PermissionError, self.quote_as, user)
			frappe.set_user(user)
			self.assertEqual(quotable_briefs(self.thread), [])
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Project Quote", self.quote, "status"), "Awaiting")

	def test_a_quote_needs_an_amount_and_a_sensible_timeline(self):
		for values in ({"amount": 0}, {"weeks": 0}, {"weeks": 105}):
			self.assertRaises(frappe.ValidationError, self.quote_as, OWNER, **values)
		self.assertEqual(frappe.db.get_value("Project Quote", self.quote, "status"), "Awaiting")

	def test_the_thread_reads_who_quoted_then_the_card_then_the_note(self):
		# A note has no length limit: it is a chat message, not part of the card.
		note = "Includes data migration. " * 20
		card = self.quote_as(SALES, note=note)
		self.quote_as(OWNER, amount=350000, note="")

		messages = frappe.get_all(
			"Connect Message",
			filters={"thread": self.thread, "message_type": ["in", ("System", "Quote", "Text")]},
			fields=["name", "message_type", "sender", "content", "customer_content"],
			order_by="creation asc",
		)
		self.assertEqual(
			[(row.message_type, row.content if row.message_type != "Quote" else "") for row in messages],
			[
				("System", f"{frappe.utils.get_fullname(SALES)} sent a quote"),
				("Quote", ""),
				("Text", note.strip()),
				("System", f"{frappe.utils.get_fullname(OWNER)} updated the quote"),
				("Quote", ""),
			],
		)
		self.assertEqual(messages[0].customer_content, f"{PARTNER} sent a quote")
		self.assertEqual(messages[3].customer_content, f"{PARTNER} updated the quote")
		self.assertEqual(messages[1].name, card)
		# The note is in the chat once, as a message; the brief keeps it for emails and the quote list.
		self.assertNotIn("note", frappe.parse_json(messages[1].content))
		self.assertEqual(frappe.db.get_value("Project Quote", self.quote, "note"), "")

	def test_the_brief_keeps_the_note(self):
		self.quote_as(SALES, note="  Includes data migration.  ")
		self.assertEqual(frappe.db.get_value("Project Quote", self.quote, "note"), "Includes data migration.")

	def test_each_quote_rings_one_bell(self):
		# The first quote is announced by the project; an update, which keeps the status, by its line.
		# The note is a chat message that rings no bell of its own.
		project_notice = "connect.customer.doctype.customer_project.project_notifications.notify_customer"
		with patch("connect.notifications._notify_by_bell") as bell, patch(project_notice) as notice:
			self.quote_as(SALES, note="Includes data migration.")
			self.assertEqual((notice.call_count, bell.call_count), (1, 0))

			self.quote_as(SALES, amount=350000, note="Now with training.")
			self.assertEqual(notice.call_count, 1)
			self.assertEqual([call.args[0].message_type for call in bell.call_args_list], ["System"])

	def test_a_brief_to_quote_carries_its_customer(self):
		frappe.set_user(SALES)
		brief = quotable_briefs(self.thread)[0]

		customer = frappe.db.get_value("Customer Team Member", {"user": BUYER}, "customer")
		self.assertEqual(brief.company_name, frappe.db.get_value("Customer", customer, "customer_name"))
		self.assertEqual(brief.thread, self.thread)
		for key in ("country", "industries", "apps", "company_size", "budget", "description"):
			self.assertIn(key, brief)
		self.assertIsInstance(brief.industries, list)

	def test_a_quote_carries_its_brochure(self):
		brochure = self.upload_as(SALES)
		message = self.quote_as(SALES, brochure=brochure)

		card = frappe.get_doc("Connect Message", message)
		self.assertEqual((card.attachment, card.file_name, card.file_type), (brochure, "proposal.pdf", "application/pdf"))
		file_doc = frappe.get_doc("File", {"file_url": brochure})
		self.assertEqual((file_doc.attached_to_doctype, file_doc.attached_to_name), ("Connect Message", message))
		frappe.set_user(SALES)
		self.assertEqual(quotable_briefs(self.thread)[0].brochure, brochure)

	def test_only_the_thread_sees_the_brochure(self):
		message = self.quote_as(OWNER, brochure=self.upload_as(OWNER))
		file_doc = frappe.get_doc("File", {"attached_to_name": message})

		self.assertTrue(frappe.has_permission("File", "read", doc=file_doc, user=BUYER))
		self.assertFalse(frappe.has_permission("File", "read", doc=file_doc, user=OTHER_OWNER))

	def test_an_updated_quote_keeps_its_brochure(self):
		brochure = self.upload_as(OWNER)
		first = self.quote_as(OWNER, brochure=brochure)
		second = self.quote_as(OWNER, amount=350000, brochure=brochure)

		self.assertTrue(frappe.db.get_value("Connect Message", second, "attachment"))
		# each card owns its file, so deleting one leaves the other's
		self.assertTrue(frappe.db.exists("File", {"attached_to_name": first}))
		self.assertTrue(frappe.db.exists("File", {"attached_to_name": second}))
		self.assertFalse(frappe.db.get_value("Connect Message", self.quote_as(OWNER, amount=300000), "attachment"))

	def test_the_same_brochure_goes_on_two_quotes(self):
		self.quote_as(OWNER, brochure=self.upload_as(OWNER))
		frappe.db.set_value("Project Quote", self.quote, {"status": "Awaiting", "quote_message": None})

		# the same file again has the same file_url as the one already on a card
		message = self.quote_as(OWNER, brochure=self.upload_as(OWNER))
		self.assertTrue(frappe.db.get_value("Connect Message", message, "attachment"))

	def test_a_brochure_is_the_quoters_own_pdf_or_image(self):
		self.assertRaises(frappe.ValidationError, self.quote_as, OWNER, brochure=self.upload_as(SALES))
		self.assertRaises(frappe.ValidationError, self.quote_as, OWNER, brochure=self.upload_as(OWNER, "logo.svg"))
		self.assertRaises(frappe.ValidationError, self.quote_as, OWNER, brochure=self.upload_as(OWNER, "setup.exe"))
		self.assertEqual(frappe.db.get_value("Project Quote", self.quote, "status"), "Awaiting")

	def card_statuses_as(self, user):
		frappe.set_user(user)
		try:
			return quote_card_statuses(self.thread)
		finally:
			frappe.set_user("Administrator")

	def test_the_customer_hires_from_the_current_quote_card(self):
		first = self.quote_as(OWNER)
		current = self.quote_as(OWNER, amount=350000)

		cards = self.card_statuses_as(BUYER)
		self.assertNotIn(first, cards)
		self.assertEqual(cards[current]["status"], "Quoted")
		self.assertEqual((cards[current]["project_name"], cards[current]["amount"]), ("Batch tracking", 350000))
		self.assertTrue(cards[current]["can_hire"])
		self.assertFalse(self.card_statuses_as(OWNER)[current]["can_hire"])

		frappe.set_user(BUYER)
		hire_partner(self.quote)
		frappe.set_user("Administrator")
		self.assertEqual(self.card_statuses_as(BUYER)[current]["status"], "Hire Requested")
		self.assertFalse(self.card_statuses_as(BUYER)[current]["can_hire"])

	def test_only_the_threads_members_read_the_quote_cards(self):
		self.quote_as(OWNER)
		self.assertRaises(frappe.PermissionError, self.card_statuses_as, OTHER_OWNER)
