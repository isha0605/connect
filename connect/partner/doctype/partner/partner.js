// Copyright (c) 2026, Isha and contributors
// For license information, please see license.txt

frappe.ui.form.on("Partner", {
	refresh(frm) {
		if (frm.is_new()) return;
		add_update_revenue_button(frm);
		add_send_to_frappe_crm_button(frm);
		add_show_cleaned_client_logos_button(frm);
	},
});

function add_update_revenue_button(frm) {
	// Revenue is found by the partner's email, so the button shows only once there is one.
	if (!frm.doc.email || !frm.perm[1]?.write) return;

	frm.add_custom_button(__("Update Revenue"), () =>
		frm
			.call({ method: "update_revenue", doc: frm.doc, freeze: true })
			.then(() => frm.reload_doc())
	);
}

function add_send_to_frappe_crm_button(frm) {
	// Sends go out by themselves after a save; this is for one that failed.
	if (frm.doc.frappe_crm_sync_status !== "Failed" || !frappe.user.has_role("System Manager")) return;

	frm.add_custom_button(__("Send to Frappe CRM"), () =>
		frm
			.call({ method: "send_to_frappe_crm", doc: frm.doc, freeze: true })
			.then(() => frm.reload_doc())
	);
}

function add_show_cleaned_client_logos_button(frm) {
	const hidden = (frm.doc.success_stories || []).filter(is_cleaned_logo_hidden);
	if (!hidden.length || !frm.perm[0]?.write) return;

	frm.add_custom_button(__("Show Cleaned Client Logos"), () => choose_cleaned_client_logos(frm, hidden));
}

// Mirrors is_cleaned_logo_hidden in connect/partner/tile_logo/client_logo.py.
function is_cleaned_logo_hidden(row) {
	return row.logo_light && row.logo_dark && row.client_logo && row.logo_cleaned_from !== row.client_logo;
}

// A partner can replace a client's logo with a different one, so staff pick each story whose copy still fits.
function choose_cleaned_client_logos(frm, rows) {
	const dialog = new frappe.ui.Dialog({
		title: __("Show Cleaned Client Logos"),
		fields: [
			{
				fieldtype: "HTML",
				options: `<p class="text-muted">${__(
					"Tick a story only when its cleaned copy is the same logo as its current Client Logo."
				)}</p>`,
			},
			...rows.flatMap((row) => [
				{
					fieldtype: "Check",
					fieldname: row.name,
					label: frappe.utils.escape_html(row.client_name || __("Story {0}", [row.idx])),
				},
				{ fieldtype: "HTML", options: logo_pair_html(row) },
			]),
		],
		primary_action_label: __("Show"),
		primary_action(values) {
			const stories = rows.filter((row) => values[row.name]).map((row) => row.name);
			if (!stories.length) {
				frappe.msgprint(__("Tick at least one story."));
				return;
			}

			frm.call({ method: "show_cleaned_client_logos", doc: frm.doc, args: { stories }, freeze: true }).then(
				() => {
					dialog.hide();
					frm.reload_doc();
				}
			);
		},
	});
	dialog.show();
}

function logo_pair_html(row) {
	const image = (url, label) =>
		`<div class="text-center">
			<img src="${frappe.utils.escape_html(url)}" alt="${label}" style="max-height: 40px; max-width: 120px">
			<div class="text-muted small">${label}</div>
		</div>`;
	return `<div class="d-flex mb-3" style="gap: 24px">${image(row.client_logo, __("Current"))}${image(
		row.logo_light,
		__("Cleaned")
	)}</div>`;
}
