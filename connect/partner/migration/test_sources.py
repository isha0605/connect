# Copyright (c) 2026
# See license.txt

from types import SimpleNamespace
from unittest.mock import patch

import frappe
import requests
from frappe.frappeclient import FrappeException
from frappe.tests import IntegrationTestCase
from requests.adapters import HTTPAdapter

from connect.partner.migration import frappe_io, press
from connect.partner.migration.sources import (
	SourceError,
	get_frappe_io_client,
	get_where_in,
	make_patient,
	read,
)


class FakeClient:
	"""Answers list reads from records in memory, as a Frappe site's API would, and counts requests."""

	def __init__(self, records: dict[str, list[dict]]):
		self.records = records
		self.requests = 0

	def get_list(self, doctype, fields, filters=None, order_by=None, limit_page_length=None):
		self.requests += 1
		rows = [row for row in self.records.get(doctype, []) if _matches(row, filters)]
		if fields == ["*"]:
			return [dict(row) for row in rows]
		return [{field: row.get(field) for field in fields} for row in rows]


def _matches(row: dict, filters) -> bool:
	if isinstance(filters, dict):
		filters = [
			[field, *(value if isinstance(value, list) else ["=", value])] for field, value in filters.items()
		]
	for field, operator, value in filters or []:
		if operator == "=" and row.get(field) != value:
			return False
		if operator == "is" and not row.get(field):
			return False
		if operator == "in" and row.get(field) not in value:
			return False
	return True


class TestFrappeIoSource(IntegrationTestCase):
	def test_only_enabled_partners_are_read_in_one_request_with_links_as_table_rows(self):
		client = FakeClient(
			{
				"Partner": [
					{
						"name": "A/B Partner LLP",
						"enabled": 1,
						"industry_type": "Retail",
						"custom_countries_served": "India",
						"account_number": "000123",
					},
					{
						"name": "No Links LLP",
						"enabled": 1,
						"industry_type": None,
						"custom_countries_served": "",
					},
					{"name": "Disabled LLP", "enabled": 0, "industry_type": "Retail"},
				],
			}
		)

		linked, unlinked = sorted(read(frappe_io, client)["Partner"], key=lambda partner: partner["name"])

		self.assertEqual(linked["industry_type"], [{"industry": "Retail"}])
		self.assertEqual(linked["custom_countries_served"], [{"country": "India"}])
		self.assertEqual((unlinked["industry_type"], unlinked["custom_countries_served"]), ([], []))
		# The second request reads the partners' certificates.
		self.assertEqual(client.requests, 2)
		self.assertNotIn("account_number", linked)

	def test_only_the_read_partners_certificates_are_read(self):
		client = FakeClient(
			{
				"Partner": [{"name": "Enabled LLP", "enabled": 1}, {"name": "Disabled LLP", "enabled": 0}],
				"LMS Certificate": [
					{"name": "CERT-1", "partner": "Enabled LLP", "member_email": "a@a.test", "is_paid": 1},
					{"name": "CERT-2", "partner": "Disabled LLP", "member_email": "b@b.test"},
					{"name": "CERT-3", "partner": None, "member_email": "c@c.test"},
				],
			}
		)

		(certificate,) = read(frappe_io, client)["LMS Certificate"]

		self.assertEqual((certificate["name"], certificate["member_email"]), ("CERT-1", "a@a.test"))
		self.assertNotIn("is_paid", certificate)

	def test_a_missing_connection_stops_before_anything_is_read(self):
		with self.assertRaisesRegex(frappe.ValidationError, "frappe.io connection"):
			get_frappe_io_client()


