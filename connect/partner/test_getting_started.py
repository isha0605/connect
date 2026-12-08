import json

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import now_datetime
from frappe.utils.password import set_encrypted_password

from connect.customer.doctype.customer_project.test_hiring import make_buyer, make_partner, make_partner_admin
from connect.partner.getting_started import STATUS_KEY, get_my_steps, reset_steps, skip_steps

PARTNER = "_Test Getting Started Partner"
OWNER = "getting.started.owner@example.test"
MEMBER = "getting.started.member@example.test"
BUYER = "getting.started.buyer@example.test"
INDUSTRY = "_Test Getting Started Industry"

COMPANY_DETAILS = {
	"logo": "/files/logo.png",
	"website": "https://partner.example.test",
	"contact_email": "hello@partner.example.test",
	"phone": "+91 98765 43210",
	"country": "India",
}
PROFILE = {"tagline": "ERPNext for manufacturers", "description": "We set up ERPNext for factories."}
EMPTY = dict.fromkeys(["cloud_registration", *COMPANY_DETAILS, *PROFILE], None)


def reset_partner() -> None:
	"""An approved partner with only its Owner and nothing done. Records stay until a class ends,
	so every test starts from here."""
	make_partner(PARTNER)
	make_partner_admin(PARTNER, OWNER)
	frappe.db.set_value("Partner", PARTNER, EMPTY)
	frappe.db.set_single_value("Integration Settings", "cloud_enabled", 1)
	set_skipped(OWNER, [])

	frappe.db.delete("Partner Industry", {"parenttype": "Partner", "parent": PARTNER})
	frappe.db.delete("Connect Partner Member", {"partner": PARTNER, "user": ["!=", OWNER]})
	frappe.db.delete("Partner CRM Settings", {"partner": PARTNER})
	frappe.db.delete("Review Request", {"partner": PARTNER})


def steps_by_name(user: str) -> dict[str, dict]:
	frappe.set_user(user)
	try:
		return {step["name"]: step for step in get_my_steps()}
	finally:
		frappe.set_user("Administrator")


def skip_as(user: str, *steps: str) -> list[dict]:
	frappe.set_user(user)
	try:
		return skip_steps(list(steps))
	finally:
		frappe.set_user("Administrator")


def reset_as(user: str, *steps: str) -> list[dict]:
	frappe.set_user(user)
	try:
		return reset_steps(list(steps))
	finally:
		frappe.set_user("Administrator")


def skipped_by(user: str) -> list[dict]:
	return json.loads(frappe.db.get_value("User", user, "onboarding_status"))[STATUS_KEY]


def set_skipped(user: str, steps: list[str]) -> None:
	status = {STATUS_KEY: [{"name": step, "skipped": 1} for step in steps]}
	frappe.db.set_value("User", user, "onboarding_status", json.dumps(status), update_modified=False)


def add_industry(partner: str) -> None:
	if not frappe.db.exists("Industry", INDUSTRY):
		frappe.get_doc({"doctype": "Industry", "title": INDUSTRY}).insert(ignore_permissions=True)
	# Saving the Partner would queue its Frappe CRM sync; the step reads only the row.
	frappe.get_doc(
		{
			"doctype": "Partner Industry",
			"parent": partner,
			"parenttype": "Partner",
			"parentfield": "industries",
			"industry": INDUSTRY,
		}
	).db_insert()


def add_crm_settings(partner: str, enabled: int, secret: str | None) -> None:
	# Saving the settings would call the partner's CRM; the step reads only the stored values.
	settings = frappe.get_doc(
		{
			"doctype": "Partner CRM Settings",
			"partner": partner,
			"crm_type": "Frappe CRM",
			"site_url": "https://crm.example.test",
			"api_key": "key",
			"enabled": enabled,
		}
	)
	settings.name = partner
	settings.db_insert()
	if secret:
		set_encrypted_password("Partner CRM Settings", settings.name, secret, "api_secret")


def add_review_request(partner: str, sent_on) -> None:
	frappe.get_doc(
		{
			"doctype": "Review Request",
			"name": frappe.generate_hash(length=10),
			"partner": partner,
			"status": "Sent" if sent_on else "Draft",
			"contact_email": "client@example.test",
			"sent_on": sent_on,
		}
	).db_insert()


