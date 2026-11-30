// Copyright (c) 2026, Isha and Contributors
// For license information, please see license.txt

frappe.listview_settings["Partner Resource"] = {
	get_indicator(doc) {
		return doc.is_published
			? [__("Published"), "green", "is_published,=,1"]
			: [__("Draft"), "gray", "is_published,=,0"];
	},
};
