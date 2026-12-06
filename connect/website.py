from urllib.parse import quote

import frappe
from frappe import _
from frappe.utils import get_url
from frappe.website.website_components.metatags import MetaTags

from connect.partner.doctype.partner.partner import BASE_PARTNER_FILTERS

PROFILE_PATH_PREFIX = "connect/partner-profile/"
DIRECTORY_PATH = "connect/partner-directory"
PROFILE_FIELDS = ("name", "company_name", "tagline", "tier", "city", "country", "logo")
STUDIO_PAGE_TEMPLATE = "templates/generators/app_renderer.html"
PARTNER_PAGE_TEMPLATE = "connect/templates/partner_page.html"
# The characters a browser leaves unencoded in a path, so a link matches the address bar exactly.
PATH_SAFE_CHARACTERS = "!$&'()*+,;=:@~"


def update_studio_page_context(context: frappe._dict) -> dict | None:
	"""Gives the public partner pages of the Connect Studio app their own title, description and
	share image, so search engines and link previews see more than an empty app shell."""
	# Studio falls back to another template when the app's build is missing; leave that page as it is.
	if context.doctype != "Studio App" or context.template != STUDIO_PAGE_TEMPLATE:
		return None

	page_context = get_partner_page_context(frappe.local.request.path.strip("/"))
	if page_context:
		page_context["template"] = PARTNER_PAGE_TEMPLATE

	return page_context


def get_partner_page_context(path: str) -> dict | None:
	if path == DIRECTORY_PATH:
		return get_directory_context()

	partner_id = path.removeprefix(PROFILE_PATH_PREFIX)
	if partner_id == path or not partner_id or "/" in partner_id:
		return None

	partner = get_public_partner(partner_id)
	if not partner:
		# A wrong ID or a hidden partner still gets the app's page with status 200; keep it out of search results.
		return {"metatags": {"robots": "noindex"}}

	context = _with_metatags(
		path,
		url=get_url(get_profile_path(partner.name)),
		title=_("{0} · Frappe Partner").format(partner.company_name),
		description=get_partner_description(partner),
		image=partner.logo,
	)
	context["partner_summary"] = partner
	context["organization"] = get_organization(partner, context["canonical_url"])
	return context


def get_directory_context() -> dict:
	context = _with_metatags(
		DIRECTORY_PATH,
		url=get_url(f"/{DIRECTORY_PATH}"),
		title=_("Find a Frappe partner"),
		description=_("Browse verified Frappe partners by country, industry and app."),
	)
	context["partner_links"] = [
		{"company_name": partner.company_name, "path": get_profile_path(partner.name)}
		for partner in get_public_partners()
	]
	return context


def get_sitemap_urls() -> list[str]:
	"""The directory and every public partner profile, for /partner_sitemap.xml."""
	profile_urls = [get_url(get_profile_path(partner.name)) for partner in get_public_partners()]
	return [get_url(f"/{DIRECTORY_PATH}"), *profile_urls]


def get_profile_path(partner_id: str) -> str:
	return f"/{PROFILE_PATH_PREFIX}{quote(partner_id, safe=PATH_SAFE_CHARACTERS)}"


# Guests cannot read Partner, so these read without permission checks. The directory's own filters
# keep them to listed partners, and every field read here shows on the public profile.
def get_public_partner(partner_id: str) -> frappe._dict | None:
	filters = [*BASE_PARTNER_FILTERS, ["Partner", "name", "=", partner_id]]
	return frappe.db.get_value("Partner", filters, PROFILE_FIELDS, as_dict=True)


def get_public_partners() -> list[frappe._dict]:
	return frappe.get_all(
		"Partner", filters=BASE_PARTNER_FILTERS, fields=["name", "company_name"], order_by="company_name asc"
	)


def get_organization(partner: frappe._dict, url: str) -> dict:
	"""The partner as schema.org Organization data, so a search engine knows the page is about a company."""
	organization = {
		"@context": "https://schema.org",
		"@type": "Organization",
		"name": partner.company_name,
		"url": url,
	}
	if partner.logo:
		organization["logo"] = get_url(partner.logo)

	address = {"addressLocality": partner.city, "addressCountry": partner.country}
	address = {key: value for key, value in address.items() if value}
	if address:
		organization["address"] = {"@type": "PostalAddress", **address}

	return organization


def get_partner_description(partner: frappe._dict) -> str:
	place = ", ".join(value for value in (partner.city, partner.country) if value)
	if partner.tier and place:
		description = _("{0} tier Frappe partner in {1}.").format(partner.tier, place)
	elif place:
		description = _("Frappe partner in {0}.").format(place)
	else:
		description = _("Frappe partner.")

	if partner.tagline:
		description = f"{description} {partner.tagline}"

	return description


def _with_metatags(path: str, url: str, title: str, description: str, image: str | None = None) -> dict:
	# Frappe builds the page's meta tags before this hook runs, so they are built again from the
	# values set here. Frappe's own canonical address is the raw path, so this page sets its own.
	values = frappe._dict(title=title, description=description, image=image)
	metatags = MetaTags(path, values).tags
	metatags["og:url"] = url
	# Frappe sets "article", which is for a blog post or a news story.
	metatags["og:type"] = "website"
	return {**values, "metatags": metatags, "canonical_url": url}
