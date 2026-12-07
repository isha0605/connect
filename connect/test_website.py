import json
import re
from unittest.mock import patch
from xml.etree import ElementTree

import frappe
from frappe.studio.doctype.studio_app.studio_app import StudioApp
from frappe.tests import IntegrationTestCase
from frappe.utils import get_html_for_route, set_request
from frappe.website.serve import get_response

from connect.partner.doctype.partner.partner import VERIFIED
from connect.website import get_partner_page_context, update_studio_page_context

PUBLIC = "_Test Website Public Partner"
HIDDEN = "_Test Website Hidden Partner"
SPECIAL = "_Test Website Tom & Jerry@Work"
NOINDEX = {"metatags": {"robots": "noindex"}}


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
		{
			"verification_status": VERIFIED,
			"show_in_website": 1,
			"city": "Pune",
			"logo": "/files/acme.png",
			**values,
		},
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
		self.assertEqual(context["metatags"]["og:type"], "website")
		self.assertEqual(context["partner_summary"].city, "Pune")

	def test_a_public_profile_describes_the_partner_as_an_organization(self):
		organization = get_partner_page_context(profile_path(self.public))["organization"]

		self.assertEqual(organization["@type"], "Organization")
		self.assertEqual(organization["name"], PUBLIC)
		self.assertEqual(
			organization["url"],
			frappe.utils.get_url("/connect/partner-profile/_Test%20Website%20Public%20Partner"),
		)
		self.assertEqual(organization["logo"], frappe.utils.get_url("/files/acme.png"))
		self.assertEqual(
			organization["address"],
			{"@type": "PostalAddress", "addressLocality": "Pune", "addressCountry": "India"},
		)

	def test_a_partner_without_logo_or_city_leaves_them_out(self):
		frappe.db.set_value("Partner", self.public, {"logo": None, "city": None})

		organization = get_partner_page_context(profile_path(self.public))["organization"]

		self.assertNotIn("logo", organization)
		self.assertEqual(organization["address"], {"@type": "PostalAddress", "addressCountry": "India"})

	def test_a_hidden_partner_gets_only_noindex(self):
		for values in ({"show_in_website": 0}, {"enabled": 0}, {"verification_status": "Pending Review"}):
			with self.subTest(values=values):
				hidden = make_partner(HIDDEN, **values)

				self.assertEqual(get_partner_page_context(profile_path(hidden)), NOINDEX)

		remove_partner(HIDDEN)

	def test_an_unknown_partner_gets_only_noindex(self):
		self.assertEqual(get_partner_page_context(profile_path("_Test No Such Partner")), NOINDEX)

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


def render_as_guest(route: str) -> str:
	frappe.set_user("Guest")
	try:
		return get_html_for_route(route)
	finally:
		frappe.set_user("Administrator")


