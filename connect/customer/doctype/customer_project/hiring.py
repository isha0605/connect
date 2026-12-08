# Copyright (c) 2026, Isha and contributors
# For license information, please see license.txt

import math

import frappe
from frappe import _
from frappe.utils import add_days, cint, get_url, now_datetime

from connect.customer.doctype.customer.customer import get_customer_for_user
from connect.customer.doctype.customer_project.customer_project import (
	OPEN_QUOTE_STATUSES,
	get_own_project,
	project_dict,
)
from connect.customer.doctype.customer_project.project_notifications import offer_line
from connect.permissions import _check_can_read, _get_partner_admins, _is_partner_admin

# A request the partner hasn't answered by then is withdrawn, so the customer can hire someone else.
HIRE_REQUEST_EXPIRY_DAYS = 7


def hire_partner(quote: str) -> dict:
	"""Ask the partner behind a quote to take the project on. The project waits in Hiring until
	the partner accepts or declines, the customer cancels, or the request expires."""
	row = frappe.get_doc("Project Quote", quote)
	doc = get_own_project(row.customer_project)
	if doc.status != "Shared":
		frappe.throw(_("This project already has a partner."))
	if row.status not in OPEN_QUOTE_STATUSES:
		frappe.throw(_("Only a partner who has quoted can be hired."))

	row.update(
		{
			"status_before_hire": row.status,
			"status": "Hire Requested",
			"decline_reason": None,
			"hire_withdrawn_on": None,
			"hire_withdrawal_reason": None,
		}
	)
	# Only System Managers write projects and quotes; get_own_project checked the caller owns this one.
	# The quote owns the hire: saving it puts the project in Hiring.
	row.save(ignore_permissions=True)
	doc.reload()

	_post_hire_request(doc, row)
	_email_partner_owners(doc, row)
	return project_dict(doc)


def respond_to_hire(quote: str, accept, reason: str | None = None) -> dict:
	"""The partner's answer to a hire request. Accepting makes them the project's partner.
	Declining needs a reason, frees the project, and the customer sees why."""
	row = frappe.get_doc("Project Quote", quote)
	if not _is_partner_admin(row.partner, frappe.session.user):
		frappe.throw(_("Only the partner's admin can answer a hire request."), frappe.PermissionError)
	if row.status != "Hire Requested":
		frappe.throw(_("This hire request has already been answered or withdrawn."))

	doc = frappe.get_doc("Customer Project", row.customer_project)
	if cint(accept):
		_accept(doc, row)
	else:
		_decline(doc, row, (reason or "").strip())
	return {"quote": row.name, "status": row.status}


def cancel_hire_request(name: str, reason: str) -> dict:
	"""The customer takes back a hire request the partner hasn't answered yet. The partner reads
	their reason in the thread, and their lead is lost until the customer asks again."""
	doc = get_own_project(name)
	if doc.status != "Hiring":
		frappe.throw(_("There's no hire request waiting for an answer."))
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("Tell the partner why you're withdrawing the request."))

	company_name = _company_name(doc.partner)
	message = _("{0} withdrew the hire request for {1}. Reason: {2}").format(
		_customer_company(doc), doc.project_name, reason
	)
	_withdraw(doc, message, {"hire_withdrawn_on": now_datetime(), "hire_withdrawal_reason": reason})
	doc.reload()
	return {"company_name": company_name, **project_dict(doc)}


def hire_request_statuses(thread: str) -> dict:
	"""Where each hire request card in a thread stands, by message: its quote's status, the
	reason when the partner declined, and whether the caller can still answer it. A customer
	can ask the same partner again after cancelling, so only the newest card for a quote
	follows it; the older ones were withdrawn."""
	_check_can_read(thread, frappe.session.user)
	return hire_card_statuses(thread)


