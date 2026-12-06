"""The partner side of the logo tile: measuring a cleaned logo, cleaning partners' uploads with their
Tile Logo Settings, and loading the logo cleanup's zip."""

import csv
import hashlib
import io
import json
import os
import zipfile
from pathlib import Path
from urllib.parse import unquote

import frappe
from frappe import _
from frappe.utils import now_datetime

from connect.partner.logo import MAX_SOURCE_BYTES, OPAQUE_ALPHA, read_source

REVIEW_FOLDER = "tile-logo-review"


def get_tile_logo_shape(file_url: str) -> dict:
	"""A cleaned tile logo's artwork width-to-height ratio and the share of that box it inks, which
	the partner logo tile sizes it by. Raises a ValidationError for a file it can't read."""
	image = _open_tile_logo(file_url)
	ink = image.getchannel("A").point(lambda alpha: 255 if alpha > OPAQUE_ALPHA else 0)
	box = ink.getbbox()
	if not box:
		frappe.throw(_("The tile logo has no visible artwork."), title=_("Tile Logo"))

	ink = ink.crop(box)
	return {
		"logo_tile_ratio": round(ink.width / ink.height, 3),
		"logo_tile_ink": round(ink.histogram()[255] / (ink.width * ink.height), 3),
	}


def _open_tile_logo(file_url: str):
	"""The tile logo as an RGBA image. Raises a ValidationError the operator can act on for a file
	that is missing, too large, or not a readable image."""
	from PIL import Image

	raw = read_source(file_url)
	if not raw:
		frappe.throw(_("Could not read the tile logo {0}.").format(file_url), title=_("Tile Logo"))
	# read_source stops one byte past the limit. Frappe loads a cut-short image without an error,
	# so a longer file would be measured from its top part only.
	if len(raw) > MAX_SOURCE_BYTES:
		frappe.throw(_("The tile logo must be smaller than 8 MiB."), title=_("Tile Logo"))

	try:
		return Image.open(io.BytesIO(raw)).convert("RGBA")
	except (OSError, Image.DecompressionBombError):
		frappe.throw(_("The tile logo must be a readable PNG, JPG or WEBP image."), title=_("Tile Logo"))


def clean_tile_logos(partners: list[str] | None = None, apply: bool = False) -> dict:
	"""Cleans each partner's Logo Icon (or Logo) with its Tile Logo Settings, and writes the copies and review
	sheets to a folder under the site's private files. With `apply` it also attaches the copies and shows them.
	Without `partners` it cleans every partner with an upload and Show Tile Logo off.

	Run with:
	    bench --site <site> execute connect.partner.tile_logo.partner.clean_tile_logos --kwargs "{'partners': ['<name>']}"
	"""
	from connect.partner.tile_logo.sheet import draw_blocks, draw_sheet, get_flags

	folder = Path(
		os.path.abspath(
			frappe.get_site_path("private", REVIEW_FOLDER, now_datetime().strftime("%Y-%m-%d-%H%M%S"))
		)
	)
	folder.mkdir(parents=True)
	logos, failed = [], []
	for partner in get_partners_to_clean(partners):
		try:
			logo = clean_partner_logo(partner)
		except Exception as error:
			failed.append(f"{partner.name}: {error}")
			continue

		logos.append(logo)
		files = write_copies(logo, folder)
		if apply:
			set_tile_logo(partner.name, files, logo["scale"], logo["settings"])

	draw_sheet(logos, folder)
	draw_blocks(logos, folder)
	report = {"logos": [{"name": logo["name"], "flags": get_flags(logo)} for logo in logos], "failed": failed}
	(folder / "report.json").write_text(json.dumps(report, indent=1))
	print(f"{len(logos)} cleaned, {len(failed)} failed, {'applied' if apply else 'not applied'}: {folder}")
	return {"folder": str(folder), "cleaned": [logo["name"] for logo in logos], "failed": failed}


def get_partners_to_clean(names: list[str] | None) -> list:
	filters = {"name": ["in", names]} if names else {"logo_tile_enabled": 0}
	partners = frappe.get_all(
		"Partner", filters=filters, fields=["name", "logo", "logo_icon", "logo_tile_settings"]
	)
	return [partner for partner in partners if partner.logo_icon or partner.logo]


def clean_partner_logo(partner) -> dict:
	"""Cleans one partner's upload. Returns the logo with its settings, which now name that upload.
	Raises ValueError when the upload can't be read or cleaned."""
	from PIL import Image

	from connect.partner.tile_logo.cleaning import clean_logo
	from connect.partner.tile_logo.pixels import INK_ALPHA, load

	source = partner.logo_icon or partner.logo
	raw = read_source(source)
	if not raw:
		raise ValueError(f"could not read {source}")
	# read_source stops one byte past the limit, and Frappe loads a cut-short image without an error.
	if len(raw) > MAX_SOURCE_BYTES:
		raise ValueError("the upload is larger than 8 MiB")
	settings = frappe.parse_json(partner.logo_tile_settings) or {}
	# Crop boxes are pixels of one file; on another upload they cut the wrong part.
	if "file" in settings and settings["file"] != source:
		made_for = settings["file"] or "an upload the partner no longer has"
		raise ValueError(f"the settings were made for {made_for}; redo them for {source}")
	try:
		pixels = load(raw, source)
	except Image.DecompressionBombError as error:
		raise ValueError("the upload has too many pixels") from error
	logo = clean_logo(pixels, settings)
	if not (logo["light"][..., 3] > INK_ALPHA).any():
		raise ValueError("cleaning removed all of the artwork; check the Tile Logo Settings")
	return {**logo, "name": partner.name, "settings": {**settings, "file": source}}


