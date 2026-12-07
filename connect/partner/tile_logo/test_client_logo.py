# Copyright (c) 2026, Isha and Contributors
# See license.txt

import hashlib
import os
import tempfile
import zipfile
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from connect.partner.doctype.partner.partner import _apply_profile_values
from connect.partner.doctype.partner.test_partner import make_partner
from connect.partner.test_logo import bar_logo
from connect.partner.tile_logo.client_logo import has_cleaned_logo, keep_cleaned_logos, load_client_logos

PARTNER = "_Test Client Logo Partner"
UPLOAD = "/files/acme.png"


@patch("connect.partner.tile_logo.client_logo.read_source", return_value=bar_logo())
class IntegrationTestClientLogo(IntegrationTestCase):
	"""A success story's cleaned client logo: loaded from the cleanup's zip, and shown only for the upload it was made from."""

	def setUp(self):
		make_partner(PARTNER, "Verified")
		partner = frappe.get_doc("Partner", PARTNER)
		partner.set("success_stories", [])
		for client, logo in (("Acme", UPLOAD), ("Globex", "/files/globex.png")):
			partner.append("success_stories", {"client_name": client, "client_logo": logo})
		partner.save(ignore_permissions=True)

	def make_zip(self, rows: list[str], files: dict[str, bytes]) -> str:
		path = os.path.join(self.enterContext(tempfile.TemporaryDirectory()), "logos.zip")
		with zipfile.ZipFile(path, "w") as archive:
			header = "partner,client_name,original_file,original_sha256,light,dark,scale,row_scale,ink_width,ink_height\n"
			archive.writestr("logos.csv", header + "".join(f"{row}\n" for row in rows))
			for name, content in files.items():
				archive.writestr(name, content)
		return path

	def acme_row(self, sha256: str | None = None, light: str = "acme.light.png") -> str:
		sha256 = hashlib.sha256(bar_logo()).hexdigest() if sha256 is None else sha256
		return f"{PARTNER},Acme,acme.png,{sha256},{light},acme.dark.png,0.8,1.1,40,20"

	def load(self, rows: list[str], files: dict[str, bytes] | None = None) -> dict:
		files = files if files is not None else {"acme.light.png": bar_logo(), "acme.dark.png": bar_logo()}
		result = load_client_logos(self.make_zip(rows, files), apply=True)
		for url in frappe.get_all("File", {"attached_to_name": PARTNER}, pluck="file_url"):
			path = frappe.get_site_path("public", url.lstrip("/"))
			if os.path.exists(path):
				self.addCleanup(lambda path=path: os.path.exists(path) and os.remove(path))
		return result

	def acme(self):
		return next(
			row for row in frappe.get_doc("Partner", PARTNER).success_stories if row.client_name == "Acme"
		)

	def test_the_zip_loads_into_the_matching_story(self, _read_source):
		result = self.load([self.acme_row(), "Nobody,Acme,x.png,,acme.light.png,acme.dark.png,1,1,1,1"])

		story = self.acme()
		self.assertEqual((result["loaded"], result["unmatched"]), ([f"{PARTNER} / Acme"], ["Nobody / Acme"]))
		self.assertEqual(
			(story.logo_scale, story.logo_row_scale, story.logo_ink_width, story.logo_cleaned_from),
			(0.8, 1.1, 40, UPLOAD),
		)
		self.assertTrue(story.logo_light.startswith("/files/") and has_cleaned_logo(story))

	def test_a_story_with_a_long_logo_address_loads(self, _read_source):
		long_upload = f"/files/{'a' * 200}.png"
		frappe.db.set_value("Partner Success Story", self.acme().name, "client_logo", long_upload)

		result = self.load([self.acme_row()])

		self.assertEqual(result["loaded"], [f"{PARTNER} / Acme"])
		self.assertEqual(self.acme().logo_cleaned_from, long_upload)
		self.assertTrue(has_cleaned_logo(self.acme()))

	def test_loading_again_makes_no_new_files(self, _read_source):
		self.load([self.acme_row()])
		count = frappe.db.count("File", {"attached_to_name": PARTNER})

		self.load([self.acme_row()])

		self.assertEqual(frappe.db.count("File", {"attached_to_name": PARTNER}), count)

	def test_copies_for_another_upload_load_but_stay_hidden(self, _read_source):
		result = self.load([self.acme_row(sha256="0" * 64)])

		self.assertEqual(result["upload_differs"], [f"{PARTNER} / Acme"])
		self.assertTrue(self.acme().logo_light)
		self.assertFalse(has_cleaned_logo(self.acme()))

	def test_a_zip_naming_a_file_outside_itself_is_refused(self, _read_source):
		with self.assertRaises(frappe.ValidationError):
			self.load([self.acme_row(light="../acme.light.png")])

	def test_a_copy_that_is_not_a_png_fails_alone(self, _read_source):
		result = self.load([self.acme_row()], {"acme.light.png": b"<svg></svg>", "acme.dark.png": bar_logo()})

		self.assertEqual(result["failed"], [f"{PARTNER} / Acme"])
		self.assertFalse(self.acme().logo_light)

	def test_a_new_upload_hides_the_copies_and_the_old_one_shows_them_again(self, _read_source):
		self.load([self.acme_row()])
		partner = frappe.get_doc("Partner", PARTNER)
		old_rows = list(partner.success_stories)
		partner.set("success_stories", [{"client_name": "Acme", "client_logo": "/files/acme-2.png"}])
		keep_cleaned_logos(old_rows, partner.success_stories)
		self.assertFalse(has_cleaned_logo(partner.success_stories[0]))

		partner.success_stories[0].client_logo = UPLOAD
		self.assertTrue(has_cleaned_logo(partner.success_stories[0]))

	def test_staff_show_the_copies_only_for_the_stories_they_tick(self, _read_source):
		globex_row = f"{PARTNER},Globex,globex.png,{hashlib.sha256(bar_logo()).hexdigest()},acme.light.png,acme.dark.png,1,1,40,20"
		self.load([self.acme_row(), globex_row])
		for story in frappe.get_doc("Partner", PARTNER).success_stories:
			frappe.db.set_value("Partner Success Story", story.name, "client_logo", f"/files/{story.client_name}-again.png")

		frappe.get_doc("Partner", PARTNER).show_cleaned_client_logos([self.acme().name])

		stories = {row.client_name: row for row in frappe.get_doc("Partner", PARTNER).success_stories}
		self.assertTrue(has_cleaned_logo(stories["Acme"]))
		self.assertFalse(has_cleaned_logo(stories["Globex"]))

	def test_a_partner_spelled_another_way_is_found_by_its_fingerprint(self, read_source):
		read_source.side_effect = lambda url: bar_logo() if url == UPLOAD else b"another file"

		result = self.load([self.acme_row().replace(PARTNER, PARTNER.lstrip("_"), 1)])

		self.assertEqual(result["loaded"], [f"{PARTNER.lstrip('_')} / Acme"])
		self.assertTrue(has_cleaned_logo(self.acme()))

	def test_a_csv_over_the_cap_is_refused(self, _read_source):
		with (
			patch("connect.partner.tile_logo.client_logo.MAX_CSV_BYTES", 10),
			self.assertRaises(frappe.ValidationError),
		):
			self.load([self.acme_row()])

	def test_two_equal_stories_keep_their_own_copies(self, _read_source):
		old_rows = [
			frappe._dict(client_name="Acme", client_logo=UPLOAD, logo_light=light)
			for light in ("/a.png", "/b.png")
		]
		new_rows = [
			frappe.get_doc({"doctype": "Partner Success Story", "client_name": "Acme", "client_logo": UPLOAD})
			for _ in old_rows
		]

		keep_cleaned_logos(old_rows, new_rows)

		self.assertEqual([row.logo_light for row in new_rows], ["/a.png", "/b.png"])

	def test_a_profile_save_keeps_the_copies_and_a_partner_cannot_set_them(self, _read_source):
		self.load([self.acme_row()])
		partner = frappe.get_doc("Partner", PARTNER)
		stories = [
			{"client_name": "Acme", "client_logo": UPLOAD, "headline": "New headline"},
			{"client_name": "Globex", "client_logo": "/files/globex.png", "logo_light": "/files/mine.png"},
		]

		_apply_profile_values(partner, {"success_stories": stories})
		partner.save(ignore_permissions=True)

		self.assertTrue(has_cleaned_logo(self.acme()))
		globex = next(row for row in partner.reload().success_stories if row.client_name == "Globex")
		self.assertIsNone(globex.logo_light)
