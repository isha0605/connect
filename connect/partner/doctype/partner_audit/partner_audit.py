# Copyright (c) 2026, Isha and Contributors
# See license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_url_to_form, getdate, today
from frappe.utils.user import get_users_with_role

from connect.roles import PARTNER_MANAGER_ROLE

# An audit in these states has a date fixed for it.
DATED_STATUSES = ("Scheduled", "In Progress", "Completed")
# A partner can't ask for another audit while one of these is still to come.
OPEN_STATUSES = ("Requested", "Scheduled", "In Progress")


class PartnerAudit(Document):
	"""An audit Frappe runs on a partner. Its non-conformances are separate records that link here."""

	def before_insert(self):
		# An audit copied from Press keeps the dates and tier it had there.
		self.requested_on = self.requested_on or today()
		self.partner_tier = self.partner_tier or frappe.db.get_value("Partner", self.partner, "tier")

	def validate(self):
		# A migrated audit keeps the state its source site left it in, even one Connect wouldn't allow.
		if frappe.flags.in_data_migration:
			return
		if self.is_new() and self.status == "Requested" and not self.press_name:
			self._check_proposed_date()
			self._check_no_open_audit()
		if self.status in DATED_STATUSES and not self.audit_date:
			frappe.throw(_("Set the audit date before marking the audit {0}.").format(_(self.status)))
		if self.status == "Completed" and not self.conducted_by:
			frappe.throw(_("Set who conducted the audit before marking it Completed."))

	def after_insert(self):
		if self.status == "Requested" and not self.press_name and not frappe.flags.in_data_migration:
			self._email_request()

	def on_update(self):
		if self.has_value_changed("conducted_by") or self.has_value_changed("audit_date"):
			self._update_non_conformances()

	def _check_proposed_date(self):
		if not self.proposed_audit_date or getdate(self.proposed_audit_date) <= getdate(today()):
			frappe.throw(_("Pick a proposed audit date after today."))

	def _check_no_open_audit(self):
		if frappe.db.exists("Partner Audit", {"partner": self.partner, "status": ["in", OPEN_STATUSES]}):
			frappe.throw(_("An audit for this partner is already requested or scheduled."))

	def _email_request(self):
		frappe.sendmail(
			recipients=get_audit_staff(self.partner),
			subject=_("{0} asked for an audit").format(self.partner_name or self.partner),
			template="connect_notice",
			args={
				"tag": _("Partner audit"),
				"heading": _("{0} asked for an audit").format(self.partner_name or self.partner),
				"rows": [
					(_("Mode"), _(self.mode_of_audit or "Online")),
					(_("Proposed date"), frappe.format(self.proposed_audit_date, "Date")),
				],
				"action": {"label": _("Schedule it"), "link": get_url_to_form(self.doctype, self.name)},
			},
			reference_doctype=self.doctype,
			reference_name=self.name,
		)

	def _update_non_conformances(self):
		"""Its non-conformances show the auditor and date fetched from the audit; keep them in step."""
		NonConformance = frappe.qb.DocType("Partner Non Conformance")
		(
			frappe.qb.update(NonConformance)
			.set(NonConformance.auditor, self.conducted_by)
			.set(NonConformance.audit_date, self.audit_date)
			.where(NonConformance.partner_audit == self.name)
			.run()
		)


def get_audit_staff(partner: str, auditor: str | None = None) -> list[str]:
	"""Who hears about a partner's audit work: the auditor when there is one, else the staff looking
	after the partner, else everyone with the Partner Manager role."""
	if auditor and frappe.db.get_value("User", auditor, "enabled"):
		return [auditor]

	from connect.partner.doctype.partner.partner import get_partner_managers

	managers = [row.email for row in get_partner_managers(partner)]
	return managers or get_users_with_role(PARTNER_MANAGER_ROLE)
