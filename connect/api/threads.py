import frappe
from frappe import _

from connect.membership import FULL_ACCESS
from connect.notifications import _message_preview_text
from connect.messaging.doctype.connect_thread_member.connect_thread_member import get_unread_counts, mark_read
from connect.permissions import (
	_check_can_read,
	_visible_message_filters,
)

# The newest messages a thread opens with, as the Messages page has always loaded them.
THREAD_MESSAGE_LIMIT = 200
THREAD_MESSAGE_FIELDS = [
	"name", "thread", "sender", "message_type", "content", "attachment", "file_name", "file_type",
	"file_size", "is_edited", "creation", "reply_to", "is_forwarded", "customer_content",
]


@frappe.whitelist()
def add_thread_member(thread, email, side, permission="Write"):
	"""Thin API entry; the add rules and user-creation live on Connect Thread."""
	thread_doc = frappe.get_doc("Connect Thread", thread)
	member, created_user = thread_doc.add_member(email, side, permission, frappe.session.user)
	return {"member": member.name, "created_user": created_user}


@frappe.whitelist()
def remove_thread_member(thread, member):
	"""Thin API entry; only a same-side admin may remove, enforced on Connect Thread."""
	thread_doc = frappe.get_doc("Connect Thread", thread)
	member_doc = thread_doc.remove_member(member, frappe.session.user)
	return {"removed": member_doc.user}


@frappe.whitelist()
def close_thread(thread):
	"""Thin API entry; the admin-only rule lives on Connect Thread."""
	thread_doc = frappe.get_doc("Connect Thread", thread)
	thread_doc.close(frappe.session.user)
	return {"status": thread_doc.status}


@frappe.whitelist()
def reopen_thread(thread):
	"""Thin API entry; the admin-only rule lives on Connect Thread."""
	thread_doc = frappe.get_doc("Connect Thread", thread)
	thread_doc.reopen(frappe.session.user)
	return {"status": thread_doc.status}


@frappe.whitelist()
def get_requirement_snapshot():
	from connect.customer.doctype.requirement.requirement import get_requirement_snapshot
	return get_requirement_snapshot()


@frappe.whitelist()
def make_thread_admin(thread, member):
	"""Thin API entry; admin-transfer rules live on Connect Thread Member."""
	member_doc = frappe.get_doc("Connect Thread Member", member)
	if member_doc.thread != thread:
		frappe.throw(_("Member does not belong to this thread"))
	member_doc.make_admin(frappe.session.user)
	return {"new_admin": member_doc.user}


@frappe.whitelist()
def get_thread_admins(thread):
	"""Returns each Owner and Admin of the thread's partner and customer as {side: {user: access}},
	for the member list's role badge."""
	user = frappe.session.user
	_check_can_read(thread, user)

	thread_doc = frappe.db.get_value("Connect Thread", thread, ["customer", "partner"], as_dict=True)
	if not thread_doc:
		frappe.throw(_("Thread not found"))

	customer_roles = _get_company_roles("Customer Team Member", "customer", thread_doc.customer)
	partner_roles = _get_company_roles("Connect Partner Member", "partner", thread_doc.partner)
	return {"Partner": partner_roles, "Customer": customer_roles}


def _get_company_roles(doctype: str, company_field: str, company: str) -> dict[str, str]:
	# Read without permission checks: the caller passed _check_can_read for a thread of this company.
	rows = frappe.get_all(
		doctype,
		filters={company_field: company, "access": ["in", FULL_ACCESS], "is_removed": 0},
		fields=["user", "access"],
	)
	return {row.user: row.access for row in rows}


@frappe.whitelist()
def get_thread_member_profiles(thread):
	"""Returns name and photo for everyone who's ever been a thread member, for the sender hover card in chat."""
	user = frappe.session.user
	_check_can_read(thread, user)

	# Read without permission checks: _check_can_read has scoped the thread.
	emails = list(set(frappe.get_all("Connect Thread Member", filters={"thread": thread}, pluck="user")))
	if not emails:
		return []
	return frappe.get_all("User", filters={"name": ["in", emails]}, fields=["name", "full_name", "user_image"])


@frappe.whitelist()
def get_thread_messages(thread):
	"""The thread's messages, newest first, as the caller may see them: a removed member up to
	their removal."""
	user = frappe.session.user
	_check_can_read(thread, user)

	# Read without permission checks: scoped to the thread and the caller's membership.
	return frappe.get_all(
		"Connect Message",
		filters=_visible_message_filters(thread, user),
		fields=THREAD_MESSAGE_FIELDS,
		order_by="creation desc",
		limit=THREAD_MESSAGE_LIMIT,
	)


