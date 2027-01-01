import frappe
from frappe.tests import IntegrationTestCase

from connect.patches.title_partner_notes_and_mark_invites import execute


class TestTitlePartnerNotes(IntegrationTestCase):
	def old_note(self, content):
		"""A note as it was stored before it had a title."""
		note = frappe.get_doc({"doctype": "Partner Note", "title": "-", "content": content})
		note.insert(ignore_permissions=True, ignore_mandatory=True, ignore_links=True)
		note.db_set("title", None)
		return note.name

	def old_meeting(self, link):
		meeting = frappe.get_doc({"doctype": "Partner Follow Up", "mode": "Meeting", "meeting_link": link})
		meeting.insert(ignore_permissions=True, ignore_mandatory=True, ignore_links=True)
		return meeting.name

	def test_notes_get_titles_and_linked_meetings_become_invites(self):
		short = self.old_note("Call back on Monday")
		long = self.old_note("Wants a demo of manufacturing\nand a price for twenty users")
		linked = self.old_meeting("https://meet.google.com/abc")
		unlinked = self.old_meeting("")

		execute()

		self.assertEqual(
			frappe.db.get_value("Partner Note", short, ["title", "content"]), ("Call back on Monday", "")
		)
		title, content = frappe.db.get_value("Partner Note", long, ["title", "content"])
		self.assertEqual(title, "Wants a demo of manufacturing")
		self.assertIn("twenty users", content)
		self.assertEqual(frappe.db.get_value("Partner Follow Up", linked, "send_invite"), 1)
		self.assertEqual(frappe.db.get_value("Partner Follow Up", unlinked, "send_invite"), 0)
