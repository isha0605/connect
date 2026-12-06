"""Cleaned client logos: the copies a success story carries, which of them the profile may use, and
loading the logo cleanup's zip into them."""

import csv
import hashlib
import io
import os
import zipfile

import frappe
from frappe import _

from connect.partner.logo import MAX_SOURCE_BYTES, read_source

# Set by staff, never by a partner: a profile save keeps them, and the profile draft leaves them out.
CLEANED_LOGO_FIELDS = (
	"logo_light",
	"logo_dark",
	"logo_gray",
	"logo_gray_light",
	"logo_scale",
	"logo_row_scale",
	"logo_ink_width",
	"logo_ink_height",
	"logo_cleaned_from",
)
COPY_FIELDS = ("logo_light", "logo_dark", "logo_gray", "logo_gray_light")
MAX_ZIP_BYTES = 200 * 1024 * 1024
MAX_CSV_BYTES = 1024 * 1024
MAX_PIXELS = 4096 * 4096
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def has_cleaned_logo(row) -> bool:
	"""Whether the story's cleaned copies may be shown: both copies exist, and the Client Logo is still
	the file they were made from."""
	return bool(
		_get(row, "logo_light")
		and _get(row, "logo_dark")
		and _get(row, "client_logo")
		and _get(row, "logo_cleaned_from") == _get(row, "client_logo")
	)


def get_cleaned_logo_values(row) -> dict:
	"""The cleaned copies and sizes a page draws a story's logo from. Empty when it has none to show."""
	if not has_cleaned_logo(row):
		return {}
	return {field: _get(row, field) for field in CLEANED_LOGO_FIELDS if field != "logo_cleaned_from"}


def keep_cleaned_logos(old_rows: list, new_rows: list) -> None:
	"""Copies the cleaned fields of the stories a profile save replaced onto the rows that replace them,
	so the copies survive a save. A row is the old row with its client name and logo, else the only old row
	with its client name or its logo, so a replaced logo keeps its copies (hidden until it matches again).
	Several equal candidates are told apart by position."""
	for index, row in enumerate(new_rows):
		old = _find_old_row(old_rows, row, index)
		if old:
			for field in CLEANED_LOGO_FIELDS:
				row.set(field, old.get(field))


def _find_old_row(old_rows: list, row, index: int):
	same_position = old_rows[index] if index < len(old_rows) else None
	for matches in (
		[old for old in old_rows if (old.client_name, old.client_logo) == (row.client_name, row.client_logo)],
		[old for old in old_rows if old.client_name == row.client_name],
		[old for old in old_rows if row.client_logo and old.client_logo == row.client_logo],
	):
		if len(matches) == 1:
			return matches[0]
		if same_position in matches:
			return same_position
	return None


def is_cleaned_logo_hidden(row) -> bool:
	"""Whether the story has cleaned copies that its current Client Logo hides."""
	return bool(row.logo_light and row.logo_dark and row.client_logo and row.logo_cleaned_from != row.client_logo)


def show_cleaned_logos(partner, story_names: list[str]) -> int:
	"""Points the chosen stories' cleaned copies at their current Client Logo, for staff who checked that
	the copies fit it (a logo uploaded again as the same file has a new URL). Returns how many it changed."""
	changed = 0
	for row in partner.success_stories:
		if row.name in story_names and is_cleaned_logo_hidden(row):
			row.logo_cleaned_from = row.client_logo
			changed += 1
	return changed


def load_client_logos(zip_path: str, apply: bool = False) -> dict:
	"""Loads the logo cleanup's zip into the success stories' cleaned logo fields. Each row of the zip's
	logos.csv names a partner, a client, the client's original file and its SHA-256, the copies, the scales
	and the artwork size. Without `apply` it only reports. `upload_differs` lists stories whose Client Logo is
	not the file the cleanup started from: their copies load but stay hidden until staff show them.

	Run with:
	    bench --site <site> execute connect.partner.tile_logo.client_logo.load_client_logos --kwargs "{'zip_path': '<zip>'}"
	"""
	result = {"loaded": [], "upload_differs": [], "unmatched": [], "ambiguous": [], "failed": []}
	with zipfile.ZipFile(zip_path) as archive:
		if archive.getinfo("logos.csv").file_size > MAX_CSV_BYTES:
			frappe.throw(_("logos.csv is larger than 1 MiB."), title=_("Client Logo"))
		rows = list(csv.DictReader(io.TextIOWrapper(archive.open("logos.csv"), encoding="utf-8")))
		check_archive(archive, rows)
		partners = get_partners_by_name()
		for row in rows:
			load_row_result(row, partners, archive, apply, result)

	print({key: len(value) for key, value in result.items()}, "applied" if apply else "dry run")
	return result


def load_row_result(row: dict, partners: dict, archive: zipfile.ZipFile, apply: bool, result: dict) -> None:
	label = f"{row['partner']} / {row['client_name']}"
	names = partners.get(row["partner"].strip().lower(), set())
	stories = [story for name in names for story in get_stories(name, row)]
	if not stories:
		# The cleanup can spell a partner without its punctuation ("Software@Work" as "SoftwareWork").
		stories = get_stories_by_fingerprint(row)
	if len(stories) != 1:
		result["ambiguous" if stories else "unmatched"].append(label)
		return

	story = stories[0]
	matches = has_fingerprint(story.client_logo, row.get("original_sha256"))
	if not matches:
		result["upload_differs"].append(label)
	if apply and not load_story(story, row, archive, matches):
		result["failed"].append(label)
		return
	result["loaded"].append(label)