def hire_card_statuses(thread: str) -> dict:
	"""hire_request_statuses for a caller that has already scoped the thread to the user."""
	user = frappe.session.user
	quotes = {
		row.name: row
		for row in frappe.get_all(
			"Project Quote",
			filters={"thread": thread},
			fields=["name", "partner", "status", "decline_reason"],
		)
	}
	cards = frappe.get_all(
		"Connect Message",
		filters={"thread": thread, "message_type": "Hire Request"},
		fields=["name", "content"],
		order_by="creation desc",
	)

	statuses, seen = {}, set()
	for card in cards:
		quote = quotes.get((frappe.parse_json(card.content) or {}).get("quote"))
		if not quote or quote.name in seen:
			statuses[card.name] = {"status": "Withdrawn", "decline_reason": None, "can_answer": False}
			continue
		seen.add(quote.name)
		statuses[card.name] = {
			"status": quote.status,
			"decline_reason": quote.decline_reason,
			"can_answer": quote.status == "Hire Requested" and _is_partner_admin(quote.partner, user),
		}
	return statuses


def quote_card_statuses(thread: str) -> dict:
	"""Where each brief's current Quote card in a thread stands, by message: the quote's status,
	its project, the quote and its partner as the hire dialog shows them, and whether the caller
	can hire from it. Only the project's owner can, while it has no partner and the quote is open.
	Older cards were replaced, so they have no entry."""
	user = frappe.session.user
	_check_can_read(thread, user)

	Quote = frappe.qb.DocType("Project Quote")
	Project = frappe.qb.DocType("Customer Project")
	Partner = frappe.qb.DocType("Partner")
	rows = (
		frappe.qb.from_(Quote)
		.join(Project)
		.on(Project.name == Quote.customer_project)
		.left_join(Partner)
		.on(Partner.name == Quote.partner)
		.select(
			Quote.name, Quote.status, Quote.quote_message, Quote.partner, Quote.amount, Quote.currency, Quote.timeline_weeks,
			Partner.company_name, Partner.logo, Partner.tier, Partner.city, Partner.country, Project.project_name, Project.status.as_("project_status"), Project.user.as_("project_owner"),
		)
		.where((Quote.thread == thread) & Quote.quote_message.isnotnull())
		.run(as_dict=True)
	)
	return {
		row.quote_message: {
			"quote": row.name,
			"status": row.status,
			"project_name": row.project_name,
			"company_name": row.company_name or row.partner,
			**{field: row[field] for field in ("amount", "currency", "timeline_weeks", "logo", "tier", "city", "country")},
			"can_hire": row.project_owner == user
			and row.project_status == "Shared"
			and row.status in OPEN_QUOTE_STATUSES,
		}
		for row in rows
	}


def expire_hire_requests() -> None:
	"""Daily: withdraws the hire requests nobody answered in time."""
	cutoff = add_days(now_datetime(), -HIRE_REQUEST_EXPIRY_DAYS)
	for name in frappe.get_all(
		"Customer Project", filters={"status": "Hiring", "hire_requested_on": ["<", cutoff]}, pluck="name"
	):
		try:
			doc = frappe.get_doc("Customer Project", name)
			_withdraw(
				doc,
				_("{0} didn't answer the hire request for {1} within {2} days, so it was withdrawn.").format(
					_company_name(doc.partner), doc.project_name, HIRE_REQUEST_EXPIRY_DAYS
				),
			)
			frappe.db.commit()  # nosemgrep: one project's failure shouldn't undo the others
		except Exception:
			frappe.db.rollback()
			frappe.log_error(title=f"Could not expire the hire request for {name}")


def get_hire_days_left(requested_on) -> int:
	"""Whole days until an unanswered hire request expires. Never below 1: the daily
	expiry job can leave a request open for a few hours past its deadline."""
	remaining = add_days(requested_on, HIRE_REQUEST_EXPIRY_DAYS) - now_datetime()
	return max(1, math.ceil(remaining.total_seconds() / 86400))


