# Copyright (c) 2026
# See license.txt

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, now_datetime

from connect.customer.doctype.project_quote.leads import log_lead_follow_up, my_leads
from connect.customer.doctype.project_quote import test_leads
from connect.customer.doctype.project_quote.test_leads import OTHER_OWNER, OWNER, SALES
from connect.partner.doctype.partner_follow_up.partner_follow_up import (
	_calendar_file,
)
from connect.partner.doctype.partner_customer.customer_records import next_follow_up


class TestMeetingInvites(IntegrationTestCase):
	# The same partner, buyer and lead as the Leads tests. Imported as a module so those tests
	# don't run again here.
	setUp = test_leads.TestLeads.setUp
	send = test_leads.TestLeads.send

	def schedule(self, starts_at=None, link="https://meet.google.com/abc-defg-hij", as_user=OWNER):
		frappe.set_user(as_user)
		patch("connect.partner.doctype.partner_follow_up.partner_follow_up.frappe.enqueue").start()
		values = {
			"followed_up_on": str(starts_at or add_days(now_datetime(), 1)),
			"mode": "Meeting",
			"title": "Intro call",
			"meeting_link": link,
			"duration_minutes": 30,
			"notes": "Walk through the brief",
		}
		log_lead_follow_up(self.lead, values)
		return frappe.get_last_doc("Partner Follow Up", filters={"customer": self.customer})

	def test_scheduling_posts_an_invite_card_in_the_thread(self):
		invite = self.schedule()

		self.assertEqual(invite.mode, "Meeting")
		card = frappe.get_doc("Connect Message", invite.message)
		self.assertEqual((card.thread, card.message_type, card.sender), (self.thread, "Meeting", OWNER))
		self.assertEqual(frappe.parse_json(card.content)["follow_up"], invite.name)

	def test_sales_not_yet_in_the_thread_can_schedule(self):
		invite = self.schedule(as_user=SALES)
		self.assertEqual(frappe.db.get_value("Connect Message", invite.message, "sender"), SALES)
		self.assertTrue(
			frappe.db.exists("Connect Thread Member", {"thread": self.thread, "user": SALES, "is_removed": 0})
		)

	def test_a_meeting_must_be_still_to_come_with_a_https_link(self):
		with self.assertRaises(frappe.ValidationError):
			self.schedule(starts_at=add_days(now_datetime(), -1))
		with self.assertRaises(frappe.ValidationError):
			self.schedule(link="meet.google.com/abc")

	def test_another_partner_cannot_schedule_on_the_lead(self):
		self.schedule()
		frappe.set_user(OTHER_OWNER)
		with self.assertRaises(frappe.DoesNotExistError):
			log_lead_follow_up(self.lead, {"meeting_link": "https://meet.google.com/x", "title": "Call"})

	def test_the_calendar_file_is_in_utc(self):
		with patch(
			"connect.starter_packs.doctype.starter_pack_order.starter_pack_order.get_system_timezone",
			return_value="Asia/Kolkata",
		):
			invite = self.schedule(starts_at="2030-01-15 15:00:00")
			calendar = _calendar_file(invite)

		self.assertIn("DTSTART:20300115T093000Z", calendar)
		self.assertIn("DTEND:20300115T100000Z", calendar)


class TestNextFollowUp(IntegrationTestCase):
	setUp = test_leads.TestLeads.setUp
	send = test_leads.TestLeads.send

	def add(self, at, duration_minutes=0):
		partner = frappe.db.get_value("Partner Lead", self.lead, "partner")
		values = {"partner": partner, "customer": self.customer, "mode": "Call", "followed_up_on": at}
		frappe.get_doc(
			{"doctype": "Partner Follow Up", "duration_minutes": duration_minutes, **values}
		).insert(ignore_permissions=True)

	def listed(self, user=OWNER):
		frappe.set_user(user)
		return {row["name"]: row["next_follow_up"] for row in my_leads()["leads"]}

	def test_the_soonest_meeting_to_come_is_next(self):
		soon, later = add_days(now_datetime(), 2), add_days(now_datetime(), 9)
		self.add(later, 30)
		self.add(soon, 30)
		self.assertEqual(self.listed()[self.lead], soon)

	def test_a_passed_meeting_is_due_until_a_follow_up_is_logged(self):
		passed = add_days(now_datetime(), -3)
		self.add(passed, 30)
		self.assertEqual(self.listed()[self.lead], passed)

		self.add(add_days(now_datetime(), -1))
		frappe.set_user("Administrator")
		self.assertIsNone(self.listed()[self.lead])

	def test_another_partner_never_sees_the_meeting(self):
		self.add(add_days(now_datetime(), 2), 30)
		self.assertNotIn(self.lead, self.listed(OTHER_OWNER))

	def test_an_upcoming_meeting_does_not_hide_an_overdue_one(self):
		passed = add_days(now_datetime(), -3)
		self.add(passed, 30)
		self.add(add_days(now_datetime(), 2), 30)
		self.assertEqual(self.listed()[self.lead], passed)

	def test_a_closed_lead_has_nothing_overdue(self):
		self.assertIsNone(next_follow_up([add_days(now_datetime(), -3)], is_closed=True))
