# Copyright (c) 2026, Isha and Contributors
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase

from connect.customer.doctype.customer_project.test_hiring import make_partner
from connect.partner.short_name import short_company_name
from connect.patches.set_partner_short_names import execute as set_partner_short_names

PARTNER = "_Test Short Name Technologies Pvt. Ltd."
NAMED_PARTNER = "_Test Short Name Kept Partner"


class UnitTestShortCompanyName(UnitTestCase):
	def test_drops_legal_and_generic_endings(self):
		cases = {
			"Greycube Technologies Private Limited": "Greycube",
			"Tridots Tech Pvt. Ltd.": "Tridots",
			"Lavaloon Software GmbH": "Lavaloon",
			"Acme Infotech (OPC) Pvt Ltd": "Acme",
			"Bloom & Co.": "Bloom",
			"Northwind": "Northwind",
		}
		for company_name, short_name in cases.items():
			self.assertEqual(short_company_name(company_name), short_name, company_name)

	def test_keeps_the_first_word_even_when_it_is_an_ending(self):
		self.assertEqual(short_company_name("Global Solutions"), "Global")
		self.assertEqual(short_company_name(""), "")


class IntegrationTestShortName(IntegrationTestCase):
	def tearDown(self):
		for name in (PARTNER, NAMED_PARTNER):
			frappe.delete_doc("Partner", name, force=True, ignore_missing=True)

	def test_save_fills_an_empty_short_name_and_keeps_a_written_one(self):
		make_partner(PARTNER)
		self.assertEqual(frappe.db.get_value("Partner", PARTNER, "short_name"), "_Test Short Name")

		doc = frappe.get_doc("Partner", PARTNER)
		doc.short_name = "Shorty"
		doc.save(ignore_permissions=True)
		self.assertEqual(frappe.db.get_value("Partner", PARTNER, "short_name"), "Shorty")

	def test_patch_fills_only_empty_short_names(self):
		make_partner(PARTNER)
		make_partner(NAMED_PARTNER)
		frappe.db.set_value("Partner", PARTNER, "short_name", None)
		frappe.db.set_value("Partner", NAMED_PARTNER, "short_name", "Kept")

		set_partner_short_names()

		self.assertEqual(frappe.db.get_value("Partner", PARTNER, "short_name"), "_Test Short Name")
		self.assertEqual(frappe.db.get_value("Partner", NAMED_PARTNER, "short_name"), "Kept")
