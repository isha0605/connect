from frappe.tests import UnitTestCase
from frappe.utils.jinja import get_email_from_template

INJECTED = "<a href='https://evil.test'>click</a>"


def render(template: str, **args) -> str:
	return get_email_from_template(template, args)[0]


class UnitTestEmailTemplates(UnitTestCase):
	def test_a_name_people_type_is_shown_as_text(self):
		html = render(
			"connect_review_request",
			contact_name=INJECTED,
			partner=INJECTED,
			project_title=INJECTED,
			message=INJECTED,
			link="https://connect.test/review?token=1",
			expires_on="1 Jan 2027",
		)

		self.assertNotIn(INJECTED, html)
		self.assertIn("&lt;a href=", html)

	def test_the_review_request_shows_the_partners_message_as_written(self):
		html = render(
			"connect_review_request",
			contact_name="Meera",
			partner="Acme",
			project_title="ERPNext rollout",
			message="Thanks, Meera!\nRahul",
			link="https://connect.test/review?token=1",
			expires_on="1 Jan 2027",
		)

		self.assertIn("Message from Acme", html)
		self.assertIn("Thanks, Meera!\nRahul", html)
		self.assertIn("white-space: pre-line", html)

	def test_the_invitation_link_is_the_button(self):
		html = render(
			"connect_team_invitation",
			inviter="Rahul",
			company="Acme",
			link="https://connect.test/sign-in?invite=abc&next=1",
			expires_on="9 Dec 2026",
		)

		self.assertIn('class="btn" href="https://connect.test/sign-in?invite=abc&amp;next=1"', html)
		self.assertIn("Accept invitation", html)

	def test_a_notice_leaves_out_empty_details_and_escapes_the_rest(self):
		html = render(
			"connect_notice",
			heading="New requirement",
			paragraphs=[INJECTED],
			rows=[("Budget", ""), ("Company", INJECTED)],
			action={"label": "View conversation", "link": "https://connect.test/messaging"},
		)

		self.assertNotIn("Budget", html)
		self.assertIn("Company", html)
		self.assertNotIn(INJECTED, html)
		self.assertIn('href="https://connect.test/messaging"', html)

	def test_the_sign_in_code_is_shown(self):
		html = render("connect_sign_in_code", code="482913", heading="Your sign-in code", expires_minutes=10)

		self.assertIn("482913", html)
		self.assertIn("expires in 10 minutes", html)
