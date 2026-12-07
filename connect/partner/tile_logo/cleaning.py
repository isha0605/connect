"""Turns a partner's uploaded logo into the light and dark copies the logo tile draws."""

import numpy as np
from PIL import ImageFilter

from connect.partner.tile_logo.pixels import (
	BOX_PAINT_CONTRAST,
	DARK_TILE,
	INK_ALPHA,
	LIGHT_TILE,
	MIN_CONTRAST,
	STRICT_CONTRAST,
	adapt,
	compose,
	contrast,
	cut,
	erase,
	get_blocks,
	knock_out,
	nudge,
	paint_brand,
	recolor,
	remove_background,
	tint,
	to_hex,
	to_image,
	to_rgb,
	trim,
)


def clean_logo(original: np.ndarray, settings: dict | None = None) -> dict:
	"""Cleans one logo. Returns its light and dark copies and what the review sheet shows about them.

	`settings` are the partner's Tile Logo Settings. Boxes are (x0, y0, x1, y1) in the original file's pixels.

	- `erase`: boxes filled with the colour around them before anything else, such as a tagline on a box.
	- `crop`: cut before background removal, so a crop to a box drops what sits outside it.
	- `parts`: cut after background removal, then set side by side and centred. One part is a plain crop that
	  survives a tight box around one-colour letters, which `crop` would read as a box. A fifth value scales that
	  part (Ascra's mark down to its letters).
	- `keep_background`: only trims, for a white filled shape (Solufy), and shows it unchanged in both modes.
	- `box_color`: a box the border check misses, such as an uneven one (Mission20 Zero). It comes off like a found box.
	- `tint`: with `box_color`, white artwork on that box turns the box colour, as faint as the white was (Nesscale).
	- `erode`: shrinks the ink by this many pixels, for a light halo a JPEG left around letters (nPrime).
	- `nudge`: `[x, y]` shares of the ink size, for a logo that looks off centre (QCS).
	- `dark_minimum`: the dark tile's contrast limit; 1 keeps a shape as it is (Platfome).
	- `dark_knockout`: a colour removed from the dark copy, such as a white fill inside a ring (Agile Technica).
	- `dark_invert`: inverts the dark copy, so a black badge turns light with dark lettering (Phamos).
	- `recolor`: `{"light" | "dark": [[from, to, tolerance?], ...]}`, a brand colour that is faint on that tile.
	- `scale`: draws the logo larger or smaller than optical sizing does. Saved as Tile Logo Scale.
	- `note`: why the settings are what they are. Shown on the review sheet.
	- `file`: the upload the settings were made for, or null when the partner no longer has it. Set when the
	  cleanup zip is loaded.
	"""
	settings = settings or {}
	source = erase(original, settings.get("erase", []))
	crop = settings.get("crop")
	if crop:
		source = source[crop[1] : crop[3], crop[0] : crop[2]]

	pixels, boxes, offset, tinted = remove_box(source, settings)
	if crop:
		offset = offset + np.array([crop[1], crop[0]])
	pixels, offset = shape_artwork(pixels, offset, settings)
	blocks = [
		[int(x0 + offset[1]), int(y0 + offset[0]), int(x1 + offset[1]), int(y1 + offset[0])]
		for x0, y0, x1, y1 in get_blocks(pixels[..., 3] > INK_ALPHA)
	]

	return {
		"original": original,
		**get_copies(pixels, boxes, tinted, settings),
		"boxes": [to_hex(color) for color in boxes],
		"ink_pixels": int(max(pixels.shape[:2])),
		"blocks": blocks,
		"scale": settings.get("scale", 1),
		"note": settings.get("note", ""),
	}


def remove_box(source: np.ndarray, settings: dict) -> tuple:
	"""Strips the background and any box. Returns the artwork, the removed colours (outermost first), the
	artwork's (top, left) offset, and the light and dark copies when the box colour tints the artwork."""
	if settings.get("tint"):
		box = to_rgb(settings["box_color"])
		tinted = tint(source, box)
		pixels, offset = trim(tinted[0])
		return pixels, [box], offset, tinted

	if settings.get("keep_background"):
		pixels, offset = trim(source)
		return pixels, [], offset, None

	pixels, boxes, offset = remove_background(source)
	if settings.get("box_color"):
		boxes.append(to_rgb(settings["box_color"]))
		pixels, shift = trim(knock_out(pixels, boxes[-1]))
		offset = offset + shift
	return pixels, boxes, offset, None


def shape_artwork(pixels: np.ndarray, offset: np.ndarray, settings: dict) -> tuple[np.ndarray, np.ndarray]:
	"""Applies `parts`, `erode` and `nudge`. Returns the artwork and its offset."""
	if settings.get("parts"):
		parts = [cut(pixels, offset, box) for box in settings["parts"]]
		pixels, offset = (
			compose(parts, [box[4] if len(box) > 4 else 1 for box in settings["parts"]]),
			parts[0][1],
		)

	if settings.get("erode"):
		alpha = to_image(pixels).getchannel("A").filter(ImageFilter.MinFilter(2 * settings["erode"] + 1))
		pixels = pixels.copy()
		pixels[..., 3] = np.asarray(alpha) / 255

	if settings.get("nudge"):
		pixels = nudge(pixels, settings["nudge"])
	return pixels, offset


def get_copies(pixels: np.ndarray, boxes: list, tinted: tuple | None, settings: dict) -> dict:
	"""The light and dark copies, and the share of ink each recoloured."""
	# Artwork made for a coloured box keeps the brand colour on the light tile.
	box = boxes[-1] if boxes and contrast(boxes[-1], LIGHT_TILE) >= BOX_PAINT_CONTRAST else None
	light_minimum = MIN_CONTRAST if box is None else STRICT_CONTRAST
	light, light_flipped = adapt(pixels, LIGHT_TILE, light_minimum, paint=box)
	dark, dark_flipped = get_dark(pixels, settings)
	if boxes and not settings.get("dark_invert"):
		dark = paint_brand(pixels, dark, boxes[-1], light if box is not None else None)

	if settings.get("keep_background"):
		light, light_flipped, dark, dark_flipped = pixels, 0.0, pixels, 0.0
	if tinted:
		light, dark = trim(tinted[0])[0], trim(tinted[1])[0]
		light_flipped = dark_flipped = 0.0

	recolors = settings.get("recolor", {})
	return {
		"light": recolor(light, pixels, recolors.get("light", [])),
		"dark": recolor(dark, pixels, recolors.get("dark", [])),
		"light_flipped": round(light_flipped, 2),
		"dark_flipped": round(dark_flipped, 2),
	}


def get_dark(pixels: np.ndarray, settings: dict) -> tuple[np.ndarray, float]:
	"""The dark copy and the share of ink recoloured."""
	if settings.get("dark_invert"):
		out = pixels.copy()
		out[..., :3] = 1 - out[..., :3]
		return out, 1.0

	if settings.get("dark_knockout"):
		pixels = knock_out(pixels, to_rgb(settings["dark_knockout"]))
	return adapt(pixels, DARK_TILE, settings.get("dark_minimum", STRICT_CONTRAST))
