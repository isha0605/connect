import frappe
from frappe import _
from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

from connect.customer.doctype.customer_project.project_notifications import quote_amount
from connect.messaging.customer_identity import (
	anonymous_company,
	customer_users,
	hides_customer,
	mask_message,
	mask_requirement,
)
from connect.partner.doctype.connect_partner_member.connect_partner_member import LEAD_ACCESS
from connect.permissions import _get_partner_admins, _has_partner_access

# The documents Connect notifies people about. Anything else in Notification Log (Frappe's own
# impersonation or mail-server alerts) stays out of Connect's panel and unread count.
CONNECT_NOTIFICATION_DOCTYPES = (
	"Connect Thread",
	"Connect DM Thread",
	"Customer Project",
	"Project Quote",
	"Starter Pack Order",
	"Review Request",
)


def unread_notification_count(user: str) -> int:
	"""The sidebar's unread count: Connect's own notifications the user hasn't read."""
	return frappe.db.count(
		"Notification Log", {"for_user": user, "read": 0, "document_type": ["in", CONNECT_NOTIFICATION_DOCTYPES]}
	)


def _notification_targets(doc):
	"""Returns everyone else currently in the thread, who's allowed to know this message exists."""
	return frappe.get_all(
		"Connect Thread Member",
		filters={"thread": doc.thread, "is_removed": 0, "user": ["!=", doc.sender]},
		pluck="user",
	)


def _message_preview_text(message):
	"""The sidebar preview string for a message (dict or doc) — same 140-char truncation and
	per-type formatting get_my_threads/get_my_dm_threads used to compute inline on every read."""
	if message.get("message_type") == "File":
		text = "📎 " + (message.get("file_name") or _("Attachment"))
	elif message.get("message_type") == "Requirement":
		text = _("Requirement details")
	elif message.get("message_type") == "Hire Request":
		request = frappe.parse_json(message.get("content") or "{}") or {}
		text = _("Hire request: {0}").format(request.get("project_name") or _("a project"))
	elif message.get("message_type") == "Meeting":
		meeting = frappe.parse_json(message.get("content") or "{}") or {}
		text = "📹 " + (meeting.get("title") or _("Kickoff call"))
	elif message.get("message_type") == "Quote":
		quote = frappe.parse_json(message.get("content") or "{}") or {}
		text = _("Quoted {0}").format(quote_amount(quote.get("amount"), quote.get("currency")))
	else:
		text = message.get("content") or ""
	return text[:140]


def _set_thread_last_message(thread_doctype, thread_name, message=None):
	"""Writes (or clears, if message is None) the denormalized last_message* fields on a thread —
	the single source get_my_threads/get_my_dm_threads read from instead of looking up the actual
	latest message on every sidebar load."""
	values = (
		{
			"last_message": message["name"],
			"last_message_at": message["creation"],
			"last_message_preview": _message_preview_text(message),
			"last_message_sender": message["sender"],
		}
		if message
		else {"last_message": None, "last_message_at": None, "last_message_preview": None, "last_message_sender": None}
	)
	frappe.db.set_value(thread_doctype, thread_name, values, update_modified=False)


def _recompute_thread_last_message(thread_doctype, message_doctype, thread_name, thread_field, exclude=None):
	"""Re-derives a thread's cached last message from the DB — used when the message that was
	cached gets deleted, so the cache falls back to whatever's now the true latest (or clears if
	the thread has no messages left)."""
	filters = {thread_field: thread_name}
	if exclude:
		filters["name"] = ["!=", exclude]
	rows = frappe.get_all(
		message_doctype,
		filters=filters,
		fields=["name", "creation", "sender", "message_type", "content", "file_name"],
		order_by="creation desc",
		limit_page_length=1,
	)
	_set_thread_last_message(thread_doctype, thread_name, rows[0] if rows else None)


def sync_thread_last_message(doc, method=None):
	"""after_insert on Connect Message: a new message is unambiguously the thread's latest, so
	this writes straight from the doc with no extra query."""
	_set_thread_last_message("Connect Thread", doc.thread, doc.as_dict())


def sync_dm_thread_last_message(doc, method=None):
	"""after_insert on Connect DM Message — DM counterpart to sync_thread_last_message. Also
	replaces the old ad-hoc `frappe.db.set_value(..., "modified", ...)` call that used to live in
	send_dm_message just to bump the DM inbox's sort order."""
	_set_thread_last_message("Connect DM Thread", doc.dm_thread, doc.as_dict())


def resync_thread_last_message_on_edit(doc):
	"""Called from Connect Message's on_update, only when the message was actually edited (see
	its _was_edited flag) — refreshes the cached preview if this message is still the thread's
	last one. A no-op otherwise: editing an older message doesn't change what the sidebar shows."""
	if frappe.db.get_value("Connect Thread", doc.thread, "last_message") == doc.name:
		_set_thread_last_message("Connect Thread", doc.thread, doc.as_dict())


