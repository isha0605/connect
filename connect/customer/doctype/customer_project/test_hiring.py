# Copyright (c) 2026
# See license.txt

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, now_datetime

from connect.customer.doctype.customer_project.customer_project import (
	get_project,
	list_quotes,
	my_projects,
	set_quote_status,
	start_project_with_partner,
)
from connect.customer.doctype.customer_project.hiring import (
	HIRE_REQUEST_EXPIRY_DAYS,
	cancel_hire_request,
	expire_hire_requests,
	hire_partner,
	hire_request_statuses,
	respond_to_hire,
)

PARTNER = "_Test Hiring Partner"
BUYER = "hiring.buyer@example.test"
PARTNER_ADMIN = "hiring.partner.admin@example.test"


def make_partner(company_name):
	"""An approved partner: only those are listed and can be sent work."""
	if not frappe.db.exists("Partner", company_name):
		tier = "Gold"
		frappe.get_doc(
			{"doctype": "Partner", "company_name": company_name, "tier": tier, "country": "India"}
		).insert(ignore_permissions=True)
	frappe.db.set_value("Partner", company_name, "verification_status", "Verified")
	return company_name


def make_buyer(email, company):
	if not frappe.db.exists("User", email):
		frappe.get_doc({"doctype": "User", "email": email, "first_name": "Buyer"}).insert(
			ignore_permissions=True
		)
	if not frappe.db.exists("Customer", company):
		frappe.get_doc({"doctype": "Customer", "customer_name": company}).insert(ignore_permissions=True)
	if not frappe.db.exists("Customer Team Member", {"user": email}):
		frappe.get_doc({"doctype": "Customer Team Member", "customer": company, "user": email}).insert(
			ignore_permissions=True
		)
	return email



def complete_a_project(user, partner, status="Completed"):
	"""A project `user` took to `status` with `partner` on Connect."""
	project = frappe.get_doc({"doctype": "Customer Project", "project_name": "_Test Completed Project"}).insert(
		ignore_permissions=True
	)
	project.db_set({"user": user, "partner": partner, "status": status})
	return project

def make_partner_admin(partner, email, access="Owner"):
	if not frappe.db.exists("User", email):
		frappe.get_doc({"doctype": "User", "email": email, "first_name": "Admin"}).insert(
			ignore_permissions=True
		)
	if not frappe.db.exists("Connect Partner Member", {"partner": partner, "user": email}):
		frappe.get_doc(
			{"doctype": "Connect Partner Member", "partner": partner, "user": email, "access": access}
		).insert(ignore_permissions=True)
	return email


# The email goes out in a background job; these tests check the request, not the mail.
def sent_email(job, *args) -> tuple[dict, str]:
	"""Runs an email job with sending stubbed out: what it would send, and the rendered body."""
	with patch("connect.customer.doctype.customer_project.project_notifications.frappe.sendmail") as sendmail:
		job(*args)
	mail = sendmail.call_args.kwargs
	return mail, frappe.render_template(f"templates/emails/{mail['template']}.html", mail["args"])


