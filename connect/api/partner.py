import frappe
from frappe.rate_limiter import rate_limit

# Whitelisted entry points only — the actual logic lives next to the doctype it
# belongs to (Partner, Partner Review). Kept here as thin wrappers because the
# frontend calls these dotted paths (connect.api.partner.<name>) directly, and
# frappe.whitelist() has to decorate the function actually reached by that
# path.


@frappe.whitelist(allow_guest=True)
def search_partners(
	search=None, industry=None, product=None, region=None, delivery_mode=None, country=None,
	tier=None, business_process=None, implementation_type=None, language=None,
	min_rating=None, min_pmm_level=None, max_response_time=None,
	extra_filters=None, served_country=None,
	sort=None, limit=100,
):
	from connect.partner.doctype.partner.partner import search_partners
	return search_partners(
		search=search, industry=industry, product=product, region=region, delivery_mode=delivery_mode,
		country=country, tier=tier, business_process=business_process, implementation_type=implementation_type,
		language=language, min_rating=min_rating, min_pmm_level=min_pmm_level, max_response_time=max_response_time,
		extra_filters=extra_filters, served_country=served_country, sort=sort, limit=limit,
	)


@frappe.whitelist(allow_guest=True)
def count_matching_partners(answers=None):
	from connect.partner.doctype.partner.partner import count_matching_partners
	return count_matching_partners(answers=answers)


@frappe.whitelist(allow_guest=True)
def wizard_match_state(answers=None):
	from connect.partner.doctype.partner.partner import wizard_match_state
	return wizard_match_state(answers=answers)


@frappe.whitelist(allow_guest=True)
def list_matching_partners(answers=None, limit=8):
	from connect.partner.doctype.partner.partner import list_matching_partners
	return list_matching_partners(answers=answers, limit=limit)


@frappe.whitelist(allow_guest=True)
def region_presence_counts():
	from connect.partner.doctype.partner.partner import region_presence_counts
	return region_presence_counts()


@frappe.whitelist(allow_guest=True)
def list_partners_by_names(names):
	from connect.partner.doctype.partner.partner import list_partners_by_names
	return list_partners_by_names(names=names)


@frappe.whitelist(allow_guest=True)
def list_directory_partners(
	limit=9, search=None, tier=None, country=None, industry=None, category=None, product=None,
	business_process=None, implementation_type=None, language=None,
	min_rating=None, max_response_time=None, exclude=None,
):
	from connect.partner.doctype.partner.partner import list_directory_partners
	return list_directory_partners(
		limit=limit, search=search, tier=tier, country=country, industry=industry, category=category,
		product=product,
		business_process=business_process, implementation_type=implementation_type, language=language,
		min_rating=min_rating, max_response_time=max_response_time, exclude=exclude,
	)


@frappe.whitelist(allow_guest=True)
def list_directory_filter_facets(
	search=None, tier=None, industry=None, country=None, category=None, product=None,
	business_process=None, implementation_type=None, language=None,
	min_rating=None, max_response_time=None,
):
	from connect.partner.doctype.partner.partner import list_directory_filter_facets
	return list_directory_filter_facets(
		search=search, tier=tier, industry=industry, country=country, category=category, product=product,
		business_process=business_process, implementation_type=implementation_type, language=language,
		min_rating=min_rating, max_response_time=max_response_time,
	)


@frappe.whitelist(allow_guest=True)
def list_partner_tiers():
	from connect.partner.doctype.partner.partner import list_partner_tiers
	return list_partner_tiers()


@frappe.whitelist(allow_guest=True)
def list_partner_countries():
	from connect.partner.doctype.partner.partner import list_partner_countries
	return list_partner_countries()


@frappe.whitelist(allow_guest=True)
def list_partner_industries():
	from connect.partner.doctype.partner.partner import list_partner_industries
	return list_partner_industries()


@frappe.whitelist(allow_guest=True)
def list_partner_filter_options():
	from connect.partner.doctype.partner.partner import list_partner_filter_options
	return list_partner_filter_options()


@frappe.whitelist(allow_guest=True)
def get_partner_preview(partner):
	from connect.partner.doctype.partner.partner import get_partner_preview
	return get_partner_preview(partner)


@frappe.whitelist(allow_guest=True)
def get_partner_document(partner):
	from connect.partner.doctype.partner.partner import get_partner_document
	return get_partner_document(partner)


@frappe.whitelist(allow_guest=True)
def list_partner_reviews(partner):
	from connect.partner.doctype.partner_review.partner_review import list_partner_reviews
	return list_partner_reviews(partner)