def resync_dm_thread_last_message_on_edit(doc):
	"""DM counterpart to resync_thread_last_message_on_edit."""
	if frappe.db.get_value("Connect DM Thread", doc.dm_thread, "last_message") == doc.name:
		_set_thread_last_message("Connect DM Thread", doc.dm_thread, doc.as_dict())


def resync_thread_last_message_on_trash(doc):
	"""Called from Connect Message's on_trash, before the row is actually removed — if this
	message is the thread's cached last one, recomputes from whatever's left."""
	if frappe.db.get_value("Connect Thread", doc.thread, "last_message") == doc.name:
		_recompute_thread_last_message("Connect Thread", "Connect Message", doc.thread, "thread", exclude=doc.name)


def resync_dm_thread_last_message_on_trash(doc):
	"""DM counterpart to resync_thread_last_message_on_trash."""
	if frappe.db.get_value("Connect DM Thread", doc.dm_thread, "last_message") == doc.name:
		_recompute_thread_last_message(
			"Connect DM Thread", "Connect DM Message", doc.dm_thread, "dm_thread", exclude=doc.name
		)


def notify_thread_members(doc, method=None):
	members = _notification_targets(doc)
	if not members:
		return

	if doc.message_type == "Requirement":
		subject = "Shared requirement details"
	elif doc.message_type in ("Quote", "Hire Request"):
		# Their content is a JSON snapshot, so the bell shows the sidebar's preview of it.
		subject = _message_preview_text(doc.as_dict())
	else:
		subject = frappe.utils.strip_html(_message_preview_text(doc))
	# A silent message (sent outside the sender's working hours) is still delivered and pushed live, but
	# doesn't ping anyone with a notification. A quote is announced once, as a project notification
	# (see project_notifications.notify_quote_update), not again as a message.
	hidden = _members_not_told_who_sent(doc, members)
	if not doc.flags.get("silent") and doc.message_type != "Quote":
		for recipients, from_user in ((set(members) - hidden, doc.sender), (hidden, None)):
			if not recipients:
				continue
			enqueue_create_notification(
				list(recipients),
				{
					"type": "Alert",
					"document_type": "Connect Thread",
					"document_name": doc.thread,
					"subject": subject[:140],
					"from_user": from_user,
					# Opens the thread at this message (Messaging scrolls to and highlights it).
					"link": f"/messaging?thread={doc.thread}&message={doc.name}",
				},
			)

	# Live push for anyone with the thread open right now — same shape as the `messages`
	# Document List resource in messaging.json, so the client can drop it straight into
	# that array with no refetch. after_commit=True: don't tell a client about a row that
	# might still get rolled back later in this same request.
	payload = {
		"name": doc.name,
		"thread": doc.thread,
		"sender": doc.sender,
		"message_type": doc.message_type,
		"content": doc.content,
		"customer_content": doc.customer_content,
		"attachment": doc.attachment,
		"file_name": doc.file_name,
		"file_type": doc.file_type,
		"file_size": doc.file_size,
		"reply_to": doc.reply_to,
		"is_forwarded": doc.is_forwarded,
		"creation": str(doc.creation),
	}
	masked = mask_message(dict(payload), {doc.sender}) if hidden else payload
	for member in members:
		frappe.publish_realtime(
			"connect_new_message", masked if member in hidden else payload, user=member, after_commit=True
		)


def _members_not_told_who_sent(doc, members) -> set[str]:
	"""The partner side, when the sender is an anonymous customer: they get the message without
	the sender."""
	if not members or doc.sender not in customer_users(doc.thread):
		return set()
	return {member for member in members if hides_customer(doc.thread, member)}


def notify_message_deleted(doc):
	"""Live-pushes a message deletion to every other thread member."""
	members = _notification_targets(doc)
	if not members:
		return
	payload = {"name": doc.name, "thread": doc.thread}
	for member in members:
		frappe.publish_realtime("connect_message_deleted", payload, user=member, after_commit=True)


def notify_message_edited(doc):
	"""Live-pushes an edited message to every other thread member."""
	members = _notification_targets(doc)
	if not members:
		return
	payload = {"name": doc.name, "thread": doc.thread, "content": doc.content, "is_edited": doc.is_edited}
	for member in members:
		frappe.publish_realtime("connect_message_edited", payload, user=member, after_commit=True)


