# Copyright (c) 2026
# For license information, please see license.txt

import frappe
from frappe.studio.sync import sync_studio_apps

COMPONENT_IDS = ["appsidebar", "emptystate", "partnerprofilesections", "partnerprofilestories"]


def execute():
	"""Deletes the global copies of the components that now belong to the Connect Studio App."""
	# Import the app's components first: until then, Connect's own pages count as usages of the
	# global copies, and Studio refuses to delete a component that is in use.
	sync_studio_apps("connect")

	for component_id in COMPONENT_IDS:
		if not frappe.db.exists("Studio Component", component_id):
			continue

		component = frappe.get_doc("Studio Component", component_id)
		if component.is_standard and not component.get_usages():
			component.delete(force=True)
