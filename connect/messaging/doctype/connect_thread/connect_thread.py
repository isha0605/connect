# Copyright (c) 2026, Isha and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from connect.auth.invitations import send_thread_invitation
from connect.permissions import _get_partner_admins
from connect.team import clean_email


class ConnectThread(Document):
	def validate(self):
		if not self.is_new():
			# freezing customer/partner stops a partner admin's write access from silently reassigning the thread to another customer
			prev = frappe.db.get_value("Connect Thread", self.name, ["customer", "partner"], as_dict=True)
			if prev and (prev.customer != self.customer or prev.partner != self.partner):
				frappe.throw(_("A thread's customer and partner can't be changed after it's created"))

		# One thread per customer and partner, or with Frappe, one per Starter Pack consultant
		# (see connect.partner.consultants). The consultant may change: an order handed to
		# another consultant takes its thread along.
		existing = frappe.db.exists(
			"Connect Thread",
			{
				"customer": self.customer,
				"partner": self.partner,
				"consultant": self.consultant or ["is", "not set"],
				"name": ["!=", self.name],
			},
		)
		if existing:
			frappe.throw(
				_("A thread between {0} and {1} already exists: {2}").format(
					self.customer, self.partner, existing
				)
			)

		if self.status == "Closed" and not self.closed_on:
			self.closed_on = now_datetime()
		if self.status == "Open":
			self.closed_by = None
			self.closed_on = None

	def on_update(self):
		if self.has_value_changed("status") and self.status == "Closed":
			from connect.partner.chat_sla import fail_open_chat_clock

			fail_open_chat_clock(self.name)

	def post_system_message(self, content: str, customer_content: str | None = None, is_silent: bool = False):
		"""A system line in the thread. With `customer_content`, the customer side reads that
		instead, for a line worded for each side. A silent line rings no bell."""
		message = frappe.get_doc({
			"doctype": "Connect Message",
			"thread": self.name,
			"sender": frappe.session.user,
			"message_type": "System",
			"content": content,
			"customer_content": customer_content,
		})
		message.flags.silent = is_silent
		message.insert(ignore_permissions=True)

	def post_text_message(self, content: str, is_silent: bool = False):
		"""A message from the caller, posted for them by an action they took, such as declining a quote.
		It asks nothing, so it starts no reply clock. A silent message rings no bell."""
		message = frappe.get_doc({
			"doctype": "Connect Message",
			"thread": self.name,
			"sender": frappe.session.user,
			"message_type": "Text",
			"content": content,
		})
		message.flags.starts_no_reply_clock = True
		message.flags.silent = is_silent
		# The action's own permission check already ran; a viewer-only member still gets it posted.
		message.insert(ignore_permissions=True)

	def _authorize_side_admin(self, side, user):
		from connect.permissions import _is_customer_admin, _is_partner_admin

		if side == "Customer":
			return _is_customer_admin(self.customer, user)
		if side == "Partner":
			return _is_partner_admin(self.partner, user)
		frappe.throw(_("Invalid side"))

	def add_member(self, email, side, permission, added_by):
		"""Adds someone to this thread, creating their user account first if it doesn't exist yet.
		Someone removed earlier gets their old row back, so they never have two."""
		email = clean_email(email)
		if not self._authorize_side_admin(side, added_by):
			frappe.throw(_("Only an admin of your own side can add members"), frappe.PermissionError)

		created_user = _ensure_user(email)
		removed = frappe.db.get_value(
			"Connect Thread Member", {"thread": self.name, "user": email, "is_removed": 1}, "name", order_by="creation desc"
		)
		member = frappe.get_doc("Connect Thread Member", removed) if removed else frappe.new_doc("Connect Thread Member")
		member.update({
			"thread": self.name,
			"user": email,
			"side": side,
			"permission": permission,
			"added_by": added_by,
			"added_on": now_datetime(),
			"is_removed": 0,
		})
		# caller was verified as same-side admin above, which satisfies has_thread_member_permission's create rule
		member.save()
		if side == "Customer":
			self._join_customer_team(email)

		self.post_system_message(_("{0} was added to this thread").format(email))
		send_thread_invitation(member)

		return member, created_user

	def _join_customer_team(self, email):
		"""Someone a customer adds to a chat works for that customer: they join its team as a
		Member, so they can connect with other partners too. Anyone already on a company stays there,
		and someone removed from this team stays removed: only the Team page brings them back."""
		from connect.membership import MEMBER
		from connect.permissions import _my_company_membership

		was_on_team = frappe.db.exists("Customer Team Member", {"customer": self.customer, "user": email})
		if was_on_team or _my_company_membership(email)[0]:
			return

		team_member = frappe.new_doc("Customer Team Member")
		team_member.update({"customer": self.customer, "user": email, "access": MEMBER})
		# The thread invitation is the only email they get.
		team_member.flags.skip_invitation = True
		# add_member checked the caller is an admin of this customer, who may add a Member.
		team_member.save(ignore_permissions=True)

	def remove_member(self, member_name, removed_by):
		"""Soft-removes a member from this thread; only an admin of their own side may do this."""
		member_doc = self._member_for_admin(member_name, removed_by, _("Only an admin of your own side can remove members"))
		member_doc.is_removed = 1
		member_doc.save()

		self.post_system_message(_("{0} was removed from this thread").format(member_doc.user))
		return member_doc

	def restore_member(self, member_name, restored_by):
		"""Undoes a removal: the same row comes back with its permission, and no new invitation is
		sent, since the person was only just removed."""
		member_doc = self._member_for_admin(member_name, restored_by, _("Only an admin of your own side can add members back"))
		if not member_doc.is_removed:
			frappe.throw(_("{0} is already in this thread").format(member_doc.user))
		member_doc.is_removed = 0
		member_doc.save()

		self.post_system_message(_("{0} was added back to this thread").format(member_doc.user))
		return member_doc

	def _member_for_admin(self, member_name, user, denied_message):
		"""This thread's member row, after checking `user` is an admin of that member's side."""
		member_doc = frappe.get_doc("Connect Thread Member", member_name)
		if member_doc.thread != self.name:
			frappe.throw(_("Member does not belong to this thread"))
		if not self._authorize_side_admin(member_doc.side, user):
			frappe.throw(denied_message, frappe.PermissionError)
		return member_doc

	def close(self, user):
		"""Closes the thread so no one can send messages; either side's admin may close it."""
		self._check_can_change_status(user)
		if self.status == "Closed":
			frappe.throw(_("This chat is already closed"))

		self.status = "Closed"
		self.closed_by = user
		# _check_can_change_status already authorized this; the generic thread write permission is
		# partner-admin only so a customer admin can't rewrite other thread fields through REST.
		self.save(ignore_permissions=True)

		self.post_system_message(_("Chat closed by {0}").format(user))

	def reopen(self, user):
		"""Reopens a closed thread so members can send messages again."""
		self._check_can_change_status(user)
		if self.status != "Closed":
			frappe.throw(_("This chat is already open"))

		self.status = "Open"
		# Authorized by _check_can_change_status, as in close().
		self.save(ignore_permissions=True)

		self.post_system_message(_("Chat reopened by {0}").format(user))

	def _check_can_change_status(self, user):
		if not (self._authorize_side_admin("Partner", user) or self._authorize_side_admin("Customer", user)):
			frappe.throw(_("Only an admin can close or reopen this chat"), frappe.PermissionError)


