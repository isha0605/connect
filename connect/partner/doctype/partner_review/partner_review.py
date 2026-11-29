# Copyright (c) 2026
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, get_fullname, nowdate

from connect.customer.doctype.customer.customer import get_customer_for_user
from connect.partner.doctype.partner.partner import recompute_rating_from_reviews
from connect.partner.performance_events import send_review_event


HIRED = "Hired on Connect"
CONFIRMED = "Confirmed by customer"
NOT_VERIFIED = "Not verified"
# A review request the customer has accepted, and so may review from.
ACCEPTED = ("Accepted", "Reviewed")


class PartnerReview(Document):
	def validate(self):
		if self.is_new() and is_on_partner_team(self.partner, self.owner):
			frappe.throw(_("You can't review a partner you work for."), frappe.PermissionError)

	def after_insert(self):
		recompute_rating_from_reviews(self.partner)

	def on_update(self):
		recompute_rating_from_reviews(self.partner)
		if self.review_request and self.has_value_changed("review_request"):
			frappe.get_doc("Review Request", self.review_request).mark_reviewed(self.name)
		send_review_event(self)

	def on_trash(self):
		recompute_rating_from_reviews(self.partner, exclude=self.name)

	def refresh_standing(self):
		"""The company's standing with the partner changed, as when it accepts a review request
		after it wrote this review: the review links that request and says how Connect knows them."""
		self.verification, self.review_request = _standing(self.partner, self.customer)
		self.save(ignore_permissions=True)

	@frappe.whitelist()
	def hide(self, reason=None):
		"""Frappe's partner reviewers take a review off the profile and out of the rating."""
		frappe.has_permission(self.doctype, "review", throw=True)
		if not (reason or "").strip():
			frappe.throw(_("Say why the review is hidden."))
		self.update({"is_hidden": 1, "hidden_reason": reason.strip()})
		# Reviewers only read reviews, so a customer's words can't be edited; hiding is theirs to do.
		self.save(ignore_permissions=True)

	@frappe.whitelist()
	def show(self):
		frappe.has_permission(self.doctype, "review", throw=True)
		self.update({"is_hidden": 0, "hidden_reason": None})
		self.save(ignore_permissions=True)


def list_partner_reviews(partner):
	"""Returns a partner's reviews as a plain API call, since Studio's Document List resource isn't guest-accessible."""
	return frappe.get_all(
		"Partner Review",
		filters={"partner": partner, "is_hidden": 0},
		fields=[
			"reviewer_name", "customer", "customer.customer_name as customer_name",
			"rating", "headline", "quote", "reviewed_on", "verification",
			"business_understanding", "implementation_quality", "communication",
			"timeliness", "support", "technical_expertise",
		],
		order_by="reviewed_on desc",
		limit_page_length=100,
	)


def get_my_review_for_partner(partner):
	"""Whether the caller has reviewed the partner, so a review request's link opens the form only
	once, and whether they work for it and so may not review it."""
	user = frappe.session.user
	return {
		"has_reviewed": bool(frappe.db.exists("Partner Review", {"partner": partner, "owner": user})),
		"is_own_partner": is_on_partner_team(partner, user),
	}


def is_on_partner_team(partner: str, user: str) -> bool:
	"""Any active membership counts, not only the firm the user has switched to."""
	return bool(frappe.db.exists("Connect Partner Member", {"partner": partner, "user": user, "is_removed": 0}))


def submit_partner_review(
	partner, rating, headline=None, quote=None,
	business_understanding=None, implementation_quality=None, communication=None,
	timeliness=None, support=None, technical_expertise=None,
):
	"""Adds a review of a partner. Any signed-in user may review, as often as they like; the review
	records whether Connect knows the reviewer's company worked with the partner."""
	if frappe.session.user == "Guest":
		frappe.throw(_("Sign in to review a partner."), frappe.PermissionError)
	customer = get_customer_for_user()
	verification, review_request = _standing(partner, customer) if customer else (NOT_VERIFIED, None)

	rating = cint(rating)
	if rating < 1 or rating > 5:
		frappe.throw(_("Rating must be between 1 and 5."))

	values = {
		"partner": partner,
		"customer": customer,
		"reviewer_name": get_fullname(frappe.session.user),
		"rating": rating,
		"headline": headline,
		"quote": quote,
		"reviewed_on": nowdate(),
		"verification": verification,
		"business_understanding": cint(business_understanding) or None,
		"implementation_quality": cint(implementation_quality) or None,
		"communication": cint(communication) or None,
		"timeliness": cint(timeliness) or None,
		"support": cint(support) or None,
		"technical_expertise": cint(technical_expertise) or None,
	}

	# Only the first review after the request answers it; later ones keep its badge without re-notifying the partner.
	if review_request and frappe.db.get_value("Review Request", review_request, "status") == "Accepted":
		values["review_request"] = review_request

	# Reviewers may not have write access to Partner Review; who may review is checked above.
	doc = frappe.get_doc({"doctype": "Partner Review", **values})
	doc.insert(ignore_permissions=True)
	return {"name": doc.name}


def _standing(partner: str, customer: str) -> tuple[str, str | None]:
	"""How Connect knows the customer worked with the partner, and the review request that shows it, if any."""
	# A hired customer may also have answered the partner's request; the review answers it too.
	request = frappe.db.get_value(
		"Review Request", {"partner": partner, "customer": customer, "status": ["in", ACCEPTED]}, "name"
	)
	if _completed_a_project(partner, customer):
		return HIRED, request
	return (CONFIRMED, request) if request else (NOT_VERIFIED, None)


def _completed_a_project(partner: str, customer: str) -> bool:
	"""Whether someone at the company completed a project with the partner on Connect. A hire
	alone isn't enough: nothing has been delivered yet, and it can still be cancelled."""
	Project = frappe.qb.DocType("Customer Project")
	Member = frappe.qb.DocType("Customer Team Member")
	return bool(
		frappe.qb.from_(Project)
		.join(Member)
		.on(Member.user == Project.user)
		.select(Project.name)
		.where((Project.partner == partner) & (Project.status == "Completed") & (Member.customer == customer))
		.limit(1)
		.run()
	)
