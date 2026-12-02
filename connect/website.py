import frappe
from frappe import _
from frappe.website.website_components.metatags import MetaTags

from connect.partner.doctype.partner.partner import BASE_PARTNER_FILTERS

PROFILE_PATH_PREFIX = "connect/partner-profile/"
DIRECTORY_PATH = "connect/partner-directory"
PROFILE_FIELDS = ("name", "company_name", "tagline", "tier", "city", "country", "logo")
STUDIO_PAGE_TEMPLATE = "templates/generators/app_renderer.html"
PARTNER_PAGE_TEMPLATE = "connect/templates/partner_page.html"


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
		return _with_metatags(
			path,
			title=_("Find a Frappe partner"),
			description=_("Browse verified Frappe partners by country, industry and app."),
		)

	partner_id = path.removeprefix(PROFILE_PATH_PREFIX)
	if partner_id == path or not partner_id or "/" in partner_id:
		return None

	partner = get_public_partner(partner_id)
	if not partner:
		return None

	context = _with_metatags(
		path,
		title=_("{0} · Frappe Partner").format(partner.company_name),
		description=get_partner_description(partner),
		image=partner.logo,
	)
	context["partner_summary"] = partner
	return context


def get_public_partner(partner_id: str) -> frappe._dict | None:
	# Guests cannot read Partner, so this reads without permission checks. The directory's own
	# filters keep it to listed partners, and every field read here shows on the public profile.
	filters = [*BASE_PARTNER_FILTERS, ["Partner", "name", "=", partner_id]]
	return frappe.db.get_value("Partner", filters, PROFILE_FIELDS, as_dict=True)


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


def _with_metatags(path: str, title: str, description: str, image: str | None = None) -> dict:
	# Frappe builds the page's meta tags before this hook runs, so they are built again from the
	# values set here.
	values = frappe._dict(title=title, description=description, image=image)
	return {**values, "metatags": MetaTags(path, values).tags}