def open_contact_thread(customer: str, partner: str, user: str) -> str:
	"""The customer's Contact Partner thread with the partner, created if missing, with the
	user and the partner's admin as members. The customer chose this partner, so the partner
	sees who they are."""
	# Not a Starter Pack consultant's thread with Frappe: those come from the order.
	thread = frappe.db.get_value(
		"Connect Thread", {"customer": customer, "partner": partner, "consultant": ["is", "not set"]}, "name"
	)
	if not thread:
		thread = frappe.get_doc({
			"doctype": "Connect Thread",
			"customer": customer,
			"partner": partner,
		}).insert().name

	ensure_thread_member(thread, user, "Customer", user)

	for owner in _get_partner_admins(partner):
		ensure_thread_member(thread, owner, "Partner", user)
	return thread


def get_or_open_thread(customer: str, partner: str, user: str, consultant: str | None = None) -> str:
	"""The customer's thread with the partner — with Frappe, the one with this consultant —
	reopened if it was closed. Its members are the buyer and, on the partner side, the
	consultant, or the partner's owners when there's no consultant (the thread Contact Partner
	opens)."""
	key = {"customer": customer, "partner": partner, "consultant": consultant or ["is", "not set"]}
	thread = frappe.db.get_value("Connect Thread", key, "name")
	if thread:
		if frappe.db.get_value("Connect Thread", thread, "status") == "Closed":
			doc = frappe.get_doc("Connect Thread", thread)
			doc.status = "Open"
			doc.save(ignore_permissions=True)
	else:
		thread = (
			frappe.get_doc(
				{"doctype": "Connect Thread", "customer": customer, "partner": partner, "consultant": consultant}
			)
			.insert(ignore_permissions=True)
			.name
		)

	ensure_thread_member(thread, user, "Customer", user)
	for partner_user in [consultant] if consultant else _get_partner_admins(partner):
		ensure_partner_member(thread, partner_user, user)
	return thread


def ensure_thread_member(thread: str, user: str, side: str, added_by: str) -> None:
	"""Idempotent: only creates a membership row if this user doesn't already have one."""
	if not frappe.db.exists("Connect Thread Member", {"thread": thread, "user": user}):
		frappe.get_doc({
			"doctype": "Connect Thread Member",
			"thread": thread,
			"user": user,
			"side": side,
			"permission": "Write",
			"added_by": added_by,
		}).insert(ignore_permissions=True)


def ensure_partner_member(thread: str, member: str, added_by: str) -> None:
	"""Add someone to a thread's partner side, or bring them back if they'd been removed."""
	row = frappe.db.get_value("Connect Thread Member", {"thread": thread, "user": member}, ["name", "is_removed"], as_dict=True)
	if not row:
		ensure_thread_member(thread, member, "Partner", added_by)
	elif row.is_removed:
		frappe.db.set_value("Connect Thread Member", row.name, {"is_removed": 0, "removed_on": None})


def remove_partner_member(thread: str, member: str) -> None:
	row = frappe.db.get_value("Connect Thread Member", {"thread": thread, "user": member, "is_removed": 0}, "name")
	if row:
		frappe.db.set_value("Connect Thread Member", row, {"is_removed": 1, "removed_on": now_datetime()})


def _ensure_user(email: str) -> bool:
	"""Creates a website account for someone new to Connect. Whether one was made."""
	if frappe.db.exists("User", email):
		return False
	frappe.get_doc({
		"doctype": "User",
		"email": email,
		"first_name": email.split("@")[0],
		"user_type": "Website User",
		"send_welcome_email": 0,
	}).insert(ignore_permissions=True)
	return True
