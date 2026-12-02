import frappe
from frappe.tests import IntegrationTestCase

from connect.partner.doctype.partner.partner import VERIFIED
from connect.website import get_partner_page_context, update_studio_page_context

PUBLIC = "_Test Website Public Partner"
HIDDEN = "_Test Website Hidden Partner"


def remove_partner(company_name: str) -> None:
	for name in frappe.get_all("Partner", {"company_name": company_name}, pluck="name"):
		frappe.delete_doc("Partner", name, force=True)


def make_partner(company_name: str, **values) -> str:
	remove_partner(company_name)
	partner = frappe.get_doc(
		{"doctype": "Partner", "company_name": company_name, "tier": "Gold", "country": "India", "enabled": 1}
	).insert(ignore_permissions=True)
	frappe.db.set_value(
		"Partner",
		partner.name,
		{"verification_status": VERIFIED, "show_in_website": 1, "city": "Pune", "logo": "/files/acme.png", **values},
	)
	return partner.name


def profile_path(partner_id: str) -> str:
	return f"connect/partner-profile/{partner_id}"


class IntegrationTestPartnerPageContext(IntegrationTestCase):
	"""Public partner pages get a title, description and share image. Every other page gets nothing."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.public = make_partner(PUBLIC, tagline="ERPNext for manufacturers")
		self.addCleanup(remove_partner, PUBLIC)

	def test_a_public_profile_gets_its_title_description_and_logo(self):
		context = get_partner_page_context(profile_path(self.public))

		self.assertEqual(context["title"], f"{PUBLIC} · Frappe Partner")
		self.assertEqual(
			context["description"], "Gold tier Frappe partner in Pune, India. ERPNext for manufacturers"
		)
		self.assertEqual(context["metatags"]["og:title"], context["title"])
		self.assertEqual(context["metatags"]["og:image"], frappe.utils.get_url("/files/acme.png"))
		self.assertEqual(context["partner_summary"].city, "Pune")

	def test_a_hidden_partner_gets_nothing(self):
		for values in ({"show_in_website": 0}, {"enabled": 0}, {"verification_status": "Pending Review"}):
			with self.subTest(values=values):
				hidden = make_partner(HIDDEN, **values)

				self.assertIsNone(get_partner_page_context(profile_path(hidden)))

		remove_partner(HIDDEN)

	def test_an_unknown_partner_gets_nothing(self):
		self.assertIsNone(get_partner_page_context(profile_path("_Test No Such Partner")))

	def test_the_directory_gets_its_own_title(self):
		context = get_partner_page_context("connect/partner-directory")

		self.assertEqual(context["title"], "Find a Frappe partner")
		self.assertEqual(context["metatags"]["og:description"], context["description"])

	def test_other_pages_get_nothing(self):
		for path in (
			"connect/saved-partners",
			"connect/partner-profile/",
			f"connect/partner-profile/{self.public}/reviews",
			f"dev/connect/partner-profile/{self.public}",
			f"connect-2/partner-profile/{self.public}",
		):
			with self.subTest(path=path):
				self.assertIsNone(get_partner_page_context(path))

	def test_pages_outside_studio_get_nothing(self):
		self.assertIsNone(update_studio_page_context(frappe._dict(doctype="Web Page")))
