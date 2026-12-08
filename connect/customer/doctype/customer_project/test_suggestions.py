# Copyright (c) 2026
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase

from connect.customer.doctype.customer_project.customer_project import (
	create_project,
	start_project_with_partner,
	update_requirements,
)
from connect.customer.doctype.customer_project.suggestions import list_suggested_partners, set_partner_hidden
from connect.customer.doctype.customer_project.test_hiring import PROJECT_ANSWERS, make_buyer
from connect.customer.doctype.customer_project.test_questions import (
	BUYER,
	COMPANY,
	MATCHING,
	make_matching_partner,
)

OTHER_BUYER = "suggestions.other.buyer@example.test"
OTHER_COMPANY = "_Test Suggestions Other Co"
UNOFFERED_APP = "_Test Suggestions Unoffered App"
OTHER_INDUSTRY_PARTNER = "_Test Suggestions Other Industry Partner"


class TestSuggestedPartners(IntegrationTestCase):
	"""A new project suggests the partners it matches; the customer contacts the ones they pick,
	one at a time, and can hide the rest."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(frappe.db.rollback)
		make_buyer(BUYER, COMPANY)
		make_matching_partner()
		self.project = self.as_buyer(create_project, PROJECT_ANSWERS)["name"]

	def as_buyer(self, method, *args, user=BUYER, **kwargs):
		frappe.set_user(user)
		try:
			return method(*args, **kwargs)
		finally:
			frappe.set_user("Administrator")

	def suggested(self):
		return {row["partner"]: row for row in self.as_buyer(list_suggested_partners, self.project)}

	def test_a_matching_partner_is_suggested_until_contacted(self):
		self.assertIn(MATCHING, self.suggested())

		self.as_buyer(start_project_with_partner, MATCHING, self.project, note="Can we talk this week?")

		self.assertNotIn(MATCHING, self.suggested())
		quote = frappe.get_doc("Project Quote", {"customer_project": self.project, "partner": MATCHING})
		messages = frappe.get_all(
			"Connect Message", filters={"thread": quote.thread}, fields=["message_type", "content"], order_by="creation asc"
		)
		self.assertEqual([m.message_type for m in messages[-2:]], ["Requirement", "Text"])
		self.assertEqual(messages[-1].content, "Can we talk this week?")
		self.assertEqual(frappe.db.get_value("Customer Project", self.project, "status"), "Shared")

	def test_a_project_no_partner_fully_matches_still_gets_suggestions(self):
		frappe.get_doc({"doctype": "App", "title": UNOFFERED_APP}).insert(ignore_permissions=True)
		project = frappe.get_doc("Customer Project", self.project)
		project.set("apps", [{"app": UNOFFERED_APP}])
		project.save(ignore_permissions=True)

		self.assertIn(MATCHING, self.suggested())

	def test_close_matches_show_from_the_start_after_the_exact_ones(self):
		make_matching_partner(OTHER_INDUSTRY_PARTNER)
		partner = frappe.get_doc("Partner", OTHER_INDUSTRY_PARTNER)
		partner.set("industries", [{"industry": frappe.get_all("Industry", filters={"name": ["!=", "Retail"]}, pluck="name", limit=1)[0]}])
		partner.save(ignore_permissions=True)

		self.assertEqual(list(self.suggested())[:2], [MATCHING, OTHER_INDUSTRY_PARTNER])

	def test_a_hidden_partner_stays_listed_as_hidden(self):
		self.as_buyer(set_partner_hidden, self.project, MATCHING, True)
		self.assertTrue(self.suggested()[MATCHING]["hidden"])

		self.as_buyer(set_partner_hidden, self.project, MATCHING, False)
		self.assertFalse(self.suggested()[MATCHING]["hidden"])

	def test_a_contacted_partner_cannot_be_hidden(self):
		self.as_buyer(start_project_with_partner, MATCHING, self.project)
		with self.assertRaisesRegex(frappe.ValidationError, "already has your requirements"):
			self.as_buyer(set_partner_hidden, self.project, MATCHING, True)

	def test_someone_else_cannot_see_the_suggestions(self):
		make_buyer(OTHER_BUYER, OTHER_COMPANY)
		with self.assertRaises(frappe.PermissionError):
			self.as_buyer(list_suggested_partners, self.project, user=OTHER_BUYER)

	def test_editing_a_draft_sends_nothing(self):
		result = self.as_buyer(update_requirements, self.project, {"budget": "Over ₹40 lakh", "timeline": "Live in 3 months"})

		self.assertEqual(result["update_sent_to"], 0)
		self.assertEqual((result["budget"], result["timeline"]), ("Over ₹40 lakh", "Live in 3 months"))
		self.assertFalse(frappe.db.exists("Project Quote", {"customer_project": self.project}))
