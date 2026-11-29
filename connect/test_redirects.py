import frappe
from frappe.tests import IntegrationTestCase
from frappe.website.path_resolver import resolve_redirect


def redirected_to(path: str, query_string: str = "") -> str | None:
	"""Where Frappe sends a request for the path, or None when it is not redirected."""
	frappe.cache.delete_key("website_redirects")
	try:
		resolve_redirect(path, query_string.encode())
	except frappe.Redirect:
		return frappe.flags.redirect_location
	return None


class TestOldRedesignRoutes(IntegrationTestCase):
	def test_old_pages_open_their_new_address(self):
		self.assertEqual(redirected_to("connect/partner-directory-redesign"), "/connect/partner-directory")
		self.assertEqual(redirected_to("connect/find-partners-redesign"), "/connect/find-partners")
		self.assertEqual(redirected_to("connect/starter-packs-redesign"), "/connect/starter-packs")
		self.assertEqual(redirected_to("connect/shortlisted-redesign"), "/connect/saved-partners")

	def test_the_rest_of_the_link_is_kept(self):
		self.assertEqual(
			redirected_to("connect/partner-profile-redesign/Havenir%20Solutions", "review=1"),
			"/connect/partner-profile/Havenir%20Solutions?review=1",
		)
		self.assertEqual(
			redirected_to("connect/login-signup-redesign", "next=%2Fconnect%2Fpartner-profile-redesign%2FX"),
			"/connect/login-signup?next=%2Fconnect%2Fpartner-profile-redesign%2FX",
		)

	def test_current_pages_are_not_redirected(self):
		self.assertIsNone(redirected_to("connect/partner-directory"))
		self.assertIsNone(redirected_to("connect/partner-profile/Havenir"))
