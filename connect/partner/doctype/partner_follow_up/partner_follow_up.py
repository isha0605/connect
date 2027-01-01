# Copyright (c) 2026, Isha and contributors
# For license information, please see license.txt

import json
from datetime import timedelta, timezone
from urllib.parse import urlparse

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime, now_datetime

from connect.starter_packs.doctype.starter_pack_order.starter_pack_order import with_timezone

class PartnerFollowUp(Document):
	"""A call, demo, email or meeting a partner's team had with one customer, shown on the
	customer's leads and on the customer's page. One with a duration is a scheduled meeting; with
	`send_invite` it is posted in the customer's thread, where they join it from, and emailed."""

	def before_insert(self):
		if self.duration_minutes:
			self.mode = "Meeting"

	def validate(self):
		# An invite is a meeting, so it can't skip the checks by losing its duration.
		loses_duration = self.send_invite and (self.is_new() or self.has_value_changed("duration_minutes"))
		if self.duration_minutes or loses_duration:
			self._validate_meeting()

	def after_insert(self):
		if self.send_invite:
			self._post_card()
			self._enqueue_email("invite")

	def on_update(self):
		before = self.get_doc_before_save()
		if not (self.send_invite and before and self._has_invite_changed()):
			return

		# A meeting that's over is the team's record: the customer hears nothing about it.
		if _is_ahead(before.followed_up_on, self.followed_up_on):
			self._set_card(self.get_card())
			self._enqueue_email("update")

	def on_trash(self):
		if not self.send_invite:
			return

		gone = {"link": None, "follow_up": None}
		if _is_ahead(self.followed_up_on):
			self._set_card({**self.get_card(), **gone, "title": _("{0} (canceled)").format(self.title)})
			self._enqueue_email("cancel")
		elif self.message:
			# It happened, so it isn't canceled. Its card keeps what the customer was sent: the notes
			# may have changed since, for the team alone.
			sent = frappe.parse_json(frappe.db.get_value("Connect Message", self.message, "content"))
			self._set_card({**sent, **gone})

	def get_card(self) -> dict:
		return {
			"follow_up": self.name,
			"title": self.title,
			"link": self.meeting_link or None,
			"starts_at": with_timezone(self.followed_up_on),
			"duration_minutes": self.duration_minutes,
			"agenda": self.notes,
		}

	def _validate_meeting(self):
		self.title = (self.title or "").strip()
		self.meeting_link = (self.meeting_link or "").strip()
		if not self.title:
			frappe.throw(_("Give the meeting a title."))
		if self.meeting_link:
			parsed = urlparse(self.meeting_link)
			if parsed.scheme != "https" or not parsed.netloc:
				frappe.throw(_("Enter the meeting link, starting with https://"))
		if not self.followed_up_on:
			frappe.throw(_("Pick when the meeting is."))
		if not self.duration_minutes:
			frappe.throw(_("Pick how long the meeting is."))
		# A meeting that has passed keeps its time; a new time is one still to come.
		is_new_time = self.is_new() or self.has_value_changed("followed_up_on")
		if is_new_time and get_datetime(self.followed_up_on) <= now_datetime():
			frappe.throw(_("Pick a time that's still to come."))
		if self.send_invite and not self.thread:
			frappe.throw(_("This customer has no chat on Connect to send an invite in."))

	def _has_invite_changed(self) -> bool:
		fields = ("followed_up_on", "title", "meeting_link", "duration_minutes", "notes")
		return any(self.has_value_changed(field) for field in fields)

	def _post_card(self):
		# The team member's access to the thread was checked by the caller; the card is theirs.
		card = frappe.get_doc(
			{
				"doctype": "Connect Message",
				"thread": self.thread,
				"sender": frappe.session.user,
				"message_type": "Meeting",
				"content": json.dumps(self.get_card()),
			}
		).insert(ignore_permissions=True)
		self.db_set("message", card.name)

	def _set_card(self, card: dict):
		if self.message:
			frappe.db.set_value("Connect Message", self.message, "content", json.dumps(card))

	def _enqueue_email(self, change: str):
		# The details go with the job: a canceled meeting is gone by the time it runs.
		frappe.enqueue(
			"connect.partner.doctype.partner_follow_up.partner_follow_up.email_invite",
			queue="short",
			enqueue_after_commit=True,
			meeting=self.as_dict(),
			change=change,
		)