class TestGettingStartedSteps(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		reset_partner()

	def test_owner_sees_every_step_in_order(self):
		steps = steps_by_name(OWNER)

		self.assertEqual(
			list(steps),
			["company_details", "public_profile", "frappe_cloud", "team", "crm", "review_request", "tour"],
		)
		self.assertFalse(any(step["is_done"] for step in steps.values()))
		self.assertEqual(
			[name for name, step in steps.items() if step["is_required"]],
			["company_details", "public_profile", "frappe_cloud"],
		)

	def test_an_admin_sees_the_steps(self):
		make_partner_admin(PARTNER, MEMBER, access="Admin")

		self.assertIn("company_details", steps_by_name(MEMBER))

	def test_sales_finance_and_members_have_no_steps(self):
		make_partner_admin(PARTNER, MEMBER, access="Member")

		for access in ("Sales", "Finance", "Member"):
			frappe.db.set_value("Connect Partner Member", {"user": MEMBER}, "access", access)
			self.assertEqual(steps_by_name(MEMBER), {}, access)

	def test_no_frappe_cloud_step_while_the_link_is_off(self):
		frappe.db.set_single_value("Integration Settings", "cloud_enabled", 0)

		self.assertNotIn("frappe_cloud", steps_by_name(OWNER))

	def test_an_unapproved_partner_has_no_steps(self):
		frappe.db.set_value("Partner", PARTNER, "verification_status", "Pending")

		self.assertEqual(steps_by_name(OWNER), {})

	def test_someone_on_no_partner_team_has_no_steps(self):
		make_buyer(BUYER, "_Test Getting Started Customer")

		self.assertEqual(steps_by_name(BUYER), {})

	def test_company_details_need_every_field(self):
		frappe.db.set_value("Partner", PARTNER, {**COMPANY_DETAILS, "phone": None})
		self.assertFalse(steps_by_name(OWNER)["company_details"]["is_done"])

		frappe.db.set_value("Partner", PARTNER, "phone", COMPANY_DETAILS["phone"])
		self.assertTrue(steps_by_name(OWNER)["company_details"]["is_done"])

	def test_public_profile_needs_an_industry(self):
		frappe.db.set_value("Partner", PARTNER, PROFILE)
		self.assertFalse(steps_by_name(OWNER)["public_profile"]["is_done"])

		add_industry(PARTNER)
		self.assertTrue(steps_by_name(OWNER)["public_profile"]["is_done"])

	def test_frappe_cloud_is_done_once_registered(self):
		frappe.db.set_value("Partner", PARTNER, "cloud_registration", "Pending")
		self.assertFalse(steps_by_name(OWNER)["frappe_cloud"]["is_done"])

		frappe.db.set_value("Partner", PARTNER, "cloud_registration", "Completed")
		self.assertTrue(steps_by_name(OWNER)["frappe_cloud"]["is_done"])

	def test_team_is_done_with_a_second_member(self):
		self.assertFalse(steps_by_name(OWNER)["team"]["is_done"])

		make_partner_admin(PARTNER, MEMBER, access="Member")
		self.assertTrue(steps_by_name(OWNER)["team"]["is_done"])

	def test_a_removed_member_does_not_count(self):
		make_partner_admin(PARTNER, MEMBER, access="Member")
		frappe.db.set_value("Connect Partner Member", {"user": MEMBER}, "is_removed", 1)

		self.assertFalse(steps_by_name(OWNER)["team"]["is_done"])

	def test_crm_needs_a_secret_and_sync_on(self):
		add_crm_settings(PARTNER, enabled=1, secret=None)
		self.assertFalse(steps_by_name(OWNER)["crm"]["is_done"])

		set_encrypted_password("Partner CRM Settings", PARTNER, "secret", "api_secret")
		self.assertTrue(steps_by_name(OWNER)["crm"]["is_done"])

		frappe.db.set_value("Partner CRM Settings", PARTNER, "enabled", 0)
		self.assertFalse(steps_by_name(OWNER)["crm"]["is_done"])

	def test_review_request_counts_only_once_sent(self):
		add_review_request(PARTNER, sent_on=None)
		self.assertFalse(steps_by_name(OWNER)["review_request"]["is_done"])

		add_review_request(PARTNER, sent_on=now_datetime())
		self.assertTrue(steps_by_name(OWNER)["review_request"]["is_done"])

	def test_a_skipped_step_is_skipped_not_done(self):
		set_skipped(OWNER, ["team"])

		team = steps_by_name(OWNER)["team"]

		self.assertTrue(team["is_skipped"])
		self.assertFalse(team["is_done"])

	def test_the_tour_is_done_once_skipped(self):
		set_skipped(OWNER, ["tour"])

		tour = steps_by_name(OWNER)["tour"]

		self.assertTrue(tour["is_done"])
		self.assertFalse(tour["is_skipped"])

	def test_no_steps_once_each_is_done_or_skipped(self):
		frappe.db.set_value(
			"Partner", PARTNER, {**COMPANY_DETAILS, **PROFILE, "cloud_registration": "Completed"}
		)
		add_industry(PARTNER)
		set_skipped(OWNER, ["team", "crm", "review_request"])
		self.assertIn("tour", steps_by_name(OWNER))

		set_skipped(OWNER, ["team", "crm", "review_request", "tour"])
		self.assertEqual(steps_by_name(OWNER), {})

	def test_users_without_onboarding_status_still_get_steps(self):
		frappe.db.set_value("User", OWNER, "onboarding_status", None, update_modified=False)

		self.assertIn("company_details", steps_by_name(OWNER))


class TestSkipAndResetGettingStartedSteps(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		reset_partner()

	def test_skipping_an_optional_step(self):
		steps = {step["name"]: step for step in skip_as(OWNER, "team")}

		self.assertTrue(steps["team"]["is_skipped"])
		self.assertTrue(steps["team"]["can_reset"])
		self.assertEqual(skipped_by(OWNER), [{"name": "team", "skipped": 1}])

	def test_skipping_every_optional_step_at_once(self):
		skip_as(OWNER, "team", "crm", "review_request", "tour")

		steps = steps_by_name(OWNER)
		self.assertEqual(
			[name for name, step in steps.items() if step["is_skipped"]], ["team", "crm", "review_request"]
		)
		self.assertTrue(steps["tour"]["is_done"])
		self.assertFalse(steps["company_details"]["is_skipped"])

	def test_skipping_keeps_other_apps_progress(self):
		other = {"frappecrm_onboarding_status": [{"name": "create_first_lead", "completed": True}]}
		frappe.db.set_value("User", OWNER, "onboarding_status", json.dumps(other), update_modified=False)

		skip_as(OWNER, "tour")

		status = json.loads(frappe.db.get_value("User", OWNER, "onboarding_status"))
		self.assertEqual(status["frappecrm_onboarding_status"], other["frappecrm_onboarding_status"])
		self.assertEqual(status[STATUS_KEY], [{"name": "tour", "skipped": 1}])

	def test_a_required_step_cannot_be_skipped(self):
		self.assertRaises(frappe.ValidationError, skip_as, OWNER, "team", "company_details")
		self.assertFalse(steps_by_name(OWNER)["team"]["is_skipped"])

	def test_an_unknown_step_cannot_be_skipped(self):
		self.assertRaises(frappe.ValidationError, skip_as, OWNER, "anything")

	def test_no_steps_is_an_error(self):
		self.assertRaises(frappe.ValidationError, skip_as, OWNER)

	def test_resetting_brings_skipped_steps_back(self):
		set_skipped(OWNER, ["team", "crm", "tour"])

		steps = {step["name"]: step for step in reset_as(OWNER, "team", "tour")}

		self.assertFalse(steps["team"]["is_skipped"])
		self.assertFalse(steps["tour"]["is_done"])
		self.assertTrue(steps["crm"]["is_skipped"])

	def test_a_done_step_stays_done_after_reset(self):
		make_partner_admin(PARTNER, MEMBER, access="Member")
		set_skipped(OWNER, ["team"])
		self.assertFalse(steps_by_name(OWNER)["team"]["can_reset"])

		team = {step["name"]: step for step in reset_as(OWNER, "team")}["team"]

		self.assertTrue(team["is_done"])

	def test_an_unknown_step_cannot_be_reset(self):
		self.assertRaises(frappe.ValidationError, reset_as, OWNER, "anything")

	def test_a_member_cannot_skip_or_reset(self):
		make_partner_admin(PARTNER, MEMBER, access="Member")

		self.assertRaises(frappe.PermissionError, skip_as, MEMBER, "team")
		self.assertRaises(frappe.PermissionError, reset_as, MEMBER, "team")

	def test_an_unapproved_partner_cannot_skip(self):
		frappe.db.set_value("Partner", PARTNER, "verification_status", "Pending")

		self.assertRaises(frappe.PermissionError, skip_as, OWNER, "team")
