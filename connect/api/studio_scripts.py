import frappe
from frappe.studio.api import get_studio_page_scripts as studio_page_scripts

# Studio's own get_studio_page_scripts is @frappe.whitelist() with no allow_guest, so a
# logged-out visitor gets 403 for it. Without the bundle, the renderer fetches page
# scripts over that endpoint at runtime — so a published allow_guest page renders its
# blocks but none of its script state, and every repeater falls back to "No data".
#
# This override lets guests fetch scripts, but only for pages they are already allowed
# to read: published AND allow_guest. Everything else is dropped from their copy, so the
# endpoint can't be used to enumerate private pages. Signed-in users get it unchanged.


@frappe.whitelist(allow_guest=True)
def get_studio_page_scripts(frappe_app: str) -> list[dict]:
	scripts = studio_page_scripts(frappe_app)
	if frappe.session.user != "Guest":
		return scripts

	public = set(
		frappe.get_all(
			"Studio Page",
			filters={"published": 1, "allow_guest": 1},
			pluck="name",
		)
	)
	return [script for script in scripts if script.get("page_name") in public]