def write_copies(logo: dict, folder: Path) -> dict:
	"""Saves a cleaned logo's light and dark copies as PNGs in `folder`. Returns them as `set_tile_logo` takes them."""
	from connect.partner.tile_logo.pixels import to_image

	files = {}
	for fieldname, mode in (("logo_tile", "light"), ("logo_tile_dark", "dark")):
		buffer = io.BytesIO()
		to_image(logo[mode]).save(buffer, format="PNG")
		file_name = f"{frappe.scrub(logo['name'])}.{mode}.png"
		(folder / file_name).write_bytes(buffer.getvalue())
		files[fieldname] = (file_name, buffer.getvalue())
	return files


def load_tile_logos(zip_path: str, apply: bool = False) -> dict:
	"""Loads the logo cleanup's zip into each partner's Logo Tile fields. Each row of the zip's logos.csv
	names the partner's original upload and its fingerprint, the light and dark copies, the scale and the
	cleaning settings. Without `apply` it only reports. `upload_differs` lists partners whose Logo Icon and Logo
	are both other files than the one the cleanup started from: their copies load, but their settings can't
	clean the current upload again.

	Run with:
	    bench --site <site> execute connect.partner.tile_logo.partner.load_tile_logos --kwargs "{'zip_path': '<zip>'}"
	"""
	partners = get_partners_by_logo_key()
	result = {"loaded": [], "upload_differs": [], "unmatched": [], "ambiguous": [], "failed": []}
	with zipfile.ZipFile(zip_path) as archive:
		for row in csv.DictReader(io.TextIOWrapper(archive.open("logos.csv"), encoding="utf-8")):
			original = row["original_file"].lower()
			names = partners.get(original, set()) | partners.get(os.path.splitext(original)[0], set())
			if len(names) != 1:
				result["ambiguous" if names else "unmatched"].append(row["original_file"])
				continue

			name = names.pop()
			upload = get_upload_with_fingerprint(name, row.get("original_sha256"))
			if not upload:
				result["upload_differs"].append(name)
			if apply and not load_row(name, row, archive, upload):
				result["failed"].append(name)
				continue
			result["loaded"].append(name)

	print({key: len(value) for key, value in result.items()}, "applied" if apply else "dry run")
	return result


def get_upload_with_fingerprint(partner_name: str, sha256: str | None) -> str | None:
	"""The partner's Logo Icon or Logo whose file has this SHA-256, or None."""
	import requests

	if not sha256:
		return None
	for url in frappe.db.get_value("Partner", partner_name, ["logo_icon", "logo"]):
		try:
			raw = read_source(url) if url else None
		except requests.RequestException:
			continue
		if raw and hashlib.sha256(raw).hexdigest() == sha256:
			return url
	return None


def load_row(partner_name: str, row: dict, archive: zipfile.ZipFile, upload: str | None) -> bool:
	"""Sets one row's copies, scale and settings on the partner. Returns False, logged, when that fails."""
	files = {
		"logo_tile": (row["light"], archive.read(row["light"])),
		"logo_tile_dark": (row["dark"], archive.read(row["dark"])),
	}
	settings = json.loads(row.get("settings") or "{}")
	# A row that fails rolls back alone; bench execute commits the rest.
	frappe.db.savepoint("tile_logo")
	try:
		set_tile_logo(partner_name, files, float(row.get("scale") or 1), {**settings, "file": upload})
	except Exception:
		frappe.db.rollback(save_point="tile_logo")
		frappe.log_error(title=f"Connect: could not load the tile logo for {partner_name}")
		return False
	return True


def get_partners_by_logo_key() -> dict[str, set[str]]:
	"""Partner names keyed by what a cleanup row can name them by, in lower case: the company name, the
	record name, and the file names of Logo and Logo Icon."""
	keys = {}
	for partner in frappe.get_all("Partner", fields=["name", "company_name", "logo", "logo_icon"]):
		files = [os.path.basename(unquote(url)) for url in (partner.logo, partner.logo_icon) if url]
		for key in {partner.name, partner.company_name, *files} - {None, ""}:
			keys.setdefault(key.lower(), set()).add(partner.name)
	return keys


def set_tile_logo(partner_name: str, files: dict, scale: float, settings: dict | None = None) -> None:
	"""Attaches the light and dark copies, `{fieldname: (file name, content)}`, to the partner as public
	files and shows them. `settings` replaces the Tile Logo Settings when given."""
	partner = frappe.get_doc("Partner", partner_name)
	for fieldname, (file_name, content) in files.items():
		# A system import run by a developer; the files are public because guests see the tile.
		file = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": file_name,
				"content": content,
				"is_private": 0,
				"attached_to_doctype": "Partner",
				"attached_to_name": partner_name,
				"attached_to_field": fieldname,
			}
		).insert(ignore_permissions=True)
		partner.set(fieldname, file.file_url)

	partner.logo_tile_scale = scale
	if settings is not None:
		partner.logo_tile_settings = json.dumps(settings)
	partner.save(ignore_permissions=True)