@frappe.whitelist()
def get_my_review_for_partner(partner):
	from connect.partner.doctype.partner_review.partner_review import get_my_review_for_partner
	return get_my_review_for_partner(partner)


@frappe.whitelist()
def submit_partner_review(
	partner, rating, headline=None, quote=None,
	business_understanding=None, implementation_quality=None, communication=None,
	timeliness=None, support=None, technical_expertise=None,
):
	from connect.partner.doctype.partner_review.partner_review import submit_partner_review
	return submit_partner_review(
		partner, rating, headline=headline, quote=quote,
		business_understanding=business_understanding, implementation_quality=implementation_quality,
		communication=communication, timeliness=timeliness, support=support,
		technical_expertise=technical_expertise,
	)


@frappe.whitelist()
def upload_partner_logo():
	from connect.partner.doctype.partner.partner import upload_partner_logo
	return upload_partner_logo()


@frappe.whitelist()
def upload_partner_asset():
	from connect.partner.doctype.partner.partner import upload_partner_asset
	return upload_partner_asset()


@frappe.whitelist()
def update_my_partner_profile(
	tagline=None, description=None, country=None, city=None,
	website=None, foundation_date=None,
	hourly_rate=None,
	typical_project_size=None, proposal_timeline=None,
	demo_available=None,
	migrations=None, business_processes=None, implementation_types=None, languages=None,
	founders=None, success_stories=None, offices=None, addons=None,
	phone=None, team_size=None, journey_blog_url=None,
	logo=None, logo_icon=None, why_choose_them=None, origin_story=None, photos=None, short_name=None,
	how_we_work=None, successful_implementation=None, industries=None, delivery_options=None, as_draft=False,
):
	from connect.partner.doctype.partner.partner import update_my_partner_profile
	return update_my_partner_profile(
		tagline=tagline, description=description, country=country,
		city=city, website=website, foundation_date=foundation_date,
		hourly_rate=hourly_rate, typical_project_size=typical_project_size,
		proposal_timeline=proposal_timeline,
		demo_available=demo_available,
		migrations=migrations, business_processes=business_processes,
		implementation_types=implementation_types,
		languages=languages, founders=founders, success_stories=success_stories, offices=offices, addons=addons,
		phone=phone, team_size=team_size, journey_blog_url=journey_blog_url,
		logo=logo, logo_icon=logo_icon, why_choose_them=why_choose_them, origin_story=origin_story, photos=photos, short_name=short_name,
		how_we_work=how_we_work, successful_implementation=successful_implementation, industries=industries,
		delivery_options=delivery_options, as_draft=as_draft,
	)


@frappe.whitelist(methods=["POST"])
def publish_my_profile_draft():
	from connect.partner.doctype.partner.partner import publish_my_profile_draft
	return publish_my_profile_draft()


@frappe.whitelist(methods=["POST"])
def discard_my_profile_draft():
	from connect.partner.doctype.partner.partner import discard_my_profile_draft
	return discard_my_profile_draft()


@frappe.whitelist()
def list_my_partners():
	from connect.partner.doctype.connect_partner_member.connect_partner_member import list_my_partners
	return list_my_partners(frappe.session.user)


@frappe.whitelist(methods=["POST"])
def switch_partner(partner: str):
	from connect.account import get_my_context
	from connect.partner.doctype.connect_partner_member.connect_partner_member import switch_partner
	switch_partner(frappe.session.user, partner)
	return get_my_context()


@frappe.whitelist()
def get_my_profile(with_draft=False):
	from connect.partner.doctype.partner.partner import get_my_profile
	return get_my_profile(with_draft=with_draft)


@frappe.whitelist()
def get_my_getting_started():
	from connect.partner.getting_started import get_my_steps

	return get_my_steps()


@frappe.whitelist(methods=["POST"])
def skip_getting_started_steps(steps: list[str]):
	from connect.partner.getting_started import skip_steps

	return skip_steps(frappe.parse_json(steps))


@frappe.whitelist(methods=["POST"])
def reset_getting_started_steps(steps: list[str]):
	from connect.partner.getting_started import reset_steps

	return reset_steps(frappe.parse_json(steps))


@frappe.whitelist()
def get_my_crm_settings():
	from connect.partner.doctype.partner_crm_settings.partner_crm_settings import get_my_settings

	return get_my_settings()


@frappe.whitelist()
def save_my_crm_settings(site_url, api_key, api_secret=None, enabled=0, status_map=None):
	from connect.partner.doctype.partner_crm_settings.partner_crm_settings import save_my_settings

	return save_my_settings(site_url, api_key, api_secret, enabled, status_map)


@frappe.whitelist()
def disconnect_my_crm():
	from connect.partner.doctype.partner_crm_settings.partner_crm_settings import disconnect_my_crm

	return disconnect_my_crm()


