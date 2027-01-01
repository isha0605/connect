# Copyright (c) 2026, Isha and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from connect.partner.doctype.connect_partner_member.connect_partner_member import CUSTOMER_ACCESS
from connect.partner.doctype.partner_customer.details import LEAD_FIELDS, picked_packs
from connect.permissions import _has_partner_access


# Waiting for the team to approve linking the customer's Frappe Cloud account.
AWAITING_APPROVAL = "Awaiting approval"


class PartnerCustomer(Document):
	"""A customer a partner works with. A Connect customer becomes one when the partner accepts
	their hire request. They start as Awaiting approval, and Onboarding once the team approves
	the link. One per partner and customer."""

	def validate(self):
		if self.assigned_to and self.has_value_changed("assigned_to"):
			if not _has_partner_access(self.partner, self.assigned_to, CUSTOMER_ACCESS):
				frappe.throw(_("{0} can't look after customers on your team.").format(self.assigned_to))
		if not self.is_new() and self.has_value_changed("stage"):
			self._validate_stage_change()

	def on_update(self):
		if not self.has_value_changed("stage"):
			return
		from connect.customer.doctype.customer_project import going_live

		if self.stage == "Live":
			going_live.mark_projects_live(self)
		elif self.get_doc_before_save() and self.get_doc_before_save().stage == "Live":
			going_live.unmark_projects_live(self)

	def is_linked(self) -> bool:
		return self.stage != AWAITING_APPROVAL

	def _validate_stage_change(self):
		"""A link is approved once, into Onboarding, and never taken back to Awaiting approval."""
		before = self.get_doc_before_save().stage
		if self.stage == AWAITING_APPROVAL:
			frappe.throw(_("A linked customer can't go back to Awaiting approval."))
		if before == AWAITING_APPROVAL:
			if self.stage != "Onboarding":
				frappe.throw(_("Approve the link first: the customer starts at Onboarding."))
			self.linked_on = now_datetime()


def add_won_customer(quote) -> str:
	"""The partner's customer record for the customer whose lead they just won, made the first
	time. A customer who hires them again keeps the record they already have; one that was Live
	goes back to Onboarding, since the new project still has to be built and marked live."""
	customer = frappe.db.get_value("Connect Thread", quote.thread, "customer")
	existing = frappe.db.get_value("Partner Customer", {"partner": quote.partner, "customer": customer}, "name")
	# Who worked the lead, and what they recorded on it.
	lead = quote.lead and frappe.db.get_value(
		"Partner Lead", quote.lead, ["assigned_to", *LEAD_FIELDS], as_dict=True
	)
	if lead:
		lead.starter_packs = [{"starter_pack": key} for key in picked_packs("Partner Lead", quote.lead)]
	if existing:
		_win_back(frappe.get_doc("Partner Customer", existing), lead or {})
		return existing
	# A system step on the partner accepting the hire; neither side writes this record directly.
	return (
		frappe.get_doc(
			{
				"doctype": "Partner Customer",
				"partner": quote.partner,
				"customer": customer,
				"stage": AWAITING_APPROVAL,
				"source": "Connect",
				**(lead or {}),
				"quote": quote.name,
				"project": quote.customer_project,
				"converted_on": now_datetime(),
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


def _win_back(record, lead: dict) -> None:
	"""A customer hiring again: what's new on this lead fills the gaps in their record, and a
	Live one goes back to Onboarding."""
	gaps = {field: lead[field] for field in (*LEAD_FIELDS, "starter_packs") if lead.get(field) and not record.get(field)}
	record.update(gaps)
	if record.stage == "Live":
		record.stage = "Onboarding"
	elif not gaps:
		return
	# A system step on the partner accepting the hire; Activity reads the Version history.
	record.save(ignore_permissions=True, ignore_version=False)