def email_invite(meeting: dict, change: str = "invite") -> None:
	"""Background job: the invite, its new details or its cancellation by email too, with a
	calendar file, to the customer's people in the thread."""
	doc = frappe._dict(meeting)
	recipients = frappe.get_all(
		"Connect Thread Member",
		filters={"thread": doc.thread, "side": "Customer", "is_removed": 0},
		pluck="user",
	)
	if not recipients:
		return
	company_name = frappe.db.get_value("Partner", doc.partner, "company_name") or doc.partner
	subjects = {
		"invite": _("{0} invited you to “{1}”"),
		"update": _("{0} updated “{1}”"),
		"cancel": _("{0} canceled “{1}”"),
	}
	frappe.sendmail(
		recipients=recipients,
		subject=subjects[change].format(company_name, doc.title),
		template="connect_notice",
		args=_invite_email_args(doc, company_name, change),
		attachments=[{"fname": "invite.ics", "fcontent": _calendar_file(doc, change)}],
	)


def _invite_email_args(doc, company_name: str, change: str) -> dict:
	when = frappe.utils.format_datetime(doc.followed_up_on, "EEE, d MMM yyyy, h:mm a")
	headings = {
		"invite": _("{0} would like to meet you"),
		"update": _("{0} changed your meeting"),
		"cancel": _("{0} canceled your meeting"),
	}
	link = None if change == "cancel" else doc.meeting_link
	return {
		"tag": _("Meeting invite"),
		"heading": headings[change].format(company_name),
		"rows": [
			(_("Meeting"), doc.title),
			(_("When"), f"{when} ({frappe.utils.get_system_timezone()})"),
			(_("Duration"), _("{0} minutes").format(doc.duration_minutes) if doc.duration_minutes else None),
			(_("Agenda"), doc.notes),
		],
		"action": link and {"label": _("Join the meeting"), "link": link},
		"note": _("The invite is also in your conversation with them on Connect, and attached for your calendar."),
	}


def _calendar_file(doc, change: str = "invite") -> str:
	"""An iCalendar event, so the meeting lands in the customer's calendar in one click. The same
	UID with a higher sequence moves or cancels the one already there."""
	starts = _utc(doc.followed_up_on)
	ends = starts + timedelta(minutes=doc.duration_minutes or 30)
	stamp = "%Y%m%dT%H%M%SZ"
	lines = [
		"BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Frappe Connect//EN", f"METHOD:{'CANCEL' if change == 'cancel' else 'PUBLISH'}", "BEGIN:VEVENT",
		f"UID:{doc.name}@connect",
		f"SEQUENCE:{int(_utc(now_datetime()).timestamp())}",
		f"STATUS:{'CANCELLED' if change == 'cancel' else 'CONFIRMED'}",
		f"DTSTAMP:{_utc(now_datetime()).strftime(stamp)}",
		f"DTSTART:{starts.strftime(stamp)}",
		f"DTEND:{ends.strftime(stamp)}",
		f"SUMMARY:{_ical_text(doc.title)}",
		f"DESCRIPTION:{_ical_text(doc.notes or '')}",
		f"LOCATION:{_ical_text(doc.meeting_link or '')}",
		f"URL:{doc.meeting_link or ''}",
		"END:VEVENT", "END:VCALENDAR",
	]
	return "\r\n".join(lines)


def _is_ahead(*times) -> bool:
	return any(get_datetime(time) > now_datetime() for time in times)


def _utc(value):
	"""A stored datetime (system time zone, without one) in UTC."""
	return get_datetime(with_timezone(value)).astimezone(timezone.utc)


def _ical_text(text: str) -> str:
	return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

