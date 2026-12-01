import frappe

from connect.partner.migration.mapping import Mapping
from connect.partner.migration.report import Report
from connect.partner.migration.store import remember, save


def get_newest(rows: list[dict], email_field: str) -> list[dict]:
	"""Connect keeps one certificate per holder and course, so only the newest of each comes over."""
	kept, certificates = set(), []
	for row in sorted(rows, key=lambda row: row.get("issue_date") or "", reverse=True):
		key = (row.get(email_field), row.get("course"))
		if key not in kept:
			kept.add(key)
			certificates.append(row)
	return certificates


def report_older_copies(rows: list[dict], newest: list[dict], email_field: str, report: Report) -> None:
	kept = {row["name"] for row in newest}
	for row in rows:
		if row["name"] not in kept:
			report.add(
				"skipped",
				f"Certificate {row['name']}: an older copy of {row.get(email_field)} / {row.get('course')}",
			)


def migrate_certificate(
	mapping: Mapping, source_name: str, values: dict, partner: str, report: Report
) -> None:
	"""Connect finds a certificate by holder and course, so one already here is linked to the partner
	instead of copied again, unless another partner holds it. Both sources hold copies of the same
	Frappe School certificates, so this is how they meet."""
	email, course = values.get("partner_member_email"), values.get("course")
	label = f"{source_name}: {email} / {course}"
	# Without both, the certificate can't be told apart or saved, and must not cost its partner.
	if not (email and course):
		report.add("certificates_incomplete", f"{label}: no holder email or course")
		return

	existing = frappe.db.get_value(
		"Partner Certificate",
		{"partner_member_email": email, "course": course},
		["name", "partner", "certificate_link"],
		as_dict=True,
	)

	if existing and existing.partner and existing.partner != partner:
		report.add("conflicts", f"{label} belongs to {existing.partner}")
		return
	if existing:
		# The other source may have had no link for it.
		link = existing.certificate_link or values.get("certificate_link")
		frappe.db.set_value(
			"Partner Certificate", existing.name, {"partner": partner, "certificate_link": link}
		)
		remember(mapping, source_name, existing.name)
		report.add("certificates_linked", f"{label} → {existing.name}")
		return

	name, outcome = save(mapping, source_name, {**values, "partner": partner}, report=report)
	report.add(f"certificates_{outcome.replace(' ', '_')}", f"{label} → {name}")