@patch("connect.customer.doctype.customer_project.hiring.frappe.enqueue")
class TestHiring(IntegrationTestCase):
	def setUp(self):
		from connect.starter_packs.doctype.starter_pack_order.implementation import get_or_open_thread

		frappe.set_user("Administrator")
		self.addCleanup(frappe.set_user, "Administrator")
		# The expiry job commits per project; a test's records must still roll back.
		patch("connect.customer.doctype.customer_project.hiring.frappe.db.commit").start()
		self.addCleanup(patch.stopall)
		make_partner(PARTNER)
		make_partner_admin(PARTNER, PARTNER_ADMIN)
		make_buyer(BUYER, "Hiring Buyer Co")
		customer = frappe.db.get_value("Customer Team Member", {"user": BUYER}, "customer")

		self.project = frappe.get_doc(
			{"doctype": "Customer Project", "project_name": "ERP rollout", "status": "Shared", "user": BUYER}
		).insert(ignore_permissions=True)
		self.project.db_set("user", BUYER)
		thread = get_or_open_thread(customer, PARTNER, BUYER)
		self.quote = frappe.get_doc(
			{
				"doctype": "Project Quote",
				"customer_project": self.project.name,
				"partner": PARTNER,
				"thread": thread,
				"status": "Interested",
				"amount": 875000,
				"timeline_weeks": 8,
			}
		).insert(ignore_permissions=True)
		# Every test here shares the thread and its lead, which an earlier accepted hire leaves Won.
		frappe.db.set_value("Partner Lead", self.quote.lead, {"stage": "Open", "lost_reason": None})
		frappe.set_user(BUYER)

	def request(self):
		frappe.set_user(BUYER)
		return hire_partner(self.quote.name)

	def answer(self, accept, reason=None, user=PARTNER_ADMIN):
		frappe.set_user(user)
		return respond_to_hire(self.quote.name, accept, reason)

	def states(self):
		return (
			frappe.db.get_value("Customer Project", self.project.name, "status"),
			frappe.db.get_value("Project Quote", self.quote.name, "status"),
		)

	def test_hiring_asks_the_partner_and_waits(self, enqueue):
		project = self.request()
		self.assertEqual(self.states(), ("Hiring", "Hire Requested"))
		self.assertEqual(frappe.db.get_value("Partner Lead", self.quote.lead, "stage"), "Ready to Close")
		self.assertFalse(project["hired"]["confirmed"])
		self.assertIsNone(project["hired"]["central_setup_url"])
		self.assertFalse(frappe.db.get_value("Customer Project", self.project.name, "cloud_link_status"))

		card = frappe.get_all(
			"Connect Message",
			filters={"thread": self.quote.thread, "message_type": "Hire Request"},
			pluck="content",
		)
		self.assertEqual(frappe.parse_json(card[0])["quote"], self.quote.name)
		self.assertEqual(enqueue.call_args.kwargs["admin"], PARTNER_ADMIN)

	def test_the_partners_bell_names_the_project(self, enqueue):
		self.request()
		subjects = [call.kwargs["doc"]["subject"] for call in enqueue.call_args_list if "doc" in call.kwargs]
		self.assertIn("Hire request: ERP rollout", subjects)

	def test_the_partner_accepting_makes_them_the_projects_partner(self, enqueue):
		self.request()
		self.answer(accept=1)
		self.assertEqual(self.states(), ("Hired", "Hired"))
		self.assertEqual(
			frappe.db.get_value("Customer Project", self.project.name, "cloud_link_status"), "Pending"
		)
		frappe.set_user(BUYER)
		self.assertTrue(get_project(self.project.name)["hired"]["confirmed"])

	def test_the_projects_list_waits_on_the_partner_until_they_accept(self, enqueue):
		self.request()
		row = self.list_row()
		self.assertFalse(row["hired"])
		self.assertTrue(row["awaiting_partner"])
		self.assertEqual(row["hire_days_left"], HIRE_REQUEST_EXPIRY_DAYS)

		self.answer(accept=1)
		frappe.set_user(BUYER)
		row = self.list_row()
		self.assertTrue(row["hired"])
		self.assertFalse(row["awaiting_partner"])

	def list_row(self):
		return next(row for row in my_projects() if row["project"] == self.project.name)

	def test_declining_needs_a_reason_and_frees_the_project(self, enqueue):
		self.request()
		with self.assertRaises(frappe.ValidationError):
			self.answer(accept=0, reason=" ")
		self.answer(accept=0, reason="We're fully booked until March.")

		self.assertEqual(self.states(), ("Shared", "Hire Declined"))
		frappe.set_user(BUYER)
		project = get_project(self.project.name)
		self.assertIsNone(project["hired"])
		row = next(row for row in list_quotes(self.project.name) if row.name == self.quote.name)
		self.assertEqual((row.status, row.decline_reason), ("Hire Declined", "We're fully booked until March."))

	def test_the_partner_declines_in_their_own_message(self, enqueue):
		self.request()
		self.answer(accept=0, reason="We're fully booked until March.")

		message = frappe.get_last_doc("Connect Message", filters={"thread": self.quote.thread})
		self.assertEqual((message.message_type, message.sender), ("Text", PARTNER_ADMIN))
		self.assertEqual(
			message.content, "I can't take on ERP rollout right now.\nReason: We're fully booked until March."
		)

	def test_the_customer_is_emailed_why_the_partner_declined(self, enqueue):
		from connect.customer.doctype.customer_project.project_notifications import send_hire_declined_email

		self.request()
		self.answer(accept=0, reason="We're fully booked until March.")
		jobs = [call.args[0] for call in enqueue.call_args_list if call.args]
		self.assertIn("connect.customer.doctype.customer_project.project_notifications.send_hire_declined_email", jobs)

		frappe.set_user("Administrator")
		with patch("connect.customer.doctype.customer_project.project_notifications.frappe.sendmail") as sendmail:
			send_hire_declined_email(self.quote.name)
		mail = sendmail.call_args.kwargs
		self.assertEqual(mail["recipients"], [BUYER])
		self.assertEqual(mail["subject"], f"{PARTNER} declined your hire request for ERP rollout")
		for part in ("₹8,75,000", "8 weeks", "fully booked until March", "Choose another partner", f"custom-implementation?project={self.project.name}"):
			self.assertIn(part, str(mail["args"]))

	def test_the_customer_is_emailed_when_the_partner_accepts(self, enqueue):
		from connect.customer.doctype.customer_project.project_notifications import send_hired_email

		self.request()
		self.answer(accept=1)
		jobs = [call.args[0] for call in enqueue.call_args_list if call.args]
		self.assertIn("connect.customer.doctype.customer_project.project_notifications.send_hired_email", jobs)

		frappe.set_user("Administrator")
		mail, html = sent_email(send_hired_email, self.project.name)
		self.assertEqual(mail["recipients"], [BUYER])
		self.assertEqual(mail["subject"], f"{PARTNER} accepted your project ERP rollout")
		for part in ("₹8,75,000", "8 weeks", "Open your project"):
			self.assertIn(part, html)

	def test_the_customer_is_emailed_a_new_quote(self, enqueue):
		from connect.customer.doctype.customer_project.project_notifications import send_new_quote_email

		mail, html = sent_email(send_new_quote_email, self.quote.name)
		self.assertEqual(mail["recipients"], [BUYER])
		self.assertEqual(mail["subject"], f"New quote from {PARTNER} for ERP rollout")
		for part in ("₹8,75,000", "8 weeks", "Review the quote", f"project={self.project.name}"):
			self.assertIn(part, html)

	def hire_cards(self):
		return frappe.get_all(
			"Connect Message",
			filters={
				"thread": self.quote.thread,
				"message_type": "Hire Request",
				"content": ["like", f'%"{self.quote.name}"%'],
			},
			pluck="name",
			order_by="creation asc",
		)

	def test_the_card_shows_who_can_still_answer(self, enqueue):
		self.request()
		(card,) = self.hire_cards()
		frappe.set_user(PARTNER_ADMIN)
		self.assertTrue(hire_request_statuses(self.quote.thread)[card]["can_answer"])
		frappe.set_user(BUYER)
		self.assertEqual(
			hire_request_statuses(self.quote.thread)[card],
			{"status": "Hire Requested", "decline_reason": None, "can_answer": False},
		)

	def test_asking_again_leaves_the_older_card_withdrawn(self, enqueue):
		self.request()
		cancel_hire_request(self.project.name, "Budget changed")
		self.request()
		self.answer(accept=1)
		older, newer = self.hire_cards()
		statuses = hire_request_statuses(self.quote.thread)
		self.assertEqual((statuses[older]["status"], statuses[newer]["status"]), ("Withdrawn", "Hired"))

	def test_outsiders_cant_read_a_threads_hire_requests(self, enqueue):
		outsider = make_buyer("hiring.outsider@example.test", "Outsider Co")
		frappe.set_user(outsider)
		with self.assertRaises(frappe.PermissionError):
			hire_request_statuses(self.quote.thread)

	def test_only_the_partners_admin_can_answer(self, enqueue):
		self.request()
		with self.assertRaises(frappe.PermissionError):
			self.answer(accept=1, user=BUYER)

	def test_an_answered_request_cant_be_answered_again(self, enqueue):
		self.request()
		self.answer(accept=1)
		with self.assertRaises(frappe.ValidationError):
			self.answer(accept=0, reason="Changed our mind")

	def test_cancelling_puts_the_quote_back_where_it_was(self, enqueue):
		self.request()
		cancel_hire_request(self.project.name, "Budget changed")
		self.assertEqual(self.states(), ("Shared", "Interested"))
		with self.assertRaises(frappe.ValidationError):
			self.answer(accept=1)

	def test_only_the_projects_owner_can_cancel(self, enqueue):
		self.request()
		frappe.set_user(PARTNER_ADMIN)
		with self.assertRaises(frappe.PermissionError):
			cancel_hire_request(self.project.name, "Budget changed")

	def test_a_requested_quote_cant_be_shortlisted_or_dropped(self, enqueue):
		self.request()
		with self.assertRaises(frappe.ValidationError):
			set_quote_status(self.quote.name, "Not Interested")

	def test_an_unanswered_request_expires_after_a_week(self, enqueue):
		self.request()
		frappe.set_user("Administrator")
		frappe.db.set_value(
			"Customer Project",
			self.project.name,
			"hire_requested_on",
			add_days(now_datetime(), -HIRE_REQUEST_EXPIRY_DAYS - 1),
		)
		expire_hire_requests()
		self.assertEqual(self.states(), ("Shared", "Interested"))

	def test_a_recent_request_doesnt_expire(self, enqueue):
		self.request()
		frappe.set_user("Administrator")
		expire_hire_requests()
		self.assertEqual(self.states(), ("Hiring", "Hire Requested"))

	def test_withdrawing_needs_a_reason(self, enqueue):
		self.request()
		with self.assertRaises(frappe.ValidationError):
			cancel_hire_request(self.project.name, "  ")
		self.assertEqual(self.states(), ("Hiring", "Hire Requested"))

	def test_withdrawing_tells_the_partner_why_and_loses_their_lead(self, enqueue):
		# Another open requirement keeps a lead open, and earlier tests leave theirs in this lead.
		frappe.db.set_value(
			"Project Quote", {"lead": self.quote.lead, "name": ["!=", self.quote.name]}, "status", "Partner Declined"
		)
		self.request()
		cancel_hire_request(self.project.name, "Budget changed")
		quote = frappe.db.get_value(
			"Project Quote", self.quote.name, ["lead", "hire_withdrawn_on", "hire_withdrawal_reason"], as_dict=True
		)
		self.assertTrue(quote.hire_withdrawn_on)
		self.assertEqual(quote.hire_withdrawal_reason, "Budget changed")
		self.assertEqual(
			frappe.db.get_value("Partner Lead", quote.lead, ["stage", "lost_reason"]),
			("Lost", "Customer withdrew the hire request"),
		)
		self.assertIn("Reason: Budget changed", self.last_system_message())

	def test_asking_again_makes_the_lead_ready_to_close_and_clears_the_withdrawal(self, enqueue):
		self.request()
		cancel_hire_request(self.project.name, "Budget changed")
		self.request()
		quote = frappe.db.get_value("Project Quote", self.quote.name, ["lead", "hire_withdrawn_on"], as_dict=True)
		self.assertIsNone(quote.hire_withdrawn_on)
		self.assertEqual(frappe.db.get_value("Partner Lead", quote.lead, "stage"), "Ready to Close")

	def last_system_message(self):
		return frappe.get_all(
			"Connect Message",
			filters={"thread": self.quote.thread, "message_type": "System"},
			pluck="content",
			order_by="creation desc",
			limit=1,
		)[0]

	def test_withdrawing_keeps_when_the_brief_was_first_shared(self, enqueue):
		shared_on = frappe.db.get_value("Customer Project", self.project.name, "shared_on")
		self.request()
		cancel_hire_request(self.project.name, "Budget changed")
		self.assertEqual(frappe.db.get_value("Customer Project", self.project.name, "shared_on"), shared_on)