class IntegrationTestPartnerPageHtml(IntegrationTestCase):
	"""The page a guest or a crawler loads carries the partner's title, tags and summary."""

	def setUp(self):
		frappe.set_user("Administrator")
		# Rendering a Studio page commits (StudioApp.get_context), so the test partners are saved
		# and the end-of-test rollback cannot remove them; commit their removal instead.
		self.addCleanup(frappe.db.commit)
		self.public = make_partner(PUBLIC, tagline="ERPNext for manufacturers")
		self.addCleanup(remove_partner, PUBLIC)

		# Pretend the Studio app is built, so the page does not depend on build files on this machine.
		built = patch.object(
			StudioApp, "get_assets_from_manifest", return_value={"stylesheets": [], "script": "/app.js"}
		)
		built.start()
		self.addCleanup(built.stop)

	def test_a_public_profile_has_its_title_tags_and_summary(self):
		html = render_as_guest(f"/{profile_path(self.public)}")

		self.assertIn(f"<title>{PUBLIC} · Frappe Partner</title>", html)
		self.assertIn(f'<meta property="og:title"  content="{PUBLIC} · Frappe Partner">', html)
		self.assertIn(
			f'<meta property="og:image"  content="{frappe.utils.get_url("/files/acme.png")}">', html
		)
		canonical = frappe.utils.get_url("/connect/partner-profile/_Test%20Website%20Public%20Partner")
		self.assertIn(f'<link rel="canonical" href="{canonical}">', html)
		self.assertIn(f'<meta property="og:url"  content="{canonical}">', html)
		self.assertIn(f"<h1>{PUBLIC}</h1>", html)
		self.assertIn('<a href="/connect/partner-directory">All partners</a>', html)
		self.assertIn('<script type="module" src="/app.js"', html)
		self.assertNotIn("noindex", html)

	def test_a_public_profile_has_its_organization_data(self):
		html = render_as_guest(f"/{profile_path(self.public)}")

		data = re.search(r'<script type="application/ld\+json">(.*?)</script>', html).group(1)
		self.assertEqual(json.loads(data)["name"], PUBLIC)

	def test_the_directory_has_its_title_and_heading(self):
		html = render_as_guest("/connect/partner-directory")

		self.assertIn("<title>Find a Frappe partner</title>", html)
		self.assertIn("<h1>Find a Frappe partner</h1>", html)

	def test_the_directory_links_to_every_public_partner(self):
		hidden = make_partner(HIDDEN, show_in_website=0)
		self.addCleanup(remove_partner, HIDDEN)

		html = render_as_guest("/connect/partner-directory")

		self.assertIn(
			f'<a href="/connect/partner-profile/_Test%20Website%20Public%20Partner">{PUBLIC}</a>', html
		)
		self.assertNotIn(hidden, html)

	def test_a_name_with_special_characters_gets_a_working_link_and_address(self):
		special = make_partner(SPECIAL)
		self.addCleanup(remove_partner, SPECIAL)
		self.assertEqual(special, SPECIAL, "the link below assumes the partner ID is its company name")
		path = "/connect/partner-profile/_Test%20Website%20Tom%20&%20Jerry@Work"

		directory = render_as_guest("/connect/partner-directory")
		profile = render_as_guest(path)

		# The address bar keeps & and @ as they are; HTML writes & as &amp; inside a link.
		self.assertIn(
			f'<a href="{path.replace("&", "&amp;")}">_Test Website Tom &amp; Jerry@Work</a>', directory
		)
		self.assertIn(
			f'<link rel="canonical" href="{frappe.utils.get_url(path).replace("&", "&amp;")}">', profile
		)

	def test_a_hidden_or_unknown_partner_gets_the_plain_page_with_noindex(self):
		hidden = make_partner(HIDDEN, show_in_website=0)
		self.addCleanup(remove_partner, HIDDEN)

		for partner_id in (hidden, "_Test No Such Partner"):
			with self.subTest(partner_id=partner_id):
				html = render_as_guest(f"/{profile_path(partner_id)}")

				self.assertIn("<title>Connect</title>", html)
				self.assertIn('<meta name="robots" content="noindex">', html)
				self.assertIn('<div id="app" class="h-full"></div>', html)
				self.assertNotIn("og:title", html)
				self.assertNotIn('rel="canonical"', html)

	def test_other_pages_keep_the_plain_page(self):
		html = render_as_guest("/connect/find-partners")

		self.assertIn("<title>Connect</title>", html)
		self.assertIn('<div id="app" class="h-full"></div>', html)
		self.assertNotIn("noindex", html)

	def test_html_in_partner_details_shows_as_text(self):
		frappe.db.set_value(
			"Partner",
			self.public,
			{"tagline": "<script>alert(1)</script>", "city": "</script><script>alert(2)"},
		)

		html = render_as_guest(f"/{profile_path(self.public)}")

		self.assertNotIn("<script>alert(1)</script>", html)
		self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
		# The organization data sits inside a script tag, so its text must not be able to close it.
		self.assertNotIn("</script><script>alert(2)", html)


class IntegrationTestPartnerSitemap(IntegrationTestCase):
	"""The partner sitemap lists the directory and every public profile, at their canonical addresses."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.public = make_partner(PUBLIC)
		self.addCleanup(remove_partner, PUBLIC)

	def get_sitemap_urls(self) -> list[str]:
		frappe.set_user("Guest")
		self.addCleanup(frappe.set_user, "Administrator")
		set_request(method="GET", path="/partner_sitemap.xml")
		response = get_response()

		self.assertEqual(response.mimetype, "application/xml")
		namespace = {"sitemap": "http://www.sitemaps.org/schemas/sitemap/0.9"}
		root = ElementTree.fromstring(response.get_data())
		return [loc.text for loc in root.findall("sitemap:url/sitemap:loc", namespace)]

	def test_the_sitemap_lists_the_directory_and_public_profiles(self):
		urls = self.get_sitemap_urls()

		self.assertIn(frappe.utils.get_url("/connect/partner-directory"), urls)
		self.assertIn(
			frappe.utils.get_url("/connect/partner-profile/_Test%20Website%20Public%20Partner"), urls
		)

	def test_the_sitemap_leaves_out_hidden_partners(self):
		make_partner(HIDDEN, enabled=0)
		self.addCleanup(remove_partner, HIDDEN)

		urls = self.get_sitemap_urls()

		self.assertFalse([url for url in urls if "Hidden" in url])

	def test_a_special_name_has_its_canonical_address(self):
		make_partner(SPECIAL)
		self.addCleanup(remove_partner, SPECIAL)

		urls = self.get_sitemap_urls()

		self.assertIn(
			frappe.utils.get_url("/connect/partner-profile/_Test%20Website%20Tom%20&%20Jerry@Work"), urls
		)
