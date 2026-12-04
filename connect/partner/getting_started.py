import json
from collections.abc import Callable
from dataclasses import dataclass

import frappe
from frappe import _
from frappe.utils.password import get_decrypted_password

from connect.membership import FULL_ACCESS
from connect.partner.cloud_integration import is_cloud_enabled
from connect.partner.doctype.connect_partner_member.connect_partner_member import (
	access_level_of,
	get_current_membership,
)
from connect.partner.doctype.partner.partner import VERIFIED

# Frappe keeps each app's onboarding progress in User.onboarding_status, under "<app>_onboarding_status".
STATUS_KEY = "connect_onboarding_status"
COMPANY_FIELDS = ("logo", "website", "contact_email", "phone", "country")
PROFILE_FIELDS = ("tagline", "description")


@dataclass(frozen=True)
class Step:
	"""One getting-started step. `is_done` reads the partner. A step without it has nothing to check,
	so skipping it is what finishes it."""

	name: str
	title: str
	description: str
	is_required: bool
	is_admin_only: bool
	is_done: Callable[[frappe._dict], bool] | None


def get_my_steps() -> list[dict]:
	"""The caller's getting-started steps, or [] when there is nothing to show: they aren't on an
	approved partner's team, or every step they can do is done or skipped."""
	membership, partner = _my_approved_partner()
	if not partner:
		return []

	skipped = _skipped_steps()
	steps = [_describe(step, partner, skipped) for step in _steps_for(membership)]

	if all(step["is_done"] or step["is_skipped"] for step in steps):
		return []
	return steps


def skip_step(step: str) -> list[dict]:
	"""Skips one of the caller's optional steps, then returns their steps. Skipping is per person:
	someone else on the team still sees the step."""
	membership, partner = _my_approved_partner()
	if not partner:
		frappe.throw(_("Only an approved partner's team has getting-started steps."), frappe.PermissionError)

	optional = {each.name for each in _steps_for(membership) if not each.is_required}
	if step not in optional:
		frappe.throw(_("This step can't be skipped."))

	status = _onboarding_status()
	skipped = _skipped_steps() | {step}
	status[STATUS_KEY] = [{"name": name, "skipped": 1} for name in sorted(skipped)]
	frappe.db.set_value(
		"User", frappe.session.user, "onboarding_status", json.dumps(status), update_modified=False
	)

	return get_my_steps()


def _my_approved_partner() -> tuple[frappe._dict | None, frappe._dict | None]:
	"""The caller's membership and partner, or Nones while the partner isn't approved: until then
	the partner works through the application checklist instead."""
	membership = get_current_membership(frappe.session.user)
	if not membership:
		return None, None

	partner = frappe.db.get_value(
		"Partner",
		membership.partner,
		["name", "verification_status", "cloud_registration", *COMPANY_FIELDS, *PROFILE_FIELDS],
		as_dict=True,
	)
	if partner.verification_status != VERIFIED:
		return None, None
	return membership, partner


def _steps_for(membership: frappe._dict) -> list[Step]:
	"""The steps this person can do: only an Owner or Admin connects Frappe Cloud or a CRM, and no one
	connects Frappe Cloud while Connect's link to it is off."""
	is_admin = access_level_of(membership) in FULL_ACCESS
	has_cloud = is_cloud_enabled()
	return [
		step
		for step in _steps()
		if (is_admin or not step.is_admin_only) and (has_cloud or step.name != "frappe_cloud")
	]


def _describe(step: Step, partner: frappe._dict, skipped: set[str]) -> dict:
	is_done = step.is_done(partner) if step.is_done else step.name in skipped
	return {
		"name": step.name,
		"title": step.title,
		"description": step.description,
		"is_required": step.is_required,
		"is_done": is_done,
		"is_skipped": not is_done and step.name in skipped,
	}


def _steps() -> tuple[Step, ...]:
	return (
		Step(
			"company_details",
			_("Review your company details"),
			_("Add your logo, website, contact email, phone and country."),
			is_required=True,
			is_admin_only=False,
			is_done=_has_company_details,
		),
		Step(
			"public_profile",
			_("Complete your public profile"),
			_("Publish a tagline, a description and the industries you work in."),
			is_required=True,
			is_admin_only=False,
			is_done=_has_public_profile,
		),
		Step(
			"frappe_cloud",
			_("Connect Frappe Cloud"),
			_("Link your Frappe Cloud team for invoices, discounts and customer sites."),
			is_required=True,
			is_admin_only=True,
			is_done=_has_frappe_cloud,
		),
		Step(
			"team",
			_("Add your team"),
			_("Invite the people who work with customers."),
			is_required=False,
			is_admin_only=False,
			is_done=_has_team,
		),
		Step(
			"crm",
			_("Connect your CRM"),
			_("Get enquiries and chats in your own Frappe CRM."),
			is_required=False,
			is_admin_only=True,
			is_done=_has_crm,
		),
		Step(
			"review_request",
			_("Ask a customer for a review"),
			_("Reviews help customers choose you."),
			is_required=False,
			is_admin_only=False,
			is_done=_has_review_request,
		),
		Step(
			"tour",
			_("Find your way around"),
			_("See where leads, messages, customers and invoices are."),
			is_required=False,
			is_admin_only=False,
			is_done=None,
		),
	)


def _has_company_details(partner: frappe._dict) -> bool:
	return all(partner.get(field) for field in COMPANY_FIELDS)


def _has_public_profile(partner: frappe._dict) -> bool:
	# The partner's edits wait in profile_draft until published, so these fields hold only what is live.
	if not all(partner.get(field) for field in PROFILE_FIELDS):
		return False
	return bool(frappe.db.exists("Partner Industry", {"parenttype": "Partner", "parent": partner.name}))


def _has_frappe_cloud(partner: frappe._dict) -> bool:
	return partner.cloud_registration == "Completed"


def _has_team(partner: frappe._dict) -> bool:
	return frappe.db.count("Connect Partner Member", {"partner": partner.name, "is_removed": 0}) > 1


def _has_crm(partner: frappe._dict) -> bool:
	settings = frappe.db.get_value("Partner CRM Settings", {"partner": partner.name, "enabled": 1})
	if not settings:
		return False
	return bool(get_decrypted_password("Partner CRM Settings", settings, "api_secret", raise_exception=False))


def _has_review_request(partner: frappe._dict) -> bool:
	return bool(frappe.db.exists("Review Request", {"partner": partner.name, "sent_on": ["is", "set"]}))


def _onboarding_status() -> dict:
	"""The caller's onboarding progress for every app. Users made before Frappe had the field hold none."""
	return frappe.parse_json(frappe.db.get_value("User", frappe.session.user, "onboarding_status") or "{}")


def _skipped_steps() -> set[str]:
	return {row["name"] for row in _onboarding_status().get(STATUS_KEY) or [] if row.get("skipped")}
