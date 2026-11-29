# Copyright (c) 2026, Isha and Contributors
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase

from connect.customer.doctype.customer_project.customer_project import is_partner_reviewed
from connect.customer.doctype.customer_project.test_hiring import (
	complete_a_project,
	make_buyer,
	make_partner,
	make_partner_admin,
)
from connect.partner.doctype.review_request.test_review_request import make_reviewer
from connect.partner.doctype.partner_review.partner_review import get_my_review_for_partner, submit_partner_review

PARTNER = "_Test Review Partner"


class TestWhoReviews(IntegrationTestCase):
	"""Any customer reviews a partner; the review says whether Connect knows they worked together."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(frappe.set_user, "Administrator")
		make_partner(PARTNER)
		self.buyer = make_buyer("review.buyer@example.test", "_Test Review Buyer Co")

	def test_a_guest_cannot_review(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			submit_partner_review(PARTNER, 5)

	def test_a_stranger_reviews_unverified(self):
		frappe.set_user(self.buyer)
		review = submit_partner_review(PARTNER, 5)
		frappe.set_user("Administrator")

		self.assertEqual(frappe.db.get_value("Partner Review", review["name"], "verification"), "Not verified")

	def test_a_hire_alone_does_not_verify(self):
		frappe.get_doc(
			{"doctype": "Partner Customer", "partner": PARTNER, "customer": "_Test Review Buyer Co", "source": "Connect"}
		).insert(ignore_permissions=True)
		complete_a_project(self.buyer, PARTNER, status="Hired")

		frappe.set_user(self.buyer)
		review = submit_partner_review(PARTNER, 5)
		frappe.set_user("Administrator")

		self.assertEqual(frappe.db.get_value("Partner Review", review["name"], "verification"), "Not verified")

	def test_a_user_without_a_customer_company_reviews_unverified(self):
		frappe.set_user(make_reviewer("review.staff.user@example.test"))
		review = submit_partner_review(PARTNER, 3)
		frappe.set_user("Administrator")

		self.assertEqual(
			frappe.db.get_value("Partner Review", review["name"], ["customer", "verification"]), (None, "Not verified")
		)

	def test_a_partner_cannot_review_itself_but_can_review_others(self):
		member = make_partner_admin(PARTNER, "review.own.partner@example.test", access="Member")
		other = make_partner("_Test Other Review Partner")

		frappe.set_user(member)
		self.assertTrue(get_my_review_for_partner(PARTNER)["is_own_partner"])
		with self.assertRaises(frappe.PermissionError):
			submit_partner_review(PARTNER, 5)
		self.assertFalse(get_my_review_for_partner(other)["is_own_partner"])
		submit_partner_review(other, 4)
		frappe.set_user("Administrator")

		self.assertEqual(frappe.db.count("Partner Review", {"partner": PARTNER}), 0)

	def test_a_removed_member_can_review_their_old_partner(self):
		member = make_partner_admin(PARTNER, "review.former.member@example.test", access="Member")
		frappe.db.set_value("Connect Partner Member", {"partner": PARTNER, "user": member}, "is_removed", 1)

		frappe.set_user(member)
		submit_partner_review(PARTNER, 2)
		frappe.set_user("Administrator")

		self.assertEqual(frappe.db.count("Partner Review", {"partner": PARTNER}), 1)

	def test_a_customer_who_completed_a_project_with_the_partner_is_verified(self):
		project = complete_a_project(self.buyer, PARTNER)
		self.assertFalse(is_partner_reviewed(project))

		frappe.set_user(self.buyer)
		self.assertFalse(get_my_review_for_partner(PARTNER)["has_reviewed"])
		review = submit_partner_review(PARTNER, 5)
		self.assertTrue(get_my_review_for_partner(PARTNER)["has_reviewed"])
		frappe.set_user("Administrator")

		self.assertEqual(frappe.db.get_value("Partner Review", review["name"], "verification"), "Hired on Connect")
		self.assertTrue(is_partner_reviewed(project))

	def test_anyone_reviews_as_often_as_they_like(self):
		frappe.set_user(self.buyer)
		submit_partner_review(PARTNER, 5, headline="Great work")
		submit_partner_review(PARTNER, 3, headline="Slower second phase")
		frappe.set_user("Administrator")
		teammate = make_buyer("review.teammate@example.test", "_Test Review Buyer Co")

		frappe.set_user(teammate)
		submit_partner_review(PARTNER, 1, headline="Not great")
		frappe.set_user("Administrator")

		self.assertEqual(frappe.db.count("Partner Review", {"partner": PARTNER}), 3)
		self.assertEqual(frappe.db.get_value("Partner", PARTNER, "rating"), 3)

	def test_a_hidden_review_does_not_count(self):
		complete_a_project(self.buyer, PARTNER)
		frappe.set_user(self.buyer)
		review = submit_partner_review(PARTNER, 2)
		frappe.set_user("Administrator")

		reviewer = make_reviewer("review.moderator@example.test")
		frappe.set_user(self.buyer)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc("Partner Review", review["name"]).hide("Not a customer")

		frappe.set_user(reviewer)
		doc = frappe.get_doc("Partner Review", review["name"])
		with self.assertRaises(frappe.ValidationError):
			doc.hide("")
		doc.hide("Not a customer")
		frappe.set_user("Administrator")

		self.assertEqual(frappe.db.get_value("Partner", PARTNER, "rating"), 0)
		self.assertEqual(
			frappe.db.get_value("Partner Review", review["name"], ["is_hidden", "hidden_reason"]), (1, "Not a customer")
		)
