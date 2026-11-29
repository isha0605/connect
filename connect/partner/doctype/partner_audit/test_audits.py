# Copyright (c) 2026, Isha and Contributors
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from connect.customer.doctype.customer_project.test_hiring import make_partner, make_partner_admin
from connect.customer.doctype.project_quote.test_leads import make_member
from connect.partner.doctype.partner_audit.audits import get_my_audit_report, my_audits
from connect.partner.doctype.partner_audit.test_partner_audit import ADMIN, AUDITOR, PARTNER, make_audit, make_auditor
from connect.partner.doctype.partner_non_conformance.test_partner_non_conformance import raise_on

SALES = "audit.sales@example.test"
OTHER_PARTNER = "_Test Other Audit Partner"
OTHER_OWNER = "other.audit.owner@example.test"


def completed_audit(partner: str = PARTNER, days_ago: int = 10) -> "frappe.model.document.Document":
	audit = make_audit(partner=partner)
	audit.update({"status": "Completed", "audit_date": add_days(today(), -days_ago), "conducted_by": AUDITOR})
	return audit.save()


class IntegrationTestMyAudits(IntegrationTestCase):
	"""The partner's Audits page: its own audits and findings, for Owners and Admins only."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(frappe.db.rollback)
		for partner, owner in ((PARTNER, ADMIN), (OTHER_PARTNER, OTHER_OWNER)):
			make_partner(partner)
			make_partner_admin(partner, owner)
		make_member(PARTNER, SALES)
		make_auditor()

	def test_an_owner_sees_their_audits_newest_first_with_findings(self):
		older = completed_audit(days_ago=400)
		newer = completed_audit(days_ago=10)
		finding = raise_on(newer.name, department="Support")
		completed_audit(partner=OTHER_PARTNER)

		frappe.set_user(ADMIN)
		audits = my_audits()

		self.assertEqual([audit["name"] for audit in audits], [newer.name, older.name])
		self.assertEqual(audits[0]["auditor"], frappe.db.get_value("User", AUDITOR, "full_name"))
		self.assertEqual([row.name for row in audits[0]["non_conformances"]], [finding.name])
		self.assertEqual(audits[0]["non_conformances"][0].department, "Support")
		self.assertEqual(audits[1]["non_conformances"], [])
		self.assertFalse(audits[0]["has_report"])

	def test_only_owners_and_admins_see_audits(self):
		completed_audit()

		for user in (SALES, "Guest"):
			frappe.set_user(user)
			self.assertRaises(frappe.PermissionError, my_audits)

	def test_a_report_downloads_only_for_its_own_partner(self):
		audit = completed_audit()
		report = frappe.get_doc(
			{"doctype": "File", "file_name": "audit-report.txt", "content": b"report", "is_private": 1}
		).insert(ignore_permissions=True)
		audit.db_set("audit_report", report.file_url)
		no_report = completed_audit(days_ago=20)

		frappe.set_user(ADMIN)
		get_my_audit_report(audit.name)
		self.assertEqual(frappe.local.response.filename, "audit-report.txt")
		self.assertEqual(frappe.safe_decode(frappe.local.response.filecontent), "report")
		self.assertRaises(frappe.DoesNotExistError, get_my_audit_report, no_report.name)

		frappe.set_user(OTHER_OWNER)
		self.assertRaises(frappe.DoesNotExistError, get_my_audit_report, audit.name)
