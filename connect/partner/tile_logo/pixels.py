"""Pixel steps of the partner logo cleanup, on float RGBA arrays in 0..1. Moved from the prototype's
`scripts/normalize-logos.py`; `clean_logo` in `cleaning.py` puts them in order."""

import io
from itertools import pairwise

import numpy as np
from PIL import Image, ImageDraw

# The tile's surface-gray-1 in light and dark mode, which the copies are checked against.
LIGHT_TILE = (248, 248, 248)
DARK_TILE = (31, 31, 31)

INK_ALPHA = 25 / 255
# A pixel whose contrast with the tile is below this flips its lightness (hue and chroma stay).
MIN_CONTRAST = 1.8
# Dark gray text on the dark tile, and blurred artwork from a removed box, sit between 1.8 and 3 and still read as faint.
STRICT_CONTRAST = 3
NEUTRAL_CHROMA = 0.1
# A removed box's colour repaints its artwork on the light tile when it reads there; Opptra's orange is 2.9.
BOX_PAINT_CONTRAST = 2
# A border mostly one colour is a background or a box. A white margin and a frame line around a box take three passes.
BORDER_VISIBLE_SHARE = 0.5
BORDER_COLOR_SHARE = 0.75
BACKGROUND_TOLERANCE = 0.12
RESIDUE_ALPHA = 0.25
MAX_PASSES = 3
RECOLOR_TOLERANCE = 0.2

# Block split, as shares of the block's height: a gap between lines, and between a mark and text or two words.
LINE_GAP = 0.04
WORD_GAP = 0.3
MAX_SPLIT_DEPTH = 4
# A speck: under 0.5% of the ink, within 3% of an edge.
SPECK_SHARE = 0.005
EDGE_SHARE = 0.03
MAX_SPECKS = 4
# Crop boxes for an SVG logo are in pixels of it drawn this wide.
SVG_WIDTH = 1024


def load(raw: bytes, file_name: str) -> np.ndarray:
	"""Returns the image as float RGBA in 0..1. An SVG is drawn SVG_WIDTH px wide, the frame its settings use."""
	if file_name.lower().endswith(".svg"):
		import resvg_py

		raw = bytes(resvg_py.svg_to_bytes(svg_string=raw.decode("utf-8"), width=SVG_WIDTH))
	image = Image.open(io.BytesIO(raw)).convert("RGBA")
	return np.asarray(image, dtype=np.float64) / 255


def border(pixels: np.ndarray) -> np.ndarray:
	return np.concatenate([pixels[0], pixels[-1], pixels[:, 0], pixels[:, -1]])


def get_background_color(pixels: np.ndarray) -> np.ndarray | None:
	"""Returns the border's colour when the border is mostly one opaque colour, else None.

	Reads a ring 2px in, so anti-aliased and rounded edges don't hide a box.
	"""
	inset = pixels[2:-2, 2:-2] if min(pixels.shape[:2]) > 8 else pixels
	ring = border(inset)
	visible = ring[ring[:, 3] > INK_ALPHA]
	if len(visible) < BORDER_VISIBLE_SHARE * len(ring):
		return None

	color = np.median(visible[:, :3], axis=0)
	close = np.abs(visible[:, :3] - color).max(axis=1) < BACKGROUND_TOLERANCE
	return color if close.mean() >= BORDER_COLOR_SHARE else None


def knock_out(pixels: np.ndarray, color: np.ndarray) -> np.ndarray:
	"""Makes every pixel near `color` transparent and unmixes the colour from anti-aliased edges."""
	distance = np.abs(pixels[..., :3] - color).max(axis=2)
	keep = np.clip((distance - BACKGROUND_TOLERANCE / 2) / (BACKGROUND_TOLERANCE * 2), 0, 1)
	# JPEG noise in a box leaves a faint haze; anything this faint is background.
	keep[keep < RESIDUE_ALPHA] = 0

	out = pixels.copy()
	safe = np.maximum(keep, 1e-3)[..., None]
	out[..., :3] = np.clip((pixels[..., :3] - (1 - safe) * color) / safe, 0, 1)
	out[..., 3] = pixels[..., 3] * keep
	return out


