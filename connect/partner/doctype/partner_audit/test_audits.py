# Copyright (c) 2026, Isha and Contributors
# See license.txt

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from connect.customer.doctype.customer_project.test_hiring import make_partner, make_partner_admin
from connect.customer.doctype.project_quote.test_leads import make_member
from connect.partner.doctype.partner_audit.audits import (
	answer_non_conformance,
	get_my_answer_evidence,
	get_my_audit_report,
	my_audits,
	request_audit,
)
from connect.partner.doctype.partner_audit.test_partner_audit import ADMIN, AUDITOR, PARTNER, make_audit, make_auditor
from connect.partner.doctype.partner_non_conformance.test_partner_non_conformance import raise_on

SALES = "audit.sales@example.test"
OTHER_PARTNER = "_Test Other Audit Partner"
OTHER_OWNER = "other.audit.owner@example.test"


def completed_audit(partner: str = PARTNER, days_ago: int = 10) -> "frappe.model.document.Document":
	audit = make_audit(partner=partner)
	audit.update({"status": "Completed", "audit_date": add_days(today(), -days_ago), "conducted_by": AUDITOR})
	return audit.save()


def upload_as(user: str, content: bytes = b"evidence") -> str:
	frappe.set_user(user)
	file = frappe.get_doc({"doctype": "File", "file_name": "evidence.txt", "content": content, "is_private": 1})
	return file.insert(ignore_permissions=True).file_url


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


class IntegrationTestAnswersAndRequests(IntegrationTestCase):
	"""What a partner's Owners and Admins send back: answers to findings, and requests for audits."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(frappe.db.rollback)
		self.sendmail = patch("frappe.sendmail").start()
		self.addCleanup(patch.stopall)
		for partner, owner in ((PARTNER, ADMIN), (OTHER_PARTNER, OTHER_OWNER)):
			make_partner(partner)
			make_partner_admin(partner, owner)
		make_member(PARTNER, SALES)
		make_auditor()
		frappe.db.delete("Partner Audit", {"partner": ["in", [PARTNER, OTHER_PARTNER]]})
		self.finding = raise_on(completed_audit().name)

	def test_an_answer_is_saved_with_its_evidence_and_the_auditor_is_emailed(self):
		evidence = upload_as(ADMIN)
		answer_non_conformance(self.finding.name, "  We added SLAs to leads.  ", evidence)

		self.finding.reload()
		self.assertEqual(self.finding.status, "WIP")
		self.assertEqual(len(self.finding.answers), 1)
		self.assertEqual(self.finding.answers[0].note, "We added SLAs to leads.")
		self.assertEqual(self.finding.answers[0].answered_by, ADMIN)
		self.assertEqual(
			frappe.db.get_value("File", {"file_url": evidence}, "attached_to_name"), self.finding.name
		)
		self.assertEqual(self.sendmail.call_args.kwargs["recipients"], [AUDITOR])

		answer = my_audits()[0]["non_conformances"][0]["answers"][0]
		self.assertEqual(answer["note"], "We added SLAs to leads.")
		get_my_answer_evidence(answer["name"])
		self.assertEqual(frappe.safe_decode(frappe.local.response.filecontent), "evidence")

	def test_an_answer_needs_a_note_an_open_finding_and_the_callers_own_file(self):
		frappe.set_user(ADMIN)
		self.assertRaises(frappe.ValidationError, answer_non_conformance, self.finding.name, "  ")

		someone_elses = upload_as(OTHER_OWNER)
		frappe.set_user(ADMIN)
		self.assertRaises(frappe.ValidationError, answer_non_conformance, self.finding.name, "Done", someone_elses)

		frappe.set_user("Administrator")
		self.finding.reload()
		self.finding.db_set("status", "Closed")
		frappe.set_user(ADMIN)
		self.assertRaises(frappe.ValidationError, answer_non_conformance, self.finding.name, "Done")

	def test_only_the_partners_owners_and_admins_answer_or_see_evidence(self):
		frappe.set_user(ADMIN)
		answer_non_conformance(self.finding.name, "Done", upload_as(ADMIN))
		answer = frappe.get_doc("Partner Non Conformance", self.finding.name).answers[0].name

		frappe.set_user(OTHER_OWNER)
		self.assertRaises(frappe.DoesNotExistError, answer_non_conformance, self.finding.name, "Done")
		self.assertRaises(frappe.DoesNotExistError, get_my_answer_evidence, answer)

		frappe.set_user(SALES)
		self.assertRaises(frappe.PermissionError, answer_non_conformance, self.finding.name, "Done")
		self.assertRaises(frappe.PermissionError, request_audit, add_days(today(), 30), "Online")

	def test_a_request_creates_a_requested_audit_one_at_a_time_and_emails_staff(self):
		frappe.set_user(ADMIN)
		self.assertRaises(frappe.ValidationError, request_audit, today(), "Online")

		name = request_audit(add_days(today(), 30), "Hybrid")
		audit = frappe.db.get_value("Partner Audit", name, ["partner", "status", "mode_of_audit"], as_dict=True)
		self.assertEqual((audit.partner, audit.status, audit.mode_of_audit), (PARTNER, "Requested", "Hybrid"))
		self.assertTrue(self.sendmail.called)

		self.assertRaises(frappe.ValidationError, request_audit, add_days(today(), 60), "Online")
