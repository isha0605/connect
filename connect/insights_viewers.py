import frappe

INSIGHTS_USER_ROLE = "Insights User"


def keep_insights_users_off_desk():
	"""On Connect an Insights User only views shared dashboards, so the role must not give Desk
	access. Insights ships the role with Desk access in its own fixture, which syncs after
	Connect's, so this runs after migrate instead. Saving the role makes Frappe move its holders
	back to Website User."""
	if not frappe.db.exists("Role", INSIGHTS_USER_ROLE):
		return

	role = frappe.get_doc("Role", INSIGHTS_USER_ROLE)
	if not role.desk_access:
		return

	role.desk_access = 0
	# A system step of migrate, not a person's edit.
	role.save(ignore_permissions=True)
