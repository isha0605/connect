import unittest

import frappe
from frappe.tests import IntegrationTestCase


INSIGHTS_USER_ROLE = "Insights User"
VIEWER = "insights.viewer@example.test"
AUTHOR = "insights.author@example.test"
BUILT_DOCTYPES = ("Insights Workbook", "Insights Query v3", "Insights Chart v3", "Insights Dashboard v3")


@unittest.skipUnless("insights" in frappe.get_installed_apps(), "Insights is not installed")
class TestInsightsViewers(IntegrationTestCase):
	"""With Connect's fixtures synced, an Insights User only views dashboards and never reaches
	the Desk; an Insights Admin still builds them."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(frappe.db.rollback)
		self.viewer = make_user(VIEWER, INSIGHTS_USER_ROLE)
		make_user(AUTHOR, "Insights Admin")

	def test_a_viewer_reads_but_cannot_build_or_share(self):
		for doctype in BUILT_DOCTYPES:
			with self.subTest(doctype):
				self.assertTrue(frappe.has_permission(doctype, "read", user=VIEWER))
				for right in ("create", "write", "delete", "share"):
					self.assertFalse(frappe.has_permission(doctype, right, user=VIEWER), right)

	def test_an_admin_still_builds(self):
		for doctype in BUILT_DOCTYPES:
			with self.subTest(doctype):
				self.assertTrue(frappe.has_permission(doctype, "create", user=AUTHOR))

	def test_a_viewer_has_no_desk(self):
		self.assertEqual(self.viewer.user_type, "Website User")


def make_user(email, role):
	if not frappe.db.exists("User", email):
		frappe.get_doc({"doctype": "User", "email": email, "first_name": email.split("@")[0]}).insert(
			ignore_permissions=True
		)
	user = frappe.get_doc("User", email)
	user.add_roles(role)
	return frappe.get_doc("User", email)