def notify_partner_of_new_requirement(doc, method=None):
	"""after_insert on Connect Message: emails the partner about each requirement a customer
	sends, as one is easy to miss in the in-app notification alone. A customer's later
	requirements arrive in the same thread as their first, so every one is emailed. The email
	is sent in a background job so the requirement card appears in chat without delay."""
	# A Starter Pack order's cards describe a project already bought, not a new requirement.
	if doc.message_type != "Requirement" or doc.flags.get("from_starter_pack"):
		return

	thread = frappe.db.get_value("Connect Thread", doc.thread, ["partner", "customer"], as_dict=True)
	if not thread or frappe.db.exists("Connect Partner Member", {"partner": thread.partner, "user": doc.sender}):
		return

	for user in _requirement_email_recipients(doc.thread, thread.partner):
		anonymous = hides_customer(doc.thread, user)
		frappe.enqueue(
			"connect.notifications._send_new_requirement_email",
			queue="short",
			thread_name=doc.thread,
			customer=None if anonymous else thread.customer,
			admin=user,
			content=mask_requirement(doc.content) if anonymous and doc.content else doc.content,
			enqueue_after_commit=True,
		)


def _requirement_email_recipients(thread: str, partner: str) -> list[str]:
	"""The partner's owners, and whoever the customer's lead is assigned to, each once."""
	recipients = _get_partner_admins(partner)
	assigned_to = frappe.db.get_value("Partner Lead", {"thread": thread}, "assigned_to")
	# Only while they can still work the lead: not once removed or moved off sales.
	if assigned_to and assigned_to not in recipients and _has_partner_access(partner, assigned_to, LEAD_ACCESS):
		recipients.append(assigned_to)
	return recipients


def requirement_fields(requirement):
	"""A Requirement card's answers as (label, value) pairs, leaving out the ones not given."""
	apps = requirement.get("apps")
	changes = requirement.get("changes")
	fields = [
		# An edit's card leads with what changed, so it doesn't read as a new requirement.
		(_("Changed"), ", ".join(_(change) for change in changes) if isinstance(changes, list) else changes),
		(_("Company"), requirement.get("company_name")),
		(_("Country"), requirement.get("country")),
		(_("Industry"), requirement.get("industry")),
		(_("Number of employees"), requirement.get("company_size")),
		(_("Apps"), ", ".join(apps) if isinstance(apps, list) else apps),
		(_("Go live"), requirement.get("timeline")),
		(_("Work mode"), requirement.get("delivery_preference")),
		(_("Current setup"), requirement.get("current_situation")),
		(_("Budget"), requirement.get("budget")),
		# A Starter Pack card names the pack bought instead of a description.
		(_("What they need"), requirement.get("description") or requirement.get("looking_for")),
	]
	return [(label, value) for label, value in fields if value]


def _send_new_requirement_email(thread_name, customer, admin, content):
	"""Background worker: sends the new-requirement notification email. No customer: they are
	still anonymous to the partner."""
	recipient = frappe.db.get_value("User", admin, "email") or admin
	customer_name = (customer and frappe.db.get_value("Customer", customer, "customer_name")) or customer or anonymous_company()
	requirement = frappe.parse_json(content) if content else {}
	args = requirement_email_args(requirement, customer_name, thread_name)

	try:
		frappe.sendmail(
			recipients=[recipient],
			subject=args["subject"],
			template="connect_new_requirement",
			args=args,
			now=True,
		)
	except Exception:
		frappe.log_error(title=f"New-requirement email failed for Connect Thread {thread_name}")


def requirement_email_args(requirement: dict, customer_name: str, thread_name: str) -> dict:
	"""What the new-requirement email shows: the card's answers as chips and tiles, and a link
	to the partner's lead."""
	lead = frappe.db.get_value("Partner Lead", {"thread": thread_name}, "name")
	path = f"/connect/leads/{lead}" if lead else f"/connect/messaging?thread={thread_name}"
	return {
		**_requirement_heading(requirement, customer_name),
		"customer_name": customer_name,
		"initials": "".join(word[0] for word in customer_name.split()[:2]).upper(),
		"country": requirement.get("country"),
		"team_size": (requirement.get("company_size") or "").replace("-", "–"),
		"budget": requirement.get("budget"),
		"industries": _as_list(requirement.get("industry")),
		"apps": _as_list(requirement.get("apps")),
		"setup": requirement.get("setup") or [],
		"to_solve": requirement.get("to_solve") or [],
		# Cards sent before setup and to_solve were lists only carry the sentence.
		"current_situation": requirement.get("current_situation"),
		"description": requirement.get("description") or requirement.get("looking_for"),
		"action": {"label": _("View requirement"), "link": frappe.utils.get_url(path)},
	}


