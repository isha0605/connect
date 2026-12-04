# Copyright (c) 2026, Isha and Contributors
# See license.txt

import io
import os

import numpy as np
from frappe.tests import UnitTestCase
from PIL import Image, ImageDraw

from connect.partner.tile_logo.cleaning import clean_logo
from connect.partner.tile_logo.pixels import SVG_WIDTH, load, to_image

FIXTURES = os.path.join(os.path.dirname(__file__), "test_fixtures")
BLUE = (63, 120, 224, 255)


def to_png(image: Image.Image) -> bytes:
	buffer = io.BytesIO()
	image.save(buffer, format="PNG")
	return buffer.getvalue()


def boxed() -> bytes:
	"""A white mark and word on a red box inside a white margin."""
	image = Image.new("RGBA", (240, 120), (255, 255, 255, 255))
	draw = ImageDraw.Draw(image)
	draw.rounded_rectangle((10, 10, 229, 109), radius=12, fill=(234, 50, 57, 255))
	draw.ellipse((30, 35, 79, 84), fill=(255, 255, 255, 255))
	draw.rectangle((100, 50, 209, 69), fill=(255, 255, 255, 255))
	return to_png(image)


def light_ink() -> bytes:
	"""Light gray artwork on transparency, which would vanish on the light tile."""
	image = Image.new("RGBA", (160, 80), (0, 0, 0, 0))
	ImageDraw.Draw(image).ellipse((20, 10, 139, 69), fill=(225, 225, 225, 255))
	return to_png(image)


def steps() -> bytes:
	"""White steps of rising strength on a blue box, which the tint setting turns into blue tints."""
	image = Image.new("RGBA", (120, 120), BLUE)
	draw = ImageDraw.Draw(image)
	for index, white in enumerate((90, 170, 255)):
		draw.rectangle((15 + index * 32, 70 - index * 20, 40 + index * 32, 100), fill=(255, 255, 255, white))
	return to_png(Image.alpha_composite(Image.new("RGBA", image.size, BLUE), image))


def mark_and_word() -> bytes:
	"""A dark mark beside a word, cropped to the mark by `parts`."""
	image = Image.new("RGBA", (300, 100), (0, 0, 0, 0))
	draw = ImageDraw.Draw(image)
	draw.polygon(((20, 80), (50, 20), (80, 80)), fill=(30, 30, 30, 255))
	draw.rectangle((110, 40, 280, 60), fill=(30, 30, 30, 255))
	return to_png(image)


# Each case: the made-up logo, its Tile Logo Settings. Their expected copies in test_fixtures were made by the
# prototype script the cleanup ran on, so this checks the cleaning still matches the approved logos.
CASES = {
	"boxed": (boxed, {}),
	"light_ink": (light_ink, {}),
	"steps": (steps, {"crop": [0, 0, 120, 120], "box_color": "#3f78e0", "tint": True}),
	"mark_and_word": (mark_and_word, {"parts": [[10, 10, 90, 90]]}),
}


class UnitTestCleanLogo(UnitTestCase):
	def test_cleaning_matches_the_prototype_script(self):
		for name, (make, settings) in CASES.items():
			logo = clean_logo(load(make(), f"{name}.png"), settings)
			for mode in ("light", "dark"):
				with self.subTest(logo=name, mode=mode):
					expected = Image.open(os.path.join(FIXTURES, f"{name}.{mode}.png")).convert("RGBA")
					actual = to_image(logo[mode])
					self.assertEqual(actual.size, expected.size)
					difference = np.abs(np.asarray(actual, dtype=int) - np.asarray(expected, dtype=int))
					self.assertLessEqual(difference.max(), 1)

	def test_an_svg_is_drawn_at_the_width_its_crop_boxes_use(self):
		svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20"><rect width="40" height="20"/></svg>'
		self.assertEqual(load(svg, "logo.svg").shape, (SVG_WIDTH // 2, SVG_WIDTH, 4))