class TestPressSource(IntegrationTestCase):
	def setUp(self):
		client = FakeClient(
			{
				"Team": [
					{
						"name": "team-partner",
						"user": "x@a.test",
						"partner_email": "a@a.test",
						"billing_name": "A",
						"erpnext_partner": 1,
					},
					{"name": "team-by-owner", "user": "b@b.test", "partner_email": None, "erpnext_partner": 1},
					# A customer of the partner: Press notes the partner's email on its team too.
					{"name": "team-of-a-customer", "user": "f@f.test", "partner_email": "a@a.test"},
					{"name": "team-applying", "user": "c@c.test", "partner_email": None},
					{"name": "team-rejected", "user": "d@d.test", "partner_email": None},
					{"name": "team-customer", "user": "e@e.test", "partner_email": None},
				],
				"Partner Onboarding": [
					{"name": "PONB-1", "team": "team-applying", "status": "Pending Review"},
					{"name": "PONB-2", "team": "team-rejected", "status": "Rejected"},
					{"name": "PONB-3", "team": "team-partner", "status": "Approved"},
					{"name": "PONB-4", "team": None, "status": "Pending Review"},
				],
				"Partner Certificate": [
					{"name": "PCERT-1", "team": "team-partner"},
					{"name": "PCERT-2", "team": "team-customer"},
				],
				"Partner Audit": [{"name": "ADT-1", "partner_team": "team-by-owner"}],
				"Partner Non Conformance": [{"name": "NC-1", "partner_team": "team-customer"}],
			}
		)
		self.records = read(press, client, {"a@a.test", "b@b.test"})

	def test_partner_teams_by_either_email_and_applying_teams_are_read_with_three_columns(self):
		teams = sorted(self.records["Team"], key=lambda team: team["name"])

		self.assertEqual(
			teams,
			[
				{"name": "team-applying", "user": "c@c.test", "partner_email": None},
				{"name": "team-by-owner", "user": "b@b.test", "partner_email": None},
				{"name": "team-partner", "user": "x@a.test", "partner_email": "a@a.test"},
			],
		)

	def test_a_partners_customer_team_isnt_read(self):
		self.assertNotIn("team-of-a-customer", [team["name"] for team in self.records["Team"]])

	def test_only_onboardings_pending_review_with_a_team_are_read(self):
		self.assertEqual([row["name"] for row in self.records["Partner Onboarding"]], ["PONB-1"])

	def test_only_the_read_teams_records_are_read(self):
		self.assertEqual([row["name"] for row in self.records["Partner Certificate"]], ["PCERT-1"])
		self.assertEqual([row["name"] for row in self.records["Partner Audit"]], ["ADT-1"])
		self.assertEqual(self.records["Partner Non Conformance"], [])


class TestReadingByValues(IntegrationTestCase):
	def test_values_are_sent_100_at_a_time(self):
		names = [f"team-{number}" for number in range(250)]
		client = FakeClient({"Team": [{"name": name} for name in names]})

		rows = get_where_in(client, "Team", ["name"], "name", names)

		self.assertEqual(sorted(row["name"] for row in rows), sorted(names))
		self.assertEqual(client.requests, 3)


class TestUnreadableSource(IntegrationTestCase):
	def test_a_refused_or_unreachable_site_names_the_source(self):
		for error in (FrappeException("PermissionError"), requests.ConnectionError("no route")):
			client = FakeClient({})
			client.get_list = lambda *args, error=error, **kwargs: (_ for _ in ()).throw(error)

			with self.assertRaisesRegex(SourceError, "Couldn't read Press"):
				read(press, client, set())


class TestPatientClient(IntegrationTestCase):
	def test_every_request_has_a_time_limit_and_a_few_retries(self):
		client = make_patient(SimpleNamespace(session=requests.Session()))
		adapter = client.session.get_adapter("https://frappe.io/api/resource/Partner")

		with patch.object(HTTPAdapter, "send") as send:
			adapter.send(requests.Request("GET", "https://frappe.io").prepare())

		self.assertEqual(send.call_args.kwargs["timeout"], 60)
		self.assertEqual(adapter.max_retries.total, 4)
		self.assertIn(429, adapter.max_retries.status_forcelist)
