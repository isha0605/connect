# Copyright (c) 2026
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase

from connect.customer.doctype.project_quote import test_leads
from connect.customer.doctype.project_quote.leads import add_lead_note, get_lead, log_lead_follow_up
from connect.customer.doctype.project_quote.test_leads import OTHER_OWNER, OWNER, SALES
from connect.partner.doctype.partner_customer.team_records import (
	delete_follow_up,
	delete_note,
	pin_note,
	update_follow_up,
	update_note,
)


class TestTeamRecords(IntegrationTestCase):
	# The same partner, buyer and lead as the Leads tests. Imported as a module so those tests
	# don't run again here.
	setUp = test_leads.TestLeads.setUp
	send = test_leads.TestLeads.send

	def add_note(self) -> str:
		frappe.set_user(OWNER)
		return add_lead_note(self.lead, "Budget", "Approved last week")[0]["id"]

	def log_call(self) -> str:
		frappe.set_user(OWNER)
		values = {"followed_up_on": "2026-11-01 10:00:00", "mode": "Call", "spoke_to": "Meera"}
		return log_lead_follow_up(self.lead, values)["follow_ups"][0]["id"]

	def notes(self) -> list[dict]:
		return get_lead(self.lead)["lead"]["notes"]

	def test_a_teammate_edits_pins_and_deletes_a_note(self):
		note = self.add_note()
		frappe.set_user(SALES)

		update_note("lead", self.lead, note, "Budget approved", "By the board")
		pin_note("lead", self.lead, note, 1)
		saved = self.notes()[0]
		self.assertEqual((saved["title"], saved["text"], saved["pinned"]), ("Budget approved", "By the board", 1))

		delete_note("lead", self.lead, note)
		self.assertEqual(self.notes(), [])

	def test_a_note_needs_a_title(self):
		note = self.add_note()
		with self.assertRaises(frappe.ValidationError):
			update_note("lead", self.lead, note, " ", "Text")

	def test_another_partner_cannot_change_a_note_or_follow_up(self):
		note, follow_up = self.add_note(), self.log_call()
		frappe.set_user(OTHER_OWNER)

		for change in (
			lambda: update_note("lead", self.lead, note, "Mine", ""),
			lambda: delete_note("lead", self.lead, note),
			lambda: update_follow_up("lead", self.lead, follow_up, {"done": 1}),
			lambda: delete_follow_up("lead", self.lead, follow_up),
		):
			self.assertRaises(frappe.DoesNotExistError, change)

	def test_a_follow_up_keeps_what_was_not_sent(self):
		follow_up = self.log_call()
		update_follow_up("lead", self.lead, follow_up, {"notes": "Wants a demo", "done": 1})

		saved = get_lead(self.lead)["lead"]["follow_ups"][0]
		self.assertEqual((saved["spoke_to"], saved["notes"], saved["done"]), ("Meera", "Wants a demo", 1))
