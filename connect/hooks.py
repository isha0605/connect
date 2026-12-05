app_name = "connect"
app_title = "Connect"
app_logo_url = "/assets/connect/images/connect-logo.svg"
app_publisher = "Isha"
app_description = "An app for connecting customers with Frappe partners"
app_email = "isha@frappe.io"
app_license = "mit"

# Apps
# ------------------

# Starter Pack Order links to its Gateway Payment Request.
# required_apps = ["bwh_payments"]

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "connect",
# 		"logo": "/assets/connect/logo.png",
# 		"title": "Connect",
# 		"route": "/connect",
# 		"has_permission": "connect.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/connect/css/connect.css"
# app_include_js = "/assets/connect/js/connect.js"

# include js, css files in header of web template
# web_include_css = "/assets/connect/css/connect.css"
# web_include_js = "/assets/connect/js/connect.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "connect/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "connect/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# custom content for the "Sign up" panel on the default /login page — points
# guests at the app's own /signup flow (creates a Customer) instead of
# Frappe's generic signup form (creates a bare User)
signup_form_template = "connect/templates/includes/signup_redirect.html"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Frappe consultants work from Messaging, on the partner side of their buyers' threads.
role_home_page = {"Frappe Consultant": "connect/messaging"}

update_website_context = "connect.website.update_studio_page_context"

# The Connect pages dropped "-redesign" from their addresses. Emails and bookmarks made before
# that still use the old ones, so they open the new page, with the rest of the link kept.
website_redirects = [
	{
		"source": r"/connect/(find-partners|login-signup|partner-directory|partner-profile|starter-pack-booking|starter-packs)-redesign(/.*)?",
		"target": r"/connect/\1\2",
		"forward_query_parameters": True,
	},
	{
		"source": r"/connect/shortlisted-redesign",
		"target": "/connect/saved-partners",
		"forward_query_parameters": True,
	},
]

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "connect.utils.jinja_methods",
# 	"filters": "connect.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "connect.install.before_install"
after_install = "connect.install.after_install"
after_migrate = ["connect.insights_viewers.keep_insights_users_off_desk"]

# Uninstallation
# ------------

# before_uninstall = "connect.uninstall.before_uninstall"
# after_uninstall = "connect.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "connect.utils.before_app_install"
# after_app_install = "connect.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "connect.utils.before_app_uninstall"
# after_app_uninstall = "connect.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "connect.build.after_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "connect.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

permission_query_conditions = {
	"Connect Thread": "connect.permissions.get_thread_permission_query_conditions",
	"Connect Thread Member": "connect.permissions.get_thread_member_permission_query_conditions",
	"Connect Message": "connect.permissions.get_message_permission_query_conditions",
	"Connect Message Template": "connect.permissions.get_message_template_permission_query_conditions",
	"Connect DM Thread": "connect.permissions.get_dm_thread_permission_query_conditions",
	"Connect DM Message": "connect.permissions.get_dm_message_permission_query_conditions",
	"Studio Page": "connect.permissions.get_studio_page_permission_query_conditions",
	"Studio Component": "connect.permissions.get_studio_component_permission_query_conditions",
	"Customer": "connect.customer.doctype.customer.customer.get_permission_query_conditions",
	"Shortlist": "connect.customer.doctype.shortlist.shortlist.get_permission_query_conditions",
	"Requirement": "connect.customer.doctype.requirement.requirement.get_permission_query_conditions",
	"Partner CRM Settings": "connect.permissions.get_partner_crm_settings_permission_query_conditions",
	"Partner Application": "connect.permissions.get_partner_application_permission_query_conditions",
	"Partner Resource Folder": "connect.permissions.get_partner_resource_folder_permission_query_conditions",
	"Partner Resource": "connect.permissions.get_partner_resource_permission_query_conditions",
}

has_permission = {
	"Connect Thread": "connect.permissions.has_thread_permission",
	"Connect Thread Member": "connect.permissions.has_thread_member_permission",
	"Connect Message": "connect.permissions.has_message_permission",
	"Connect Message Template": "connect.permissions.has_message_template_permission",
	"Connect DM Thread": "connect.permissions.has_dm_thread_permission",
	"Connect DM Message": "connect.permissions.has_dm_message_permission",
	"Studio Page": "connect.permissions.has_studio_page_permission",
	"Studio Component": "connect.permissions.has_studio_component_permission",
	"Customer": "connect.customer.doctype.customer.customer.has_permission",
	"Shortlist": "connect.customer.doctype.shortlist.shortlist.has_permission",
	"Requirement": "connect.customer.doctype.requirement.requirement.has_permission",
	"Partner CRM Settings": "connect.permissions.has_partner_crm_settings_permission",
	"Partner Application": "connect.permissions.has_partner_application_permission",
	"Partner Resource Folder": "connect.permissions.has_partner_resource_folder_permission",
	"Partner Resource": "connect.permissions.has_partner_resource_permission",
}