def _requirement_heading(requirement: dict, customer_name: str) -> dict:
	if not requirement.get("update"):
		return {
			"subject": _("New requirement from {0}").format(customer_name),
			"tag": _("New requirement"),
			"heading": _("{0} is looking for a partner").format(customer_name),
			"intro": _("They shared a new requirement on Connect. Review the details below and reply if it's a good fit for your team."),
		}
	changes = requirement.get("changes")
	changes = ", ".join(_(change) for change in changes) if isinstance(changes, list) else changes
	return {
		"subject": _("{0} updated their requirements").format(customer_name),
		"tag": _("Requirements updated"),
		"heading": _("{0} updated their requirements").format(customer_name),
		"intro": _("They changed {0} on Connect. Review the details below and update your quote if it no longer fits.").format(changes)
		if changes
		else _("They changed their requirements on Connect. Review the details below and update your quote if it no longer fits."),
	}


def _as_list(value) -> list[str]:
	"""A card answer kept either as a list or as one ", "-joined string."""
	if isinstance(value, list):
		return value
	return [part for part in (value or "").split(", ") if part]


def notify_dm_recipient(doc, method=None):
	"""Live-pushes a new DM to the one other participant in the thread."""
	pair = frappe.db.get_value("Connect DM Thread", doc.dm_thread, ["user_a", "user_b"], as_dict=True)
	if not pair:
		return
	recipient = pair.user_b if pair.user_a == doc.sender else pair.user_a

	if not doc.flags.get("silent"):
		enqueue_create_notification(
			[recipient],
			{
				"type": "Alert",
				"document_type": "Connect DM Thread",
				"document_name": doc.dm_thread,
				"subject": frappe.utils.strip_html(doc.content)[:140],
				"from_user": doc.sender,
				"link": f"/messaging?thread={doc.dm_thread}&type=dm&message={doc.name}",
			},
		)

	payload = {
		"name": doc.name,
		"dm_thread": doc.dm_thread,
		"sender": doc.sender,
		"content": doc.content,
		"is_forwarded": doc.is_forwarded,
		"creation": str(doc.creation),
	}
	frappe.publish_realtime("connect_new_dm_message", payload, user=recipient, after_commit=True)


def notify_dm_message_deleted(doc):
	"""DM counterpart to notify_message_deleted — single fixed recipient, no audience computation."""
	pair = frappe.db.get_value("Connect DM Thread", doc.dm_thread, ["user_a", "user_b"], as_dict=True)
	if not pair:
		return
	recipient = pair.user_b if pair.user_a == doc.sender else pair.user_a
	payload = {"name": doc.name, "dm_thread": doc.dm_thread}
	frappe.publish_realtime("connect_dm_message_deleted", payload, user=recipient, after_commit=True)


def notify_dm_message_edited(doc):
	"""DM counterpart to notify_message_edited."""
	pair = frappe.db.get_value("Connect DM Thread", doc.dm_thread, ["user_a", "user_b"], as_dict=True)
	if not pair:
		return
	recipient = pair.user_b if pair.user_a == doc.sender else pair.user_a
	payload = {"name": doc.name, "dm_thread": doc.dm_thread, "content": doc.content, "is_edited": doc.is_edited}
	frappe.publish_realtime("connect_dm_message_edited", payload, user=recipient, after_commit=True)


def _pin_payload(thread, message_doc, is_pinned):
	"""What a pin/unpin pushes to the other members. Clients refetch the pinned list; the message fields are
	kept for pages that only render a single pinned banner from the event."""
	return {
		"thread": thread,
		"message": message_doc.name,
		"is_pinned": int(is_pinned),
		"pinned_message": message_doc.name if is_pinned else None,
		"sender": message_doc.sender if is_pinned else None,
		"message_type": message_doc.message_type if is_pinned else None,
		"content": message_doc.content if is_pinned else None,
		"file_name": message_doc.file_name if is_pinned else None,
	}


def notify_dm_message_pin_changed(message_doc, actor, is_pinned):
	"""Live-pushes a pin/unpin change to the one other DM participant."""
	pair = frappe.db.get_value("Connect DM Thread", message_doc.dm_thread, ["user_a", "user_b"], as_dict=True)
	if not pair:
		return
	recipient = pair.user_b if pair.user_a == actor else pair.user_a
	frappe.publish_realtime(
		"connect_dm_thread_pin_changed",
		_pin_payload(message_doc.dm_thread, message_doc, is_pinned),
		user=recipient,
		after_commit=True,
	)


def notify_message_pin_changed(message_doc, actor, is_pinned):
	"""Live-pushes a pin/unpin change to every other active thread member."""
	members = frappe.get_all(
		"Connect Thread Member",
		filters={"thread": message_doc.thread, "is_removed": 0, "user": ["!=", actor]},
		pluck="user",
	)
	payload = _pin_payload(message_doc.thread, message_doc, is_pinned)
	for member in members:
		frappe.publish_realtime("connect_thread_pin_changed", payload, user=member, after_commit=True)