# What the project questions send, every question answered.
PROJECT_ANSWERS = {
	"country": "India",
	"company_size": "11-50",
	"industries": ["Retail"],
	"apps": ["ERPNext"],
	"operations": "spreadsheets",
	"problems": ["stock_visibility"],
	"budget": "₹5 to 15 lakh",
	"description": "We export cotton fabric to Europe.",
}


def make_project(**answers):
	"""A project saved the way every entry point saves one, as the signed-in buyer."""
	doc = frappe.new_doc("Customer Project")
	doc.set_answers({**PROJECT_ANSWERS, **answers})
	doc.check_answers()
	return doc.insert(ignore_permissions=True)


class TestStartProjectWithPartner(IntegrationTestCase):
	"""Connect on a partner's profile or card: the project questions' answers become a project,
	sent to that partner as the customer's Requirement card."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(frappe.db.rollback)
		make_partner(PARTNER)
		make_partner_admin(PARTNER, PARTNER_ADMIN)
		make_buyer(BUYER, "Hiring Buyer Co")

	def start(self, partner=PARTNER, as_user=BUYER, **answers):
		frappe.set_user(as_user)
		try:
			return start_project_with_partner(partner, answers={**PROJECT_ANSWERS, **answers})
		finally:
			frappe.set_user("Administrator")

	def test_a_partner_not_yet_approved_cannot_be_sent_a_project(self):
		frappe.db.set_value("Partner", PARTNER, "verification_status", "Pending Review")
		with self.assertRaisesRegex(frappe.ValidationError, "can't take messages yet"):
			self.start()

	def test_the_project_is_sent_to_the_partner_as_a_requirement(self):
		result = self.start(description="A warehouse rollout")

		project = frappe.get_doc("Customer Project", result["project"]["name"])
		self.assertEqual((project.status, project.shared_count, project.user), ("Shared", 1, BUYER))
		card = frappe.get_all(
			"Connect Message",
			filters={"thread": result["thread"], "message_type": "Requirement"},
			fields=["sender", "content"],
		)
		self.assertEqual(len(card), 1)
		self.assertEqual(card[0].sender, BUYER)
		content = frappe.parse_json(card[0].content)
		self.assertEqual((content["description"], content["apps"]), ("A warehouse rollout", ["ERPNext"]))
		self.assertEqual((content["industry"], content["company_size"]), ("Retail", "11-50"))
		self.assertEqual(frappe.db.get_value("Connect Thread", result["thread"], "partner"), PARTNER)
		# The partner's quote is matched to this project.
		self.assertTrue(
			frappe.db.exists("Project Quote", {"customer_project": project.name, "partner": PARTNER})
		)

	def test_another_project_goes_to_the_same_chat(self):
		first = self.start()
		second = self.start()
		self.assertEqual(first["thread"], second["thread"])
		self.assertNotEqual(first["project"]["name"], second["project"]["name"])

	def test_an_account_without_a_company_is_refused(self):
		user = "hiring.no.company@example.test"
		if not frappe.db.exists("User", user):
			frappe.get_doc({"doctype": "User", "email": user, "first_name": "Partner"}).insert(
				ignore_permissions=True
			)
		self.assertRaises(frappe.PermissionError, self.start, as_user=user)

	def test_a_partner_nobody_reads_for_is_refused_before_the_project_is_saved(self):
		lonely = make_partner("_Test Partner Without Admin")
		before = frappe.db.count("Customer Project", {"user": BUYER})
		self.assertRaises(frappe.ValidationError, self.start, partner=lonely)
		self.assertEqual(frappe.db.count("Customer Project", {"user": BUYER}), before)

	def test_a_project_with_a_question_unanswered_is_not_sent(self):
		before = frappe.db.count("Customer Project", {"user": BUYER})
		with self.assertRaisesRegex(frappe.ValidationError, "apps"):
			self.start(apps=[])
		self.assertEqual(frappe.db.count("Customer Project", {"user": BUYER}), before)


class TestContactWithExistingProject(IntegrationTestCase):
	"""Connect on a partner for a customer who has projects: one of them goes to the partner,
	with any answer it lacks asked for first."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.addCleanup(frappe.set_user, "Administrator")
		self.addCleanup(frappe.db.rollback)
		make_partner(PARTNER)
		make_partner_admin(PARTNER, PARTNER_ADMIN)
		make_buyer(BUYER, "Hiring Buyer Co")
		frappe.set_user(BUYER)
		self.project = make_project().name
		frappe.set_user("Administrator")

	def send(self, as_user=BUYER, answers=None):
		frappe.set_user(as_user)
		try:
			return start_project_with_partner(PARTNER, project=self.project, answers=answers)
		finally:
			frappe.set_user("Administrator")

	def test_a_saved_project_is_sent_as_it_is(self):
		result = self.send()

		project = frappe.get_doc("Customer Project", self.project)
		self.assertEqual((project.status, project.shared_count), ("Shared", 1))
		card = frappe.db.get_value(
			"Connect Message", {"thread": result["thread"], "message_type": "Requirement"}, "content"
		)
		self.assertEqual(frappe.parse_json(card)["budget"], "₹5 to 15 lakh")

	def test_answers_given_here_are_kept_for_the_next_partner(self):
		self.send(answers={**PROJECT_ANSWERS, "budget": "Over ₹40 lakh"})
		self.assertEqual(frappe.db.get_value("Customer Project", self.project, "budget"), "Over ₹40 lakh")

	def test_a_project_missing_an_answer_is_not_sent(self):
		frappe.db.set_value("Customer Project", self.project, "description", "")
		with self.assertRaisesRegex(frappe.ValidationError, "problem you want to solve"):
			self.send()
		self.assertFalse(frappe.db.exists("Project Quote", {"customer_project": self.project}))

	def test_the_same_project_is_not_sent_to_a_partner_twice(self):
		first = self.send()
		again = self.send()
		quote = frappe.db.get_value(
			"Project Quote", {"customer_project": self.project}, ["thread", "brief_message"], as_dict=True
		)
		self.assertEqual((again["thread"], again["message"]), (quote.thread, quote.brief_message))
		self.assertEqual(again["thread"], first["thread"])
		self.assertEqual(frappe.db.count("Project Quote", {"customer_project": self.project}), 1)

	def test_a_project_waiting_on_a_hire_answer_is_not_sent(self):
		frappe.db.set_value("Customer Project", self.project, "status", "Hiring")
		with self.assertRaisesRegex(frappe.ValidationError, "Wait for their answer"):
			self.send()

	def test_a_disabled_partner_cannot_be_sent_a_project(self):
		frappe.db.set_value("Partner", PARTNER, "enabled", 0)
		with self.assertRaisesRegex(frappe.ValidationError, "can't take messages yet"):
			self.send()

	def test_someone_elses_project_is_refused(self):
		other = "hiring.other.buyer@example.test"
		make_buyer(other, "Other Buyer Co")
		with self.assertRaises(frappe.PermissionError):
			self.send(as_user=other)