@frappe.whitelist()
def get_thread_members(thread):
	"""The thread's roster."""
	user = frappe.session.user
	_check_can_read(thread, user)

	members = frappe.get_all(
		"Connect Thread Member",
		filters={"thread": thread},
		fields=["name", "user", "side", "permission", "is_removed"],
		order_by="creation asc",
	)
	mark_invited(members)
	return members


def mark_invited(members: list) -> None:
	"""Invited until they first sign in, as on the Team page."""
	signed_in = set(
		frappe.get_all(
			"User",
			filters={"name": ["in", [m.user for m in members]], "last_login": ["is", "set"]},
			pluck="name",
		)
	)
	for member in members:
		member.is_invited = member.user not in signed_in


@frappe.whitelist()
def get_my_threads():
	"""Returns the sidebar thread list with a last-message preview and unread count, scoped to what the caller can still see."""
	user = frappe.session.user
	threads = frappe.get_list(
		"Connect Thread",
		fields=[
			"name", "customer", "partner", "consultant", "status", "creation",
			"last_message_at", "last_message_preview", "last_message_sender", "last_message",
		],
		order_by="last_message_at desc, creation desc",
		limit_page_length=100,
	)
	if not threads:
		return []

	unread_counts = get_unread_counts([t.name for t in threads], user)
	customer_previews = _customer_previews(threads, user)
	partner_logos = {
		p.name: p.logo_icon or p.logo
		for p in frappe.get_all(
			"Partner",
			filters={"name": ["in", [t.partner for t in threads]]},
			fields=["name", "logo", "logo_icon"],
		)
	}
	# the partner side sees the customer by name; a Customer's ID can be a number series (CUST-00069)
	customer_names = {
		c.name: c.customer_name
		for c in frappe.get_all(
			"Customer", filters={"name": ["in", list({t.customer for t in threads})]}, fields=["name", "customer_name"]
		)
	}
	# a Starter Pack thread with Frappe is with one of its consultants: shown by the consultant's name alone
	consultants = {
		c.name: c
		for c in frappe.get_all(
			"Frappe Consultant",
			filters={"name": ["in", [t.consultant for t in threads if t.consultant]]},
			fields=["name", "full_name", "photo"],
		)
	} if any(t.consultant for t in threads) else {}
	# last sender can be any member (unlike a DM's fixed pair), so the sidebar preview needs a server-side name lookup
	sender_names = {
		u.name: u.full_name
		for u in frappe.get_all(
			"User", filters={"name": ["in", [t.last_message_sender for t in threads if t.last_message_sender]]},
			fields=["name", "full_name"],
		)
	}

	result = []
	for t in threads:
		result.append({
			"name": t.name,
			"customer": t.customer,
			"customer_name": customer_names.get(t.customer),
			"partner": t.partner,
			"partner_logo": partner_logos.get(t.partner),
			"consultant": t.consultant,
			"consultant_name": consultants[t.consultant].full_name if t.consultant in consultants else None,
			"consultant_photo": consultants[t.consultant].photo if t.consultant in consultants else None,
			"status": t.status,
			"creation": t.creation,
			"last_message": customer_previews.get(t.name) or t.last_message_preview or "",
			"last_message_at": t.last_message_at or t.creation,
			"last_message_sender": t.last_message_sender,
			"last_message_sender_name": sender_names.get(t.last_message_sender),
			"unread_count": unread_counts.get(t.name, 0),
		})

	return result


def _customer_previews(threads: list, user: str) -> dict[str, str]:
	"""The customer side's preview where the last message is a system line worded for them."""
	on_customer_side = set(
		frappe.get_all(
			"Connect Thread Member",
			filters={"thread": ["in", [t.name for t in threads]], "user": user, "side": "Customer"},
			pluck="thread",
		)
	)
	last_messages = [t.last_message for t in threads if t.name in on_customer_side and t.last_message]
	if not last_messages:
		return {}
	# Cut like every other preview (see _message_preview_text).
	return {
		message.thread: _message_preview_text({"content": message.customer_content})
		for message in frappe.get_all(
			"Connect Message",
			filters={"name": ["in", last_messages], "customer_content": ["is", "set"]},
			fields=["thread", "customer_content"],
		)
	}


@frappe.whitelist()
def mark_thread_read(thread):
	"""Thin API entry; the read-state rules live on Connect Thread Member."""
	mark_read(thread, frappe.session.user)


@frappe.whitelist()
def restore_thread_member(thread, member):
	"""Thin API entry for undoing a removal; the same-side admin rule lives on Connect Thread."""
	thread_doc = frappe.get_doc("Connect Thread", thread)
	member_doc = thread_doc.restore_member(member, frappe.session.user)
	return {"restored": member_doc.user}