# Search
# ------
# Registers connect.search.PartnerSearch (a SQLite FTS5 index) so Frappe core
# builds/rebuilds it automatically and keeps it updated on every Partner change.

sqlite_search = ["connect.search.PartnerSearch"]

# Fixtures
# --------
# has_studio_page_permission/get_studio_page_permission_query_conditions above can only
# narrow access down, never grant it (Frappe's has_permission hooks are deny-only) — every
# logged-in user needs this base read grant before those hooks get a chance to scope it down
# to just this app's own published pages. Owned here (not edited into Frappe's own
# studio_page.json) so it survives Frappe updates.
#
# All 3 rows below must travel together: the moment a doctype has ANY Custom DocPerm record,
# Frappe stops reading that doctype's JSON-defined permissions entirely — for every role, not
# just the one being added (see frappe.permissions.get_valid_perms). So System Manager and
# Studio User are re-declared here as an exact mirror of studio_page.json's own rows, purely
# to keep their existing access from silently disappearing once the "All" row exists.
#
# Studio Component follows the same pattern: Studio's renderer fetches the sidebar component
# at runtime, and has_studio_component_permission narrows the "All" row to connect's own.
fixtures = [
	{
		"doctype": "Custom DocPerm",
		"filters": [["parent", "in", ["Studio Page", "Studio Component"]]],
	},
	# Insights gives its User role create, edit, delete and share. On Connect an Insights User only
	# views dashboards shared with them; Insights Admins build them.
	{
		"doctype": "Custom DocPerm",
		"prefix": "insights",
		"filters": [
			[
				"parent",
				"in",
				[
					"Insights Alert",
					"Insights Chart v3",
					"Insights Dashboard v3",
					"Insights Data Source v3",
					"Insights Folder",
					"Insights Query Execution Log",
					"Insights Query v3",
					"Insights Settings",
					"Insights Table Link v3",
					"Insights Table v3",
					"Insights Team",
					"Insights Workbook",
				],
			]
		],
	},
	# A fresh install skips patches, and Frappe makes any role a DocType names with Desk access,
	# which would turn every customer and partner into a System User. Shipping the roles keeps
	# Desk access to staff, and on migrate re-checks the user type of everyone holding them.
	{
		"doctype": "Role",
		"filters": [
			[
				"name",
				"in",
				[
					"Connect Customer",
					"Connect Customer Guest",
					"Connect Partner",
					"Connect Partner Guest",
					"Partner Manager",
					"Staff",
				],
			]
		],
	},
	# One profile per Frappe staff role, so an admin sets a new hire's access in one field.
	{"doctype": "Role Profile", "filters": [["name", "in", ["Partner Manager", "Staff"]]]},
]

# Stops a Starter Pack Order being refunded after kickoff. It has to be a class override:
# bwh_payments calls the gateway before it saves, and doc_events only run afterwards.
# Studio's page-script endpoint denies guests, which empties every script-backed page
# for logged-out visitors. See connect/api/studio_scripts.py.
override_whitelisted_methods = {
	"frappe.studio.api.get_studio_page_scripts": "connect.api.studio_scripts.get_studio_page_scripts",
	"frappe.studio.api.get_custom_vue_components": "connect.api.studio_scripts.get_custom_vue_components",
}