def get_partners_by_name() -> dict[str, set[str]]:
	"""Partner names keyed by what a cleanup row can name them by, in lower case: the company name and the record name."""
	keys = {}
	for partner in frappe.get_all("Partner", fields=["name", "company_name"]):
		for key in {partner.name, partner.company_name} - {None, ""}:
			keys.setdefault(key.strip().lower(), set()).add(partner.name)
	return keys


def get_stories(partner_name: str, row: dict) -> list:
	"""The partner's stories for the row's client. Several with one client name are told apart by the file name."""
	stories = frappe.get_all(
		"Partner Success Story",
		filters={"parent": partner_name, "parenttype": "Partner", "parentfield": "success_stories"},
		fields=["name", "parent", "client_name", "client_logo"],
	)
	stories = [story for story in stories if _same(story.client_name, row["client_name"])]
	if len(stories) > 1:
		original = os.path.basename(row["original_file"]).lower()
		stories = [
			story for story in stories if os.path.basename(story.client_logo or "").lower() == original
		]
	return stories


def get_stories_by_fingerprint(row: dict) -> list:
	"""The stories, of any partner, for the row's client whose Client Logo is the file the cleanup started from."""
	if not row.get("original_sha256"):
		return []

	stories = frappe.get_all(
		"Partner Success Story",
		filters={"parenttype": "Partner", "parentfield": "success_stories", "client_logo": ["is", "set"]},
		fields=["name", "parent", "client_name", "client_logo"],
	)
	return [
		story
		for story in stories
		if _same(story.client_name, row["client_name"])
		and has_fingerprint(story.client_logo, row["original_sha256"])
	]


def has_fingerprint(file_url: str | None, sha256: str | None) -> bool:
	"""Whether the file at `file_url` has this SHA-256. A file that can't be read doesn't."""
	import requests

	if not (file_url and sha256):
		return False
	try:
		raw = read_source(file_url)
	except requests.RequestException:
		return False
	return bool(raw) and hashlib.sha256(raw).hexdigest() == sha256


def check_archive(archive: zipfile.ZipFile, rows: list[dict]) -> None:
	"""Raises a ValidationError when a copy the rows name is unsafe to read: not in the zip, outside its
	folder, or too large, or when the zip as a whole is."""
	total = 0
	for row in rows:
		for name in get_copy_names(row):
			if name.startswith(("/", "\\")) or ".." in name.replace("\\", "/").split("/"):
				frappe.throw(
					_("The zip names a file outside itself: {0}").format(name), title=_("Client Logo")
				)
			try:
				size = archive.getinfo(name).file_size
			except KeyError:
				frappe.throw(_("The zip has no file {0}.").format(name), title=_("Client Logo"))
			if size > MAX_SOURCE_BYTES:
				frappe.throw(_("{0} is larger than 8 MiB.").format(name), title=_("Client Logo"))
			total += size
	if total > MAX_ZIP_BYTES:
		frappe.throw(_("The zip's copies are larger than 200 MiB."), title=_("Client Logo"))


def get_copy_names(row: dict) -> list[str]:
	return [row[field.removeprefix("logo_")] for field in COPY_FIELDS if row.get(field.removeprefix("logo_"))]


def load_story(story, row: dict, archive: zipfile.ZipFile, matches: bool) -> bool:
	"""Sets one story's copies, scales and artwork size. Returns False, logged, when that fails."""
	# A row that fails rolls back alone; bench execute commits the rest.
	frappe.db.savepoint("client_logo")
	try:
		values = {
			field: attach_copy(story.parent, archive, row[field.removeprefix("logo_")])
			for field in COPY_FIELDS
			if row.get(field.removeprefix("logo_"))
		}
		values.update(
			logo_scale=float(row.get("scale") or 1),
			logo_row_scale=float(row.get("row_scale") or 1),
			logo_ink_width=int(float(row.get("ink_width") or 0)),
			logo_ink_height=int(float(row.get("ink_height") or 0)),
			logo_cleaned_from=story.client_logo if matches else None,
		)
		# A system import run by a developer, on a table that has no permissions of its own.
		frappe.db.set_value("Partner Success Story", story.name, values, update_modified=False)
	except Exception:
		frappe.db.rollback(save_point="client_logo")
		frappe.log_error(title=f"Connect: could not load the client logo for {story.client_name}")
		return False
	return True


def attach_copy(partner: str, archive: zipfile.ZipFile, name: str) -> str:
	"""The public file URL of a copy in the zip, named by its content so it can't be guessed. Loading
	the same copy again returns the file it already made."""
	from frappe.core.doctype.file.utils import get_content_hash
	from PIL import Image

	content = archive.read(name)
	if not content.startswith(PNG_SIGNATURE):
		raise ValueError(f"{name} is not a PNG")
	try:
		width, height = Image.open(io.BytesIO(content)).size
	except (OSError, Image.DecompressionBombError) as error:
		raise ValueError(f"{name} can't be read") from error
	if width * height > MAX_PIXELS:
		raise ValueError(f"{name} is larger than {MAX_PIXELS} pixels")

	existing = frappe.db.get_value(
		"File",
		{
			"attached_to_doctype": "Partner",
			"attached_to_name": partner,
			"content_hash": get_content_hash(content),
			"is_private": 0,
		},
		"file_url",
	)
	if existing:
		return existing

	# Public, because guests see the profile; attached to the Partner, as a story row is replaced on a save.
	return (
		frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"{hashlib.sha256(content).hexdigest()[:16]}.png",
				"content": content,
				"is_private": 0,
				"attached_to_doctype": "Partner",
				"attached_to_name": partner,
			}
		)
		.insert(ignore_permissions=True)
		.file_url
	)


def _get(row, field):
	return row.get(field) if isinstance(row, dict) else getattr(row, field, None)


def _same(first: str | None, second: str | None) -> bool:
	return (first or "").strip().lower() == (second or "").strip().lower()
