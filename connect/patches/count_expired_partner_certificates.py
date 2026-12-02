# Copyright (c) 2026
# For license information, please see license.txt

import frappe


def execute():
	"""Recounts each partner's certificates: an expired one counts again now that Connect ignores expiry."""
	from connect.partner.doctype.partner_certificate.partner_certificate import recount_certificates

	partners = frappe.get_all("Partner Certificate", filters={"partner": ["is", "set"]}, pluck="partner", distinct=True)
	for partner in partners:
		recount_certificates(partner)
