import frappe

from connect.website import get_sitemap_urls

no_cache = 1
base_template_path = "www/partner_sitemap.xml"


def get_context(context: frappe._dict) -> dict:
	return {"urls": get_sitemap_urls()}