def _accept(doc, row):
	row.update({"status": "Hired", "responded_on": now_datetime()})
	# Only System Managers write projects and quotes; respond_to_hire checked the caller is the partner's admin.
	# Saving the quote hires the project, wins the lead and adds the partner's customer.
	row.save(ignore_permissions=True)
	_post_system_message(
		row.thread,
		_("{0} accepted the hire for {1}.").format(_company_name(row.partner), doc.project_name),
	)


def _decline(doc, row, reason: str):
	if not reason:
		frappe.throw(_("Tell the customer why you're declining."))

	row.update({"status": "Hire Declined", "responded_on": now_datetime(), "decline_reason": reason})
	# As in _accept: respond_to_hire checked the caller is the partner's admin. The project is freed.
	row.save(ignore_permissions=True)
	# The partner's reason as their own message, so the customer reads it in the chat.
	if row.thread:
		frappe.get_doc("Connect Thread", row.thread).post_text_message(
			"\n".join([_("I can't take on {0} right now.").format(doc.project_name), _("Reason: {0}").format(reason)])
		)


def _withdraw(doc, message: str, withdrawal: dict | None = None):
	"""Puts the quote back where it was before the request, and the project back to Shared.
	`withdrawal` records the customer's own cancel; an expired request has none."""
	row = frappe.get_doc("Project Quote", doc.hired_quote)
	row.update({"status": row.status_before_hire or "Quoted", "status_before_hire": None, **(withdrawal or {})})
	# The customer's own cancel (get_own_project checked) or the daily expiry job. The project is freed.
	row.save(ignore_permissions=True)
	_post_system_message(row.thread, message)


def _post_hire_request(doc, row):
	"""The request as a card in the customer's thread with the partner, where the partner answers it."""
	# A card the hire posts, not a message the customer types; the thread is their own quote's.
	frappe.get_doc(
		{
			"doctype": "Connect Message",
			"thread": row.thread,
			"sender": frappe.session.user,
			"message_type": "Hire Request",
			"content": frappe.as_json(
				{
					"quote": row.name,
					"project": doc.name,
					"project_name": doc.project_name,
					"amount": row.amount,
					"currency": row.currency,
					"weeks": row.timeline_weeks,
				}
			),
		}
	).insert(ignore_permissions=True)


def _post_system_message(thread: str | None, content: str):
	if thread:
		frappe.get_doc("Connect Thread", thread).post_system_message(content)


def _email_partner_owners(doc, row):
	for owner in _get_partner_admins(row.partner):
		frappe.enqueue(
			"connect.customer.doctype.customer_project.hiring.send_hire_request_email",
			queue="short",
			enqueue_after_commit=True,
			admin=owner,
			project=doc.name,
			quote=row.name,
		)


def send_hire_request_email(admin: str, project: str, quote: str):
	"""Background job: a hire request is easy to miss in the in-app notification alone."""
	doc = frappe.get_doc("Customer Project", project)
	row = frappe.get_doc("Project Quote", quote)
	company = _customer_company(doc)
	try:
		frappe.sendmail(
			recipients=[frappe.db.get_value("User", admin, "email") or admin],
			subject=_("{0} wants to hire you for {1}").format(company, doc.project_name),
			template="connect_notice",
			args={
				"tag": _("Hire request"),
				"heading": _("{0} wants to hire you").format(company),
				"paragraphs": [_("{0} accepted your quote and wants you to take the project on.").format(company)],
				"rows": [(_("Project"), doc.project_name), (_("Your quote"), offer_line(row))],
				"action": {"label": _("Open the conversation"), "link": get_url(f"/connect/messaging?thread={row.thread}")},
				"note": _("Accept or decline it within {0} days.").format(HIRE_REQUEST_EXPIRY_DAYS),
			},
			now=True,
		)
	except Exception:
		frappe.log_error(title=f"Hire request email failed for {quote}")


def _company_name(partner: str | None) -> str:
	return (frappe.db.get_value("Partner", partner, "company_name") if partner else None) or partner or ""


def _customer_company(doc) -> str:
	return frappe.db.get_value("Customer", get_customer_for_user(doc.user), "customer_name") or doc.user