@frappe.whitelist()
def get_partner_application():
	from connect.partner.doctype.partner_application.partner_application import get_partner_application

	return get_partner_application()


@frappe.whitelist(methods=["POST"])
def save_partner_application(details=None):
	from connect.partner.doctype.partner_application.partner_application import save_partner_application

	return save_partner_application(details=details)


# Open to guests: "Become a partner" checks the email before a visitor signs up.
@frappe.whitelist(allow_guest=True, methods=["POST"])
def check_partner_registration(company_email=None):
	from connect.partner.doctype.partner_application.partner_application import check_can_register_partner

	check_can_register_partner(company_email)


@frappe.whitelist(methods=["POST"])
def submit_partner_application_for_approval():
	from connect.partner.doctype.partner_application.partner_application import submit_for_approval

	return submit_for_approval()


@frappe.whitelist(methods=["POST"])
def unregister_partner_application():
	from connect.partner.doctype.partner_application.partner_application import unregister

	return unregister()


@frappe.whitelist()
def get_certificate_link_status():
	from connect.partner.doctype.partner_application.partner_application import get_certificate_link_status

	return get_certificate_link_status()


@frappe.whitelist()
def get_cloud_account_status():
	from connect.partner.cloud_integration import get_cloud_account_status

	return get_cloud_account_status()


@frappe.whitelist(methods=["POST"])
def connect_cloud_account():
	from connect.partner.cloud_integration import connect_cloud_account

	return connect_cloud_account()


@frappe.whitelist()
def get_mrr_status():
	from connect.partner.doctype.partner_application.partner_application import get_mrr_status

	return get_mrr_status()


# allow_guest: the pre-signup "Become a partner?" wizard (login_signup_redesign) uses this for its
# country/ISD picker before the visitor has an account -- it's static geo data, nothing partner-specific.
@frappe.whitelist(allow_guest=True)
def get_countries_with_isd_codes():
	from connect.partner.doctype.partner_application.partner_application import get_countries_with_isd_codes

	return get_countries_with_isd_codes()


@frappe.whitelist(methods=["POST"])
def send_certificate_link_request(user_email, certificate_type):
	from connect.partner.doctype.partner.partner import _my_partner
	from connect.partner.doctype.certificate_link_request.certificate_link_request import create_or_resend

	return create_or_resend(_my_partner(), (user_email or "").strip(), certificate_type)


# allow_guest: the certificate holder approves from an emailed link and often has no Connect
# account; the unguessable key in that link is what authorises them.
@frappe.whitelist(allow_guest=True)
@rate_limit(limit=30, seconds=60 * 60)
def get_certificate_link_request(key):
	from connect.partner.doctype.certificate_link_request.certificate_link_request import get_request_for_holder

	return get_request_for_holder(key)


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=30, seconds=60 * 60)
def approve_certificate_link(key):
	from connect.partner.doctype.certificate_link_request.certificate_link_request import (
		approve_from_key,
		get_request_for_holder,
	)

	approve_from_key(key)
	return get_request_for_holder(key)


@frappe.whitelist(methods=["POST"])
def apply_for_certificate(member_email, certificate_type, member_name=None):
	from connect.partner.doctype.certificate_application.certificate_application import apply

	return apply(member_email, certificate_type, member_name)


@frappe.whitelist(methods=["POST"])
def cancel_certificate_application(application):
	from connect.partner.doctype.certificate_application.certificate_application import cancel

	return cancel(application)


@frappe.whitelist(methods=["POST"])
def check_certificate_applications():
	from connect.partner.doctype.certificate_application.certificate_application import check_approved_applications
	from connect.partner.doctype.partner.partner import _my_partner

	return {"certified": check_approved_applications(_my_partner())}


@frappe.whitelist(methods=["POST"])
def remove_certificate(certificate):
	from connect.partner.doctype.partner_certificate.partner_certificate import remove_certificate

	return remove_certificate(certificate)


@frappe.whitelist(methods=["POST"])
def resend_certificate_link_request(request_name):
	from connect.partner.doctype.partner.partner import _my_partner

	partner = _my_partner()
	doc = frappe.get_doc("Certificate Link Request", request_name)
	if doc.partner != partner:
		frappe.throw(frappe._("Not your request"), frappe.PermissionError)
	if doc.status != "Pending":
		frappe.throw(frappe._("Only pending certificate link requests can be resent. Refresh the page."))
	doc.reissue_link()
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def match_my_member_with_crm(member):
	from connect.partner.doctype.partner_crm_settings.partner_crm_settings import match_my_member_with_crm

	return match_my_member_with_crm(member)
