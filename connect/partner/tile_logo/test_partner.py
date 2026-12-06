# Copyright (c) 2026, Isha and Contributors
# See license.txt

import hashlib
import os
import shutil
import tempfile
import zipfile
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from connect.partner.doctype.partner.test_partner import make_partner
from connect.partner.logo import MAX_SOURCE_BYTES
from connect.partner.test_logo import RED, bar_logo, boxed_logo
from connect.partner.tile_logo.partner import clean_tile_logos, get_tile_logo_shape, load_tile_logos
from connect.partner.tile_logo.test_cleaning import boxed

TILE_PARTNER = "_Test Tile Logo Partner"


@patch("connect.partner.tile_logo.partner.read_source", return_value=bar_logo())
class IntegrationTestTileLogo(IntegrationTestCase):
	"""The tile sizes a cleaned logo by its artwork, measured when the cleaned copy is set."""

	def setUp(self):
		make_partner(TILE_PARTNER, "Verified")

	def test_the_artwork_is_measured_without_its_transparent_margin(self, _read_source):
		self.assertEqual(
			get_tile_logo_shape("/files/bar.png"), {"logo_tile_ratio": 2.0, "logo_tile_ink": 1.0}
		)

	def test_a_file_that_is_not_an_image_is_refused(self, read_source):
		read_source.return_value = b"<svg></svg>"
		with self.assertRaises(frappe.ValidationError):
			get_tile_logo_shape("/files/logo.svg")

	def test_a_file_over_the_size_limit_is_refused(self, read_source):
		read_source.return_value = b"0" * (MAX_SOURCE_BYTES + 1)
		with self.assertRaises(frappe.ValidationError):
			get_tile_logo_shape("/files/huge.png")

	def test_an_image_with_too_many_pixels_is_refused(self, _read_source):
		with patch("PIL.Image.MAX_IMAGE_PIXELS", 100), self.assertRaises(frappe.ValidationError):
			get_tile_logo_shape("/files/huge.png")

	def test_saving_a_tile_logo_stores_its_shape(self, _read_source):
		partner = frappe.get_doc("Partner", TILE_PARTNER)
		partner.logo_tile = "/files/bar.png"
		partner.save(ignore_permissions=True)

		self.assertEqual((partner.logo_tile_ratio, partner.logo_tile_ink), (2.0, 1.0))

	def test_a_private_or_remote_tile_logo_is_refused(self, _read_source):
		partner = frappe.get_doc("Partner", TILE_PARTNER)
		for url in ("/private/files/bar.png", "https://a.example/bar.png"):
			partner.logo_tile = url
			with self.assertRaises(frappe.ValidationError):
				partner.save(ignore_permissions=True)

	def test_a_new_logo_hides_the_cleaned_copies_and_they_can_be_shown_again(self, _read_source):
		partner = frappe.get_doc("Partner", TILE_PARTNER)
		partner.update({"logo_tile": "/files/bar.png", "logo_tile_dark": "/files/bar-dark.png"})
		partner.save(ignore_permissions=True)
		self.assertTrue(partner.logo_tile_enabled)

		partner.logo_icon = "/files/new-icon.png"
		partner.save(ignore_permissions=True)
		self.assertEqual((partner.logo_tile_enabled, partner.logo_tile), (0, "/files/bar.png"))

		partner.logo_tile_enabled = 1
		partner.save(ignore_permissions=True)
		self.assertTrue(partner.reload().logo_tile_enabled)

	def test_showing_a_tile_logo_needs_one(self, _read_source):
		partner = frappe.get_doc("Partner", TILE_PARTNER)
		partner.logo_tile = None
		partner.save(ignore_permissions=True)

		partner.logo_tile_enabled = 1
		with self.assertRaises(frappe.ValidationError):
			partner.save(ignore_permissions=True)

	def make_cleanup_zip(self, original: bytes) -> str:
		"""A cleanup zip with a row for the tile partner, made from `original`, and a row for no partner."""
		archive_path = os.path.join(self.enterContext(tempfile.TemporaryDirectory()), "logos.zip")
		fingerprint = hashlib.sha256(original).hexdigest()
		with zipfile.ZipFile(archive_path, "w") as archive:
			archive.writestr(
				"logos.csv",
				"original_file,original_sha256,light,dark,scale,settings\n"
				f'{TILE_PARTNER}.png,{fingerprint},tile.light.png,tile.dark.png,1.2,"{{""crop"": [0, 0, 50, 50]}}"\n'
				"Nobody.png,,nobody.light.png,nobody.dark.png,1,\n",
			)
			archive.writestr("tile.light.png", bar_logo())
			archive.writestr("tile.dark.png", boxed_logo(RED))
		return archive_path

	def load_cleanup_zip(self, original: bytes) -> dict:
		frappe.db.set_value("Partner", TILE_PARTNER, {"logo_icon": "/files/upload.png", "logo": None})
		result = load_tile_logos(self.make_cleanup_zip(original), apply=True)
		partner = frappe.get_doc("Partner", TILE_PARTNER)
		for url in {partner.logo_tile, partner.logo_tile_dark}:
			self.addCleanup(os.remove, frappe.get_site_path("public", url.lstrip("/")))
		return result

	def test_the_cleanup_zip_loads_into_the_matching_partner(self, _read_source):
		# The mocked upload is bar_logo(), the same file the cleanup started from.
		result = self.load_cleanup_zip(bar_logo())

		partner = frappe.get_doc("Partner", TILE_PARTNER)
		self.assertEqual((result["loaded"], result["unmatched"]), ([TILE_PARTNER], ["Nobody.png"]))
		self.assertEqual(result["upload_differs"], [])
		self.assertEqual(
			(
				partner.logo_tile_enabled,
				partner.logo_tile_scale,
				frappe.parse_json(partner.logo_tile_settings),
			),
			(1, 1.2, {"crop": [0, 0, 50, 50], "file": "/files/upload.png"}),
		)

	def test_settings_from_a_file_the_partner_no_longer_has_load_but_cannot_clean(self, _read_source):
		result = self.load_cleanup_zip(boxed_logo(RED))

		self.assertEqual((result["loaded"], result["upload_differs"]), ([TILE_PARTNER], [TILE_PARTNER]))
		settings = frappe.parse_json(frappe.db.get_value("Partner", TILE_PARTNER, "logo_tile_settings"))
		self.assertIsNone(settings["file"])

		cleaned = clean_tile_logos([TILE_PARTNER])
		self.addCleanup(shutil.rmtree, cleaned["folder"])
		self.assertIn("an upload the partner no longer has", cleaned["failed"][0])

	def test_cleaning_a_partner_writes_review_sheets_and_shows_the_copies(self, read_source):
		read_source.return_value = boxed()
		partner = frappe.get_doc("Partner", TILE_PARTNER)
		partner.update({"logo_icon": "/files/icon.png", "logo_tile_settings": '{"scale": 0.9}'})
		partner.save(ignore_permissions=True)

		result = clean_tile_logos([TILE_PARTNER], apply=True)

		partner.reload()
		self.addCleanup(shutil.rmtree, result["folder"])
		# Copies with the same pixels share one file.
		for url in {partner.logo_tile, partner.logo_tile_dark}:
			self.addCleanup(os.remove, frappe.get_site_path("public", url.lstrip("/")))
		self.assertEqual((result["cleaned"], result["failed"]), ([TILE_PARTNER], []))
		self.assertTrue(os.path.exists(os.path.join(result["folder"], "sheet-1.png")))
		self.assertEqual((partner.logo_tile_enabled, partner.logo_tile_scale), (1, 0.9))
		# A later upload can't be cleaned with boxes made for this one.
		self.assertEqual(frappe.parse_json(partner.logo_tile_settings)["file"], "/files/icon.png")

	def test_a_logo_cleaned_to_nothing_is_reported_and_left_as_it_was(self, read_source):
		# A plain white bar on a box: once the box goes, the bar reads as a box too.
		read_source.return_value = boxed_logo(RED)
		frappe.db.set_value("Partner", TILE_PARTNER, "logo_icon", "/files/icon.png")

		result = clean_tile_logos([TILE_PARTNER], apply=True)

		self.addCleanup(shutil.rmtree, result["folder"])
		self.assertEqual(result["cleaned"], [])
		self.assertIn("removed all of the artwork", result["failed"][0])
		self.assertFalse(frappe.db.get_value("Partner", TILE_PARTNER, "logo_tile_enabled"))

	def test_settings_made_for_another_upload_are_refused(self, read_source):
		read_source.return_value = boxed()
		frappe.db.set_value(
			"Partner",
			TILE_PARTNER,
			{
				"logo_icon": "/files/new.png",
				"logo_tile_settings": '{"crop": [0, 0, 9, 9], "file": "/files/old.png"}',
			},
		)

		result = clean_tile_logos([TILE_PARTNER])

		self.addCleanup(shutil.rmtree, result["folder"])
		self.assertIn("made for /files/old.png", result["failed"][0])

	def assert_cleaning_fails(self, message: str) -> None:
		frappe.db.set_value("Partner", TILE_PARTNER, "logo_icon", "/files/icon.png")
		tile_fields = ["logo_tile", "logo_tile_dark", "logo_tile_enabled"]
		before = frappe.db.get_value("Partner", TILE_PARTNER, tile_fields)

		result = clean_tile_logos([TILE_PARTNER], apply=True)

		self.addCleanup(shutil.rmtree, result["folder"])
		self.assertEqual(result["cleaned"], [])
		self.assertIn(message, result["failed"][0])
		self.assertEqual(os.listdir(result["folder"]), ["report.json"])
		self.assertEqual(frappe.db.get_value("Partner", TILE_PARTNER, tile_fields), before)

	def test_an_upload_over_the_size_limit_is_not_cleaned(self, read_source):
		read_source.return_value = b"0" * (MAX_SOURCE_BYTES + 1)
		self.assert_cleaning_fails("larger than 8 MiB")

	def test_an_upload_with_too_many_pixels_is_not_cleaned(self, read_source):
		read_source.return_value = boxed()
		with patch("PIL.Image.MAX_IMAGE_PIXELS", 100):
			self.assert_cleaning_fails("too many pixels")
