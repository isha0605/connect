import re
import zlib

from connect.partner.doctype.partner_customer.partner_customer import AWAITING_APPROVAL

CURRENCY = "INR"

# Demo plans and their monthly price, until the real ones come from Frappe Cloud.
DEMO_PLANS = {"Business": 9000, "Starter": 2500}


def customer_billing(records: list) -> dict[str, dict]:
	"""Each Partner Customer's Frappe Cloud sites and MRR, by record name.

	Demo data for now: Connect can't read Frappe Cloud (Central) yet. Every answer says
	is_demo, so the pages mark the numbers as not real. Takes the records together so the
	real version can ask Frappe Cloud once for all of them."""
	return {record.name: _demo_billing(record) for record in records}


def _demo_billing(record) -> dict:
	# Frappe Cloud shares a customer's sites with the partner only once the link is approved.
	if record.stage == AWAITING_APPROVAL:
		return {"sites": [], "mrr": 0, "has_unpaid_invoice": False, "currency": CURRENCY, "is_demo": True}

	slug = re.sub(r"[^a-z0-9]+", "-", (record.customer_name or record.customer).lower()).strip("-")
	is_active = record.stage != "Churned"
	sites = [_demo_site(f"{slug}.frappe.cloud", "Business", is_active)]
	# The same customer always gets the same demo sites.
	if zlib.crc32(record.name.encode()) % 2:
		sites.append(_demo_site(f"{slug}-uat.frappe.cloud", "Starter", is_active))
	# A bill the partner pays is on their own Invoices page, so only the customer's own is flagged.
	has_unpaid_invoice = record.billing_by == "Customer" and is_active and len(sites) > 1
	return {
		"sites": sites,
		"mrr": sum(site["amount"] for site in sites),
		"has_unpaid_invoice": has_unpaid_invoice,
		"currency": CURRENCY,
		"is_demo": True,
	}


def _demo_site(name: str, plan: str, is_active: bool) -> dict:
	return {
		"name": name,
		"plan": plan,
		"amount": DEMO_PLANS[plan] if is_active else 0,
		"currency": CURRENCY,
		"region": "Mumbai",
		"status": "Active" if is_active else "Suspended",
		"apps": ["ERPNext"],
	}
