# Copyright (c) 2026, Isha and contributors
# For license information, please see license.txt

"""What the partner records on a Data tab: a customer's implementation and company, and the
few of those a lead has."""

import re

import frappe
from frappe import _

TEXT_FIELDS = (
	"project_scope",
	"hosting",
	"not_on_cloud_reason",
	"site_url",
	"server_name",
	"cloud_email",
	"website",
	"state",
	"company_description",
)
NUMBER_FIELDS = ("deal_value", "users", "hosting_cost", "annual_revenue")
AMOUNT_FIELDS = ("deal_value", "hosting_cost", "annual_revenue")
# A lead's own, copied to the customer when the lead is won.
LEAD_FIELDS = ("project_scope", "users", "website", "state", "annual_revenue", "company_description")
NOT_ON_CLOUD = "Not on Frappe Cloud"
# The sanitizer strips anything that reads as a tag, without saying so.
TAG = re.compile(r"<[a-z/!]", re.IGNORECASE)


def details_of(name: str) -> dict:
	doc = frappe.get_doc("Partner Customer", name)
	return {
		**{field: doc.get(field) or "" for field in TEXT_FIELDS},
		**{field: doc.get(field) or "" for field in NUMBER_FIELDS},
		"starter_packs": _named_packs([row.starter_pack for row in doc.starter_packs]),
	}


def lead_details_of(name: str) -> dict:
	values = frappe.db.get_value("Partner Lead", name, LEAD_FIELDS, as_dict=True)
	return {
		**{field: values[field] or "" for field in LEAD_FIELDS},
		"starter_packs": _named_packs(picked_packs("Partner Lead", name)),
	}


def picked_packs(doctype: str, name: str) -> list[str]:
	return frappe.get_all(
		"Partner Customer Pack",
		filters={"parenttype": doctype, "parent": name},
		pluck="starter_pack",
		order_by="idx asc",
	)


def _named_packs(keys: list[str]) -> list[dict]:
	# Named here: a pack no longer sold isn't in the catalog.
	names = dict(
		frappe.get_all("Starter Pack", filters={"name": ["in", keys or [""]]}, fields=["name", "pack_name"], as_list=True)
	)
	return [{"value": key, "label": names.get(key, key)} for key in keys]


def set_details(doc, values: dict) -> None:
	"""Sets the fields that were sent; the others are left as they are."""
	for field in TEXT_FIELDS:
		if field in values:
			text = (values[field] or "").strip()
			if TAG.search(text):
				frappe.throw(_("{0} can't have text inside < >.").format(_(doc.meta.get_label(field))))
			doc.set(field, text)
	if {"hosting", "not_on_cloud_reason"} & values.keys() and doc.hosting == NOT_ON_CLOUD and not doc.not_on_cloud_reason:
		frappe.throw(_("Add a reason for not using Frappe Cloud."))
	for field in NUMBER_FIELDS:
		if field in values:
			number = frappe.utils.flt(values[field], 2) if field in AMOUNT_FIELDS else frappe.utils.cint(values[field])
			if number < 0:
				frappe.throw(_("{0} can't be negative.").format(_(doc.meta.get_label(field))))
			doc.set(field, number)
	if "starter_packs" in values:
		# Rows that stay are kept, so the history only records what was ticked or unticked.
		rows = {row.starter_pack: row for row in doc.starter_packs}
		keys = dict.fromkeys(values["starter_packs"] or [])
		doc.set("starter_packs", [rows.get(key) or {"starter_pack": key} for key in keys])
