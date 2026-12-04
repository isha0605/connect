import frappe
from frappe import _


def picked_reasons(reasons: str | list | None, allowed: tuple[str, ...], missing_message: str) -> str:
	"""The reasons picked from `allowed`, one per line in the listed order. At least one is
	needed, and only listed ones: anything else throws `missing_message`."""
	picked = frappe.parse_json(reasons) if isinstance(reasons, str) else reasons
	if not isinstance(picked, list) or not picked or not all(reason in allowed for reason in picked):
		frappe.throw(missing_message)
	return "\n".join(reason for reason in allowed if reason in picked)


def reasons_text(stored: str | None) -> str:
	"""Reasons stored one per line, as one readable line."""
	return ", ".join(_(reason) for reason in (stored or "").splitlines())
