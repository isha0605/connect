# Copyright (c) 2026, Isha and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from connect.customer.doctype.customer.customer import get_customer_for_user
from connect.customer.doctype.customer_project.customer_project import get_own_project
from connect.customer.doctype.customer_project.partner_matching import get_brief_recipients
from connect.customer.doctype.customer_project.questions import get_partner_criteria
from connect.partner.doctype.partner_tier.partner_tier import get_tier_order

# Once a partner is hired there is nobody left to suggest.
CHOOSING_STATUSES = ("Draft", "Shared", "Hiring")
# How close a partner is: every answer, then any industry, then (only if those leave no one) any
# app. The country stays, since a customer expects partners where they asked.
EXACT, ANY_INDUSTRY, ANY_APP = 0, 1, 2
PARTNER_FIELDS = ["name", "company_name", "city", "country", "tier", "logo", "logo_icon", "verification_status"]


def list_suggested_partners(name: str) -> list[dict]:
	"""The partners the project's answers match that it hasn't gone to yet: the closest first, then
	highest tier, then by name. Partners the customer hid come too, flagged, so the page can list them apart.
	Each has the customer's thread with them, when one is already open."""
	doc = get_own_project(name)
	if doc.status not in CHOOSING_STATUSES:
		return []

	contacted = set(frappe.get_all("Project Quote", filters={"customer_project": doc.name}, pluck="partner"))
	hidden = get_hidden_partners(doc)
	closeness = get_closest_matches(get_partner_criteria(doc), contacted)
	names = [partner for partner in dict.fromkeys([*closeness, *hidden]) if partner not in contacted]
	if not names:
		return []

	partners = frappe.get_all("Partner", filters={"name": ["in", names]}, fields=PARTNER_FIELDS)
	threads = _threads_with(get_customer_for_user(doc.user), names)
	rank = {tier: index for index, tier in enumerate(get_tier_order())}
	partners.sort(
		key=lambda partner: (
			closeness.get(partner.name, ANY_APP),
			rank.get(partner.tier, len(rank)),
			(partner.company_name or partner.name).lower(),
		)
	)
	return [_suggestion_row(partner, partner.name in hidden, threads.get(partner.name)) for partner in partners]


def set_partner_hidden(name: str, partner: str, hidden: bool) -> list[str]:
	"""Hides a suggested partner from the project, or brings them back. Only the customer sees
	this: the partner was never contacted. Returns the hidden partners."""
	doc = get_own_project(name)
	if frappe.db.exists("Project Quote", {"customer_project": doc.name, "partner": partner}):
		frappe.throw(_("This partner already has your requirements."))

	partners = [row for row in get_hidden_partners(doc) if row != partner]
	if hidden:
		partners.append(partner)
	doc.hidden_partners = frappe.as_json(partners)
	# Only System Managers write projects; get_own_project checked the caller owns this one.
	doc.save(ignore_permissions=True)
	return partners


def get_closest_matches(criteria: dict, contacted: set[str]) -> dict[str, int]:
	"""How close each matching partner is (EXACT, ANY_INDUSTRY or ANY_APP). Exact and any-industry
	matches show together from the start, so the list doesn't grow once the exact ones are contacted.
	Any app is the last resort, for a project neither leaves anyone to suggest."""
	any_industry = {**criteria, "industries": []}
	closeness = {}
	for level, level_criteria in ((EXACT, criteria), (ANY_INDUSTRY, any_industry)):
		for partner in get_brief_recipients(level_criteria):
			closeness.setdefault(partner, level)
	if set(closeness) - contacted:
		return closeness
	return {partner: ANY_APP for partner in get_brief_recipients({**any_industry, "apps": []})}


def get_hidden_partners(doc) -> list[str]:
	return frappe.parse_json(doc.hidden_partners) or []


def _threads_with(customer: str | None, partners: list[str]) -> dict[str, str]:
	"""The customer's open-ended thread with each partner, by partner."""
	if not customer:
		return {}
	rows = frappe.get_all(
		"Connect Thread",
		filters={"customer": customer, "partner": ["in", partners], "consultant": ["is", "not set"]},
		fields=["name", "partner"],
	)
	return {row.partner: row.name for row in rows}


def _suggestion_row(partner, is_hidden: bool, thread: str | None) -> dict:
	return {
		"partner": partner.name,
		"company_name": partner.company_name or partner.name,
		"city": partner.city,
		"country": partner.country,
		"tier": partner.tier,
		"logo": partner.logo_icon or partner.logo,
		"verified": partner.verification_status == "Verified",
		"hidden": is_hidden,
		"thread": thread,
	}
