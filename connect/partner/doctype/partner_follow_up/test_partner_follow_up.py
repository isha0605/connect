# Copyright (c) 2026
# See license.txt

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, now_datetime

from connect.customer.doctype.project_quote.leads import log_lead_follow_up
from connect.customer.doctype.project_quote import test_leads
from connect.customer.doctype.project_quote.test_leads import OTHER_OWNER, OWNER, SALES
from connect.partner.doctype.partner_follow_up.partner_follow_up import (
	_calendar_file,
)
from connect.partner.doctype.partner_customer.team_records import delete_follow_up, update_follow_up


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
			"send_invite": 1,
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
			log_lead_follow_up(self.lead, {"send_invite": 1, "title": "Call"})

	def test_a_meeting_without_an_invite_posts_no_card(self):
		frappe.set_user(OWNER)
		log_lead_follow_up(
			self.lead,
			{"title": "Prep", "followed_up_on": str(add_days(now_datetime(), 1)), "duration_minutes": 30},
		)
		meeting = frappe.get_last_doc("Partner Follow Up", filters={"customer": self.customer})

		self.assertEqual((meeting.mode, meeting.send_invite, meeting.message), ("Meeting", 0, None))

	def test_rescheduling_an_invite_rewrites_its_card(self):
		invite = self.schedule()
		update_follow_up("lead", self.lead, invite.name, {"followed_up_on": "2030-01-15 15:00:00"})

		card = frappe.parse_json(frappe.db.get_value("Connect Message", invite.message, "content"))
		self.assertTrue(card["starts_at"].startswith("2030-01-15T15:00:00"))

	def test_deleting_an_invite_cancels_its_card(self):
		invite = self.schedule()
		delete_follow_up("lead", self.lead, invite.name)

		card = frappe.parse_json(frappe.db.get_value("Connect Message", invite.message, "content"))
		self.assertEqual((card["title"], card["link"]), ("Intro call (canceled)", None))
		self.assertFalse(frappe.db.exists("Partner Follow Up", invite.name))

	def test_an_invite_needs_a_duration(self):
		frappe.set_user(OWNER)
		tomorrow = str(add_days(now_datetime(), 1))
		with self.assertRaises(frappe.ValidationError):
			log_lead_follow_up(self.lead, {"title": "Call", "mode": "Call", "followed_up_on": tomorrow, "send_invite": 1})

		invite = self.schedule()
		with self.assertRaises(frappe.ValidationError):
			update_follow_up("lead", self.lead, invite.name, {"duration_minutes": 0})

	def test_only_a_change_the_customer_sees_is_emailed(self):
		invite = self.schedule()
		with patch("connect.partner.doctype.partner_follow_up.partner_follow_up.frappe.enqueue") as enqueue:
			update_follow_up("lead", self.lead, invite.name, {"title": "Intro call", "done": 1})
			enqueue.assert_not_called()

			update_follow_up("lead", self.lead, invite.name, {"title": "Demo"})
			self.assertEqual(enqueue.call_args.kwargs["change"], "update")

			delete_follow_up("lead", self.lead, invite.name)
			changes = [call.kwargs.get("change") for call in enqueue.call_args_list]
			self.assertIn("cancel", changes)

	def test_the_customer_hears_nothing_about_a_meeting_that_is_over(self):
		invite = self.schedule()
		invite.db_set("followed_up_on", add_days(now_datetime(), -3))
		with patch("connect.partner.doctype.partner_follow_up.partner_follow_up.frappe.enqueue") as enqueue:
			update_follow_up("lead", self.lead, invite.name, {"notes": "Unsure about price"})
			delete_follow_up("lead", self.lead, invite.name)

		self.assertNotIn("change", [key for call in enqueue.call_args_list for key in call.kwargs])
		card = frappe.parse_json(frappe.db.get_value("Connect Message", invite.message, "content"))
		self.assertEqual((card["title"], card["agenda"], card["link"]), ("Intro call", "Walk through the brief", None))

	def test_moving_a_past_meeting_ahead_tells_the_customer(self):
		invite = self.schedule()
		invite.db_set("followed_up_on", add_days(now_datetime(), -3))
		with patch("connect.partner.doctype.partner_follow_up.partner_follow_up.frappe.enqueue") as enqueue:
			update_follow_up("lead", self.lead, invite.name, {"followed_up_on": "2030-01-15 15:00:00"})

		self.assertEqual(enqueue.call_args.kwargs["change"], "update")

	def test_a_closed_chat_does_not_lock_its_meetings(self):
		invite = self.schedule()
		frappe.db.set_value("Connect Thread", self.thread, "status", "Closed")

		with self.assertRaises(frappe.ValidationError):
			update_follow_up("lead", self.lead, invite.name, {"title": "Demo"})
		delete_follow_up("lead", self.lead, invite.name)

		self.assertFalse(frappe.db.exists("Partner Follow Up", invite.name))

	def test_the_calendar_file_is_in_utc(self):
		with patch(
			"connect.starter_packs.doctype.starter_pack_order.starter_pack_order.get_system_timezone",
			return_value="Asia/Kolkata",
		):
			invite = self.schedule(starts_at="2030-01-15 15:00:00")
			calendar = _calendar_file(invite)

		self.assertIn("DTSTART:20300115T093000Z", calendar)
		self.assertIn("DTEND:20300115T100000Z", calendar)