override_doctype_class = {
	# bwh_payments is switched off: uncomment when online payment comes back.
	# "Gateway Payment Request": "connect.overrides.gateway_payment_request.GatewayPaymentRequest",
}

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"Connect Message": {
		"after_insert": [
			"connect.notifications.notify_thread_members",
			"connect.notifications.sync_thread_last_message",
			"connect.notifications.notify_partner_of_new_requirement",
			"connect.crm_integration.queue_crm_lead_sync",
			"connect.partner.chat_sla.track_thread_reply",
		],
		"on_trash": [
			"connect.partner.chat_sla.track_thread_reply_removal",
		],
	},
	"Connect DM Message": {
		"after_insert": [
			"connect.notifications.notify_dm_recipient",
			"connect.notifications.sync_dm_thread_last_message",
		],
	},
	"Connect Thread": {
		"on_update": [
			# A new consultant on a thread is the new owner of its CRM Lead.
			"connect.crm_lead_owner.queue_consultant_owner_sync",
		],
	},
	"Partner CRM Settings": {
		"on_update": [
			"connect.crm_integration.sync_reply_webhook",
			# Which of the team are on the CRM, for the Leads owner picker and Lead owners.
			"connect.crm_lead_owner.queue_team_match",
		],
	},
	"Enquiry": {
		# A Contact us enquiry becomes a Lead on Frappe's CRM.
		"after_insert": "connect.crm_enquiries.queue_enquiry_sync",
	},
	"Connect Partner Member": {
		"after_insert": "connect.roles.grant_company_role",
		"on_update": ["connect.auth.invitations.invite_member", "connect.crm_lead_owner.queue_member_match"],
		"on_trash": "connect.roles.revoke_company_role",
	},
	"Customer Team Member": {
		"after_insert": "connect.roles.grant_company_role",
		"on_update": "connect.auth.invitations.invite_member",
		"on_trash": "connect.roles.revoke_company_role",
	},
	"Connect Thread Member": {
		"after_insert": "connect.roles.grant_thread_guest_role",
		"on_trash": "connect.roles.revoke_thread_guest_role",
	},
	# bwh_payments is switched off: uncomment when online payment comes back.
	# "Gateway Payment Request": {
	# 	"on_update": "connect.starter_packs.doctype.starter_pack_order.starter_pack_order.on_gateway_payment_request_update",
	# },
	# The Frappe Consultant role: see connect.partner.consultants.
	"User": {
		"validate": "connect.partner.consultants.validate_user",
		"on_update": [
			"connect.partner.consultants.on_user_update",
			"connect.partner.doctype.connect_partner_member.connect_partner_member.update_owner_name_from_user",
		],
	},
}

# Scheduled Tasks
# ---------------

scheduler_events = {
	"cron": {
		# What customers answered on Frappe Cloud about the partner they hired.
		"*/10 * * * *": ["connect.partner.cloud_integration.sync_cloud_links"],
	},
	# Paid Starter Pack orders still without a partner (e.g. paid before one was set up).
	"hourly": [
		"connect.starter_packs.doctype.starter_pack_order.implementation.hand_over_waiting_orders",
		# Hired projects whose partner link Frappe Cloud hasn't created yet.
		"connect.partner.cloud_integration.retry_cloud_links",
		# Chat messages a partner's CRM didn't get when they were sent.
		"connect.crm_integration.retry_crm_sync",
		# Contact us enquiries Frappe's CRM didn't get.
		"connect.crm_enquiries.retry_enquiry_sync",
		# Partners' leads Frappe's CRM didn't get.
		"connect.crm_partner_leads.retry_partner_lead_sync",
		# Partners Frappe's CRM didn't get.
		"connect.crm_partners.retry_partner_sync",
		# Briefs and hire requests whose one-working-day answer deadline passed unanswered.
		"connect.partner.sla.mark_overdue_answers_failed",
	],
	"daily": [
		"connect.customer.doctype.customer_project.hiring.expire_hire_requests",
		"connect.partner.doctype.review_request.review_request.expire_review_requests",
		"connect.partner.response_time.recompute_all_response_times",
		# Partner revenue, then tiers, then the directory listing: each step needs the one before.
		"connect.partner.daily_review.run_daily_review",
		"connect.partner.doctype.certificate_application.certificate_application.check_all_approved_applications",
	],
}

# scheduler_events = {
# 	"all": [
# 		"connect.tasks.all"
# 	],
# 	"daily": [
# 		"connect.tasks.daily"
# 	],
# 	"hourly": [
# 		"connect.tasks.hourly"
# 	],
# 	"weekly": [
# 		"connect.tasks.weekly"
# 	],
# 	"monthly": [
# 		"connect.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "connect.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "connect.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "connect.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "connect.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["connect.utils.before_request"]
# after_request = ["connect.utils.after_request"]

# Job Events
# ----------
# before_job = ["connect.utils.before_job"]
# after_job = ["connect.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"connect.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

