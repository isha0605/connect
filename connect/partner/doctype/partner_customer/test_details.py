# Copyright (c) 2026, Isha and contributors
# For license information, please see license.txt

import json

import frappe
from frappe.tests import IntegrationTestCase

from connect.customer.doctype.project_quote.leads import get_lead, update_lead
from connect.partner.doctype.partner_customer import test_partner_customer
from connect.partner.doctype.partner_customer.customers import get_customer, update_customer
from connect.partner.doctype.partner_customer.partner_customer import add_won_customer
from connect.partner.doctype.partner_customer.test_partner_customer import MEMBER, OTHER_OWNER, OWNER
from connect.starter_packs.doctype.starter_pack_order.test_starter_pack_order import make_pack


class TestCustomerDetails(IntegrationTestCase):
	# The same partner, buyer and hired customer as the Partner Customer tests. Imported as a
	# module so those tests don't run again here.
	setUp = test_partner_customer.TestPartnerCustomer.setUp
	hire = test_partner_customer.TestPartnerCustomer.hire

	def save(self, customer: str, **details) -> dict:
		update_customer(customer, details=json.dumps(details))
		return get_customer(customer)["customer"]

	def changes(self, customer: dict, field: str) -> list[tuple]:
		return [(entry["from"], entry["to"]) for entry in customer["activity"] if entry.get("field") == field]

	def test_each_detail_is_saved_and_recorded_in_activity(self):
		customer = self.hire()
		frappe.set_user(OWNER)

		self.save(customer, website="example.com", annual_revenue=2500000000)
		saved = self.save(customer, company_description="Makes pumps.\nSells them too.")

		details = saved["details"]
		self.assertEqual((details["website"], details["annual_revenue"]), ("example.com", 2500000000))
		self.assertEqual(details["company_description"], "Makes pumps.\nSells them too.")
		self.assertEqual(self.changes(saved, "website"), [("not set", "example.com")])
		self.assertEqual(self.changes(saved, "company description"), [("not set", "Makes pumps.\nSells them too.")])

	def test_activity_lists_the_packs_before_and_after_each_change(self):
		make_pack("_Test Pack A", 1000, 10)
		make_pack("_Test Pack B", 2000, 20)
		customer = self.hire()
		frappe.set_user(OWNER)

		self.save(customer, starter_packs=["_Test Pack A"])
		self.save(customer, starter_packs=["_Test Pack A", "_Test Pack B"])
		saved = self.save(customer, starter_packs=[])

		self.assertEqual(saved["details"]["starter_packs"], [])
		self.assertEqual(
			sorted(self.changes(saved, "Starter Packs")),
			sorted(
				[
					("not set", "_Test Pack A"),
					("_Test Pack A", "_Test Pack A, _Test Pack B"),
					("_Test Pack A, _Test Pack B", "not set"),
				]
			),
		)

	def test_the_implementation_is_saved_and_recorded_in_activity(self):
		customer = self.hire()
		frappe.set_user(OWNER)

		saved = self.save(customer, deal_value=18000, users=40, hosting="Dedicated server", server_name="f1.frappe.cloud")

		details = saved["details"]
		self.assertEqual((details["deal_value"], details["users"]), (18000, 40))
		self.assertEqual(details["server_name"], "f1.frappe.cloud")
		self.assertEqual(self.changes(saved, "hosting"), [("not set", "Dedicated server")])

	def test_the_scope_set_on_a_lead_is_carried_to_the_customer_and_can_be_changed(self):
		frappe.set_user(OWNER)
		update_lead(self.lead, details=json.dumps({"project_scope": "Starter Pack"}))
		lead = get_lead(self.lead)["lead"]
		self.assertEqual(self.changes(lead, "scope"), [("not set", "Starter Pack")])

		customer = self.hire()
		frappe.set_user(OWNER)
		self.assertEqual(get_customer(customer)["customer"]["details"]["project_scope"], "Starter Pack")

		saved = self.save(customer, project_scope="Custom")
		self.assertEqual(saved["details"]["project_scope"], "Custom")
		self.assertIn(("Starter Pack", "Custom"), self.changes(saved, "scope"))
		with self.assertRaises(frappe.ValidationError):
			self.save(customer, project_scope="Bespoke")

	def test_packs_picked_on_a_lead_are_recorded_there_and_carried_to_the_customer(self):
		make_pack("_Test Pack A", 1000, 10)
		frappe.set_user(OWNER)
		update_lead(self.lead, details=json.dumps({"project_scope": "Starter Pack", "starter_packs": ["_Test Pack A"]}))

		lead = get_lead(self.lead)["lead"]
		self.assertEqual(lead["details"]["starter_packs"], [{"value": "_Test Pack A", "label": "_Test Pack A"}])
		self.assertEqual(self.changes(lead, "Starter Packs"), [("not set", "_Test Pack A")])

		customer = self.hire()
		frappe.set_user(OWNER)
		details = get_customer(customer)["customer"]["details"]
		self.assertEqual([pack["value"] for pack in details["starter_packs"]], ["_Test Pack A"])

		# Hiring again fills an empty list with the lead's packs.
		self.save(customer, starter_packs=[])
		frappe.set_user("Administrator")
		add_won_customer(frappe.get_doc("Project Quote", self.quote))
		frappe.set_user(OWNER)
		details = get_customer(customer)["customer"]["details"]
		self.assertEqual([pack["value"] for pack in details["starter_packs"]], ["_Test Pack A"])

	def test_who_cannot_change_the_details(self):
		customer = self.hire()
		for user, error in ((OTHER_OWNER, frappe.DoesNotExistError), (MEMBER, frappe.PermissionError)):
			frappe.set_user(user)
			with self.assertRaises(error):
				update_customer(customer, details=json.dumps({"website": "mine.com"}))

	def test_a_negative_revenue_is_refused(self):
		customer = self.hire()
		frappe.set_user(OWNER)
		with self.assertRaises(frappe.ValidationError):
			self.save(customer, annual_revenue=-1)

	def test_what_would_be_lost_or_incomplete_is_refused(self):
		customer = self.hire()
		frappe.set_user(OWNER)
		for details in (
			{"company_description": "Ask <tom@example.com>"},
			{"server_name": "<b>f1</b>"},
			{"hosting": "Not on Frappe Cloud"},
			{"cloud_email": "a@b.c,d"},
			{"website": "a" * 141},
			{"users": 3000000000},
		):
			with self.assertRaises(frappe.ValidationError, msg=details):
				self.save(customer, **details)

		saved = self.save(customer, company_description="Sales < 10 crore & growing")
		self.assertEqual(saved["details"]["company_description"], "Sales < 10 crore & growing")

	def test_an_amount_keeps_its_decimals_and_the_hosting_cost_outlives_a_move_off_frappe_cloud(self):
		customer = self.hire()
		frappe.set_user(OWNER)

		self.save(customer, deal_value=18000.5, hosting="Dedicated server", hosting_cost=199.99)
		saved = self.save(customer, hosting="Not on Frappe Cloud", not_on_cloud_reason="Own data centre")

		self.assertEqual((saved["details"]["deal_value"], saved["details"]["hosting_cost"]), (18000.5, 199.99))

	def test_what_a_lead_records_is_checked_and_carried_to_the_customer(self):
		frappe.set_user(OWNER)
		update_lead(self.lead, details=json.dumps({"users": 25, "website": "example.com", "deal_value": 500}))
		update_lead(self.lead, details=json.dumps({"annual_revenue": 1200.5}))
		with self.assertRaises(frappe.ValidationError):
			update_lead(self.lead, details=json.dumps({"users": -1}))

		lead = get_lead(self.lead)["lead"]
		self.assertEqual((lead["details"]["users"], lead["details"]["annual_revenue"]), (25, 1200.5))
		# Only a lead's own fields are taken.
		self.assertNotIn("deal_value", lead["details"])
		self.assertEqual(self.changes(lead, "expected users"), [("not set", "25")])

		details = self.save(self.hire())["details"]
		self.assertEqual((details["users"], details["website"], details["annual_revenue"]), (25, "example.com", 1200.5))
		self.assertEqual(details["deal_value"], "")

	def test_hiring_again_fills_only_what_the_customer_lacks(self):
		customer = self.hire()
		frappe.set_user(OWNER)
		self.save(customer, website="kept.example.com")
		update_lead(self.lead, details=json.dumps({"website": "new.example.com", "users": 12}))

		frappe.set_user("Administrator")
		add_won_customer(frappe.get_doc("Project Quote", self.quote))

		frappe.set_user(OWNER)
		details = get_customer(customer)["customer"]["details"]
		self.assertEqual((details["website"], details["users"]), ("kept.example.com", 12))
