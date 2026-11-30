import frappe

# Whitelisted entry points only: the logic lives in connect/partner/doctype/partner_resource/resources.py.


@frappe.whitelist()
def list_resource_folders():
	from connect.partner.doctype.partner_resource.resources import resource_folders

	return resource_folders()


@frappe.whitelist()
def list_folder_resources(folder):
	from connect.partner.doctype.partner_resource.resources import folder_resources

	return folder_resources(folder)