def trim(pixels: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
	"""Crops to the ink. Returns the crop and its (top, left) offset."""
	ys, xs = np.nonzero(pixels[..., 3] > INK_ALPHA)
	if len(xs) == 0:
		return pixels, np.zeros(2, int)
	return pixels[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1], np.array([ys.min(), xs.min()])


def split_runs(profile: np.ndarray, gap: int) -> list[tuple[int, int]]:
	"""Runs of filled positions, split wherever more than `gap` empty positions sit between them."""
	filled = np.flatnonzero(profile)
	if len(filled) == 0:
		return []
	breaks = np.flatnonzero(np.diff(filled) > gap)
	starts = np.r_[filled[0], filled[breaks + 1]]
	ends = np.r_[filled[breaks], filled[-1]] + 1
	return list(zip(starts.tolist(), ends.tolist(), strict=True))


def get_blocks(
	mask: np.ndarray, top: int = 0, left: int = 0, depth: int = 0
) -> list[tuple[int, int, int, int]]:
	"""Splits ink into blocks at clear gaps, lines first and then a mark beside text (XY-cut). Boxes are (x0, y0, x1, y1)."""
	height, width = mask.shape
	for axis, share in ((1, LINE_GAP), (0, WORD_GAP)):
		runs = split_runs(mask.any(axis=axis), max(2, round(share * height)))
		if len(runs) < 2 or depth >= MAX_SPLIT_DEPTH:
			continue
		blocks = []
		for start, end in runs:
			part = mask[start:end] if axis == 1 else mask[:, start:end]
			ys, xs = np.nonzero(part)
			part_top = top + ys.min() + (start if axis == 1 else 0)
			part_left = left + xs.min() + (start if axis == 0 else 0)
			blocks += get_blocks(
				part[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1], part_top, part_left, depth + 1
			)
		return blocks
	return [(left, top, left + width, top + height)]


def luminance(rgb: np.ndarray) -> np.ndarray:
	linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
	return linear @ np.array([0.2126, 0.7152, 0.0722])


def contrast(rgb: np.ndarray, tile: tuple) -> np.ndarray:
	ink, ground = luminance(rgb), luminance(np.array(tile) / 255)
	return (np.maximum(ink, ground) + 0.05) / (np.minimum(ink, ground) + 0.05)


def get_connected(region: np.ndarray) -> np.ndarray:
	"""The part of `region` reachable from outside the image."""
	padded = np.pad(region, 1, constant_values=True)
	# copy(): floodfill silently does nothing on an image that shares the array's buffer.
	mask = Image.fromarray(padded.astype(np.uint8) * 255, "L").copy()
	ImageDraw.floodfill(mask, (0, 0), 128)
	return np.asarray(mask)[1:-1, 1:-1] == 128


def get_exposed(weak: np.ndarray, transparent: np.ndarray) -> np.ndarray:
	"""Weak pixels reachable from outside the logo through weak or transparent pixels.

	White letters on a removed box are exposed; white letters inside a coloured badge are not, so they keep their colour.
	"""
	return get_connected(weak | transparent) & weak


def remove_margin(pixels: np.ndarray, color: np.ndarray) -> np.ndarray:
	"""Knocks out `color` only where it connects to the edge, so same-coloured artwork inside a box survives."""
	near = np.abs(pixels[..., :3] - color).max(axis=2) < BACKGROUND_TOLERANCE
	outside = get_connected(near)
	for _ in range(2):
		outside |= (
			np.roll(outside, 1, 0)
			| np.roll(outside, -1, 0)
			| np.roll(outside, 1, 1)
			| np.roll(outside, -1, 1)
		)
	return np.where(outside[..., None], knock_out(pixels, color), pixels)


def reach_contrast(rgb: np.ndarray, tile: tuple, minimum: float) -> np.ndarray:
	"""Mixes each colour toward white on a dark tile, or black on a light one, as little as it takes to reach `minimum`."""
	target = 1.0 if tile == DARK_TILE else 0.0
	out = rgb.copy()
	for share in np.linspace(0.05, 1, 20):
		short = contrast(out, tile) < minimum
		if not short.any():
			break
		out[short] = rgb[short] + (target - rgb[short]) * share
	return out


def adapt(
	pixels: np.ndarray, tile: tuple, minimum: float, paint: np.ndarray | None = None
) -> tuple[np.ndarray, float]:
	"""Recolours exposed ink that would vanish on `tile`. Returns the copy and the share of ink recoloured.

	With `paint` (a removed box's colour), that ink takes the box's colour. Otherwise its lightness flips, and on
	the light tile only white and gray ink flips: a pale brand colour turned dark reads as a different colour. A
	saturated colour the flip barely moves, such as a pure blue, is then mixed toward the tile's opposite.
	"""
	ink = pixels[..., 3] > INK_ALPHA
	weak = ink & (contrast(pixels[..., :3], tile) < minimum)
	if paint is None and tile == LIGHT_TILE:
		weak &= np.ptp(pixels[..., :3], axis=2) < NEUTRAL_CHROMA
	weak = get_exposed(weak, ~ink)

	out = pixels.copy()
	rgb = pixels[..., :3]
	if paint is None:
		shift = 1 - rgb.max(axis=2) - rgb.min(axis=2)
		recolored = rgb.copy()
		recolored[weak] = reach_contrast(np.clip(rgb[weak] + shift[weak, None], 0, 1), tile, minimum)
	else:
		recolored = np.broadcast_to(paint, rgb.shape)
	out[..., :3] = np.where(weak[..., None], recolored, rgb)

	share = pixels[..., 3][weak].sum() / max(pixels[..., 3][ink].sum(), 1e-6)
	return out, float(share)


def to_rgb(color: str) -> np.ndarray:
	return np.array([int(color[index : index + 2], 16) for index in (1, 3, 5)]) / 255


def to_hex(color: np.ndarray) -> str:
	return "#%02x%02x%02x" % tuple(int(channel * 255) for channel in color)


def to_image(pixels: np.ndarray) -> Image.Image:
	return Image.fromarray((pixels * 255).round().astype(np.uint8), "RGBA")


def recolor(pixels: np.ndarray, original: np.ndarray, pairs: list[list]) -> np.ndarray:
	"""Sets ink near each `[from, to]` colour of `original` to `to`, fading out between 1 and 2 tolerances (default 0.2)."""
	out = pixels.copy()
	for pair in pairs:
		tolerance = pair[2] if len(pair) > 2 else RECOLOR_TOLERANCE
		distance = np.abs(original[..., :3] - to_rgb(pair[0])).max(axis=2)
		weight = np.clip(2 - distance / tolerance, 0, 1)[..., None]
		out[..., :3] = out[..., :3] * (1 - weight) + to_rgb(pair[1]) * weight
	return out


def tint(pixels: np.ndarray, color: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
	"""White artwork on a `color` box in that colour instead, as faint as the white was (Nesscale's steps).
	Returns the light and dark copies; the dark one is lifted toward white so the faint parts still read."""
	share = np.clip(((pixels[..., :3] - color) / (1 - color)).mean(axis=2), 0, 1) * pixels[..., 3]
	share[share < INK_ALPHA] = 0
	light = np.zeros_like(pixels)
	light[..., :3] = color
	light[..., 3] = share
	dark = light.copy()
	dark[..., :3] = color * 0.7 + 0.3
	dark[..., 3] = np.where(share > 0, 0.3 + 0.7 * share, 0)
	return light, dark


def paint_brand(
	pixels: np.ndarray, dark: np.ndarray, color: np.ndarray, light: np.ndarray | None
) -> np.ndarray:
	"""Gives white, black or gray artwork from a removed coloured box that box's colour on the dark tile too,
	lightened only as far as it needs to read: what the light copy painted (`light`, Girman's white mark) and what
	the dark copy lightened (Traffic Tech's letters). Coloured artwork keeps its colour (Havenir's green ring), and
	a black or gray box has no brand colour, so its artwork stays as it is.
	"""
	if np.ptp(color) < NEUTRAL_CHROMA:
		return dark

	def changed(copy: np.ndarray) -> np.ndarray:
		return np.abs(copy[..., :3] - pixels[..., :3]).max(axis=2) > 0.02

	artwork = changed(dark) | (changed(light) if light is not None else False)
	artwork &= np.ptp(pixels[..., :3], axis=2) < NEUTRAL_CHROMA
	out = dark.copy()
	out[..., :3] = np.where(
		artwork[..., None], reach_contrast(color[None], DARK_TILE, STRICT_CONTRAST)[0], dark[..., :3]
	)
	return out


def nudge(pixels: np.ndarray, shift: list[float]) -> np.ndarray:
	"""Moves the ink off centre by `[x, y]` shares of its size, with transparent margin on the other side."""
	height, width = pixels.shape[:2]
	x, y = round(2 * abs(shift[0]) * width), round(2 * abs(shift[1]) * height)
	margin = (
		(y if shift[1] > 0 else 0, y if shift[1] < 0 else 0),
		(x if shift[0] > 0 else 0, x if shift[0] < 0 else 0),
		(0, 0),
	)
	return np.pad(pixels, margin)


def remove_background(pixels: np.ndarray) -> tuple[np.ndarray, list[np.ndarray], np.ndarray]:
	"""Strips margins and boxes. Returns the artwork, the removed colours (outermost first) and its (top, left) offset."""
	pixels, offset = trim(pixels)
	boxes = []
	for _ in range(MAX_PASSES):
		color = get_background_color(pixels)
		if color is None:
			break
		boxes.append(color)
		inner, shift = trim(remove_margin(pixels, color))
		if get_background_color(inner) is not None:
			pixels, offset = inner, offset + shift
			continue
		# The innermost background also fills letter counters, so it goes everywhere.
		pixels, shift = trim(knock_out(pixels, color))
		offset = offset + shift
		break

	pixels, shift = trim(drop_specks(remove_white_corners(pixels)))
	return pixels, boxes, offset + shift


def remove_white_corners(pixels: np.ndarray) -> np.ndarray:
	"""Clears near-white left in the corners once a rounded box comes off (the page behind its corners)."""
	for y, x in ((0, 0), (0, -1), (-1, 0), (-1, -1)):
		corner = pixels[y, x]
		if corner[3] > INK_ALPHA and corner[:3].min() > 0.9:
			pixels = remove_margin(pixels, corner[:3])
	return pixels


def drop_specks(pixels: np.ndarray) -> np.ndarray:
	"""Clears tiny ink islands at the edges, such as JPEG specks in a box's corners, which would skew the trim.

	More than a few is a dotted design (Navari, Nestorbird), so then nothing is cleared.
	"""
	mask = pixels[..., 3] > INK_ALPHA
	height, width = mask.shape
	specks = []
	for x0, y0, x1, y1 in get_blocks(mask):
		at_edge = (
			min(x0, y0) < EDGE_SHARE * min(width, height)
			or x1 > (1 - EDGE_SHARE) * width
			or y1 > (1 - EDGE_SHARE) * height
		)
		if at_edge and mask[y0:y1, x0:x1].sum() < SPECK_SHARE * mask.sum():
			specks.append((x0, y0, x1, y1))
	if len(specks) > MAX_SPECKS:
		return pixels

	out = pixels.copy()
	for x0, y0, x1, y1 in specks:
		out[y0:y1, x0:x1, 3] = 0
	return out


def cut(pixels: np.ndarray, offset: np.ndarray, box: list[int]) -> tuple[np.ndarray, np.ndarray]:
	"""Cuts an (x0, y0, x1, y1) box in original pixels out of processed artwork at `offset`. Returns it trimmed, with its offset."""
	top, left = max(box[1] - offset[0], 0), max(box[0] - offset[1], 0)
	part, shift = trim(pixels[top : box[3] - offset[0], left : box[2] - offset[1]])
	return part, offset + np.array([top, left]) + shift


def resize(pixels: np.ndarray, scale: float) -> np.ndarray:
	height, width = pixels.shape[:2]
	size = (max(round(width * scale), 1), max(round(height * scale), 1))
	return np.asarray(to_image(pixels).resize(size, Image.LANCZOS), dtype=np.float64) / 255


def compose(parts: list[tuple[np.ndarray, np.ndarray]], scales: list[float]) -> np.ndarray:
	"""Lays parts out left to right at their original gaps, each scaled by its factor and centred on the tallest."""
	gaps = [
		max(int(after[1] - before[1] - part.shape[1]), 0) for (part, before), (_, after) in pairwise(parts)
	]
	parts = [
		(resize(part, scale) if scale != 1 else part, offset)
		for (part, offset), scale in zip(parts, scales, strict=True)
	]
	height = max(part.shape[0] for part, _ in parts)
	canvas = np.zeros((height, sum(part.shape[1] for part, _ in parts) + sum(gaps), 4))
	x = 0
	for (part, _), gap in zip(parts, [*gaps, 0], strict=True):
		y = (height - part.shape[0]) // 2
		canvas[y : y + part.shape[0], x : x + part.shape[1]] = part
		x += part.shape[1] + gap
	return canvas


def erase(pixels: np.ndarray, boxes: list[list[int]]) -> np.ndarray:
	"""Fills each (x0, y0, x1, y1) box with the median of its edge, so a tagline on a box takes the box's colour."""
	out = pixels.copy()
	for x0, y0, x1, y1 in boxes:
		region = out[y0:y1, x0:x1]
		region[:] = np.median(border(region), axis=0)
	return out
