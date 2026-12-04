import frappe

INSIGHTS_USER_ROLE = "Insights User"
# The one right a viewer keeps: dashboards shared with them, or visible to them, open read only.
VIEWER_RIGHTS = {"read": 1}
RIGHTS = (
	"read", "write", "create", "delete", "submit", "cancel", "amend", "report", "export", "import",
	"share", "print", "email", "select",
)


def make_insights_users_viewers():
	"""On Connect, an Insights User only views dashboards; Insights Admins build them. Insights
	gives its User role create, edit, delete and share on workbooks, queries, charts and
	dashboards, so after every migrate each Insights doctype's permissions are copied into Custom
	DocPerm with the Insights User rows cut down to read. Running on every migrate covers
	doctypes a new Insights release adds; a doctype the site already customised keeps its own
	rows, with only the Insights User row restricted. Desk needs nothing here: the role has no
	desk access, so a person with only this role is a Website User and cannot open the Desk."""
	if "insights" not in frappe.get_installed_apps():
		return

	for doctype in _insights_doctypes():
		_restrict_insights_users(doctype)
		frappe.clear_cache(doctype=doctype)


def _insights_doctypes() -> list[str]:
	return frappe.get_all("DocType", filters={"module": "Insights", "istable": 0}, pluck="name")


def _restrict_insights_users(doctype: str):
	rows = frappe.get_all("Custom DocPerm", filters={"parent": doctype}, fields="*")
	if not rows:
		rows = frappe.get_all("DocPerm", filters={"parent": doctype}, fields="*")
	if not any(row.role == INSIGHTS_USER_ROLE for row in rows):
		return

	frappe.db.delete("Custom DocPerm", {"parent": doctype})
	for row in rows:
		row.pop("name")
		if row.role == INSIGHTS_USER_ROLE:
			row.update({right: VIEWER_RIGHTS.get(right, 0) for right in RIGHTS})
		custom_row = frappe.new_doc("Custom DocPerm")
		custom_row.update(row)
		# A system step of migrate, not a person's edit.
		custom_row.insert(ignore_permissions=True)
