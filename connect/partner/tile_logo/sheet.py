"""Review pages for the partner logo cleanup: each logo's original beside its light and dark tiles, and the
original's blocks numbered for choosing crops."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from connect.partner.tile_logo.pixels import DARK_TILE, INK_ALPHA, LIGHT_TILE, to_image

LIGHT_CARD = (255, 255, 255)
DARK_CARD = (23, 23, 23)
# The tile's sizing (`partnerTile`): the logo stays inside a 32px box in a 40px tile, and a square, half-ink logo
# draws at 72% of it.
TILE = 40
BOX = 32
BASE = 0.72
REFERENCE_DENSITY = 0.5
# A mark at most 0.8 times as wide as tall stops at 26px of the 32px box.
NARROW_RATIO = 0.8
NARROW_MAX_SHARE = 26 / 32
# The ink needs at least 2x its display size in pixels.
MIN_INK_PIXELS = 2 * BOX
SHEET_SCALE = 3


def get_display_size(pixels: np.ndarray, scale: float = 1) -> tuple[float, float]:
	"""The file's size in CSS px, as `partnerTile` computes it: the ink is sized in the box, and the file's margin scales with it."""
	ink = pixels[..., 3] > INK_ALPHA
	ys, xs = np.nonzero(ink)
	ink_width, ink_height = np.ptp(xs) + 1, np.ptp(ys) + 1
	density = ink.sum() / (ink_width * ink_height)
	area = (BASE * BOX * scale) ** 2 * np.sqrt(REFERENCE_DENSITY / max(density, 0.05))
	ratio = ink_width / ink_height
	width = np.sqrt(area * ratio)
	width /= max(width / BOX, width / ratio / BOX, 1)
	if ratio <= NARROW_RATIO:
		width = min(width, NARROW_MAX_SHARE * BOX * ratio)
	factor = width / ink_width
	return pixels.shape[1] * factor, pixels.shape[0] * factor


def get_flags(logo: dict) -> list[str]:
	flags = []
	colored = [box for box in logo["boxes"] if box not in ("#ffffff", "#fefefe", "#fdfdfd")]
	if colored:
		flags.append("box removed " + colored[-1])
	for mode in ("light", "dark"):
		share = logo[f"{mode}_flipped"]
		if 0.15 < share < 0.95:
			flags.append(f"{mode}: {int(share * 100)}% recolored")
		elif share >= 0.95:
			flags.append(f"{mode}: inverted")
	if logo["ink_pixels"] < MIN_INK_PIXELS:
		flags.append(f"low-res ({logo['ink_pixels']}px)")
	return flags


def draw_tile(logo: dict, mode: str, tile: tuple, card: tuple) -> Image.Image:
	size = TILE * SHEET_SCALE
	cell = Image.new("RGB", (size, size), card)
	ImageDraw.Draw(cell).rounded_rectangle([0, 0, size - 1, size - 1], radius=8 * SHEET_SCALE, fill=tile)
	image = to_image(logo[mode])
	width, height = (round(value * SHEET_SCALE) for value in get_display_size(logo[mode], logo["scale"]))
	image = image.resize((max(width, 1), max(height, 1)), Image.LANCZOS)
	cell.paste(image, ((size - image.width) // 2, (size - image.height) // 2), image)
	return cell


def draw_original(pixels: np.ndarray) -> Image.Image:
	size = TILE * SHEET_SCALE
	cell = Image.new("RGB", (size, size), (255, 255, 255))
	draw = ImageDraw.Draw(cell)
	for y in range(0, size, 10):
		for x in range(0, size, 10):
			if (x + y) // 10 % 2:
				draw.rectangle([x, y, x + 9, y + 9], fill=(230, 230, 230))
	content = (pixels[..., 3] > INK_ALPHA) & (pixels[..., :3].min(axis=2) < 0.97)
	ys, xs = np.nonzero(content)
	if len(xs):
		pixels = pixels[max(ys.min() - 4, 0) : ys.max() + 5, max(xs.min() - 4, 0) : xs.max() + 5]
	logo = to_image(pixels)
	logo.thumbnail((size - 8, size - 8), Image.LANCZOS)
	cell.paste(logo, ((size - logo.width) // 2, (size - logo.height) // 2), logo)
	return cell


def draw_sheet(logos: list[dict], output: Path, per_page: int = 12, columns: int = 3) -> None:
	"""Numbered review pages: the original, then the light and dark tiles, with the crop note or the flags."""
	tile, gap, text = TILE * SHEET_SCALE, 12, 52
	cell_width = 3 * tile + 2 * gap
	font = ImageFont.load_default(size=14)
	for page, first in enumerate(range(0, len(logos), per_page), start=1):
		batch = logos[first : first + per_page]
		rows = -(-len(batch) // columns)
		sheet = Image.new(
			"RGB", (columns * (cell_width + 40) + 40, rows * (tile + text + 32) + 40), (255, 255, 255)
		)
		draw = ImageDraw.Draw(sheet)
		for index, logo in enumerate(batch):
			x = 40 + index % columns * (cell_width + 40)
			y = 40 + index // columns * (tile + text + 32)
			sheet.paste(draw_original(logo["original"]), (x, y))
			sheet.paste(draw_tile(logo, "light", LIGHT_TILE, LIGHT_CARD), (x + tile + gap, y))
			sheet.paste(draw_tile(logo, "dark", DARK_TILE, DARK_CARD), (x + 2 * (tile + gap), y))
			draw.text((x, y + tile + 8), f"{first + index + 1}. {logo['name']}", fill=(40, 40, 40), font=font)
			draw.text(
				(x, y + tile + 28),
				logo["note"] or ", ".join(get_flags(logo)) or "-",
				fill=(130, 130, 130),
				font=font,
			)
		sheet.save(output / f"sheet-{page}.png")


def draw_blocks(logos: list[dict], output: Path, per_page: int = 12, columns: int = 3) -> None:
	"""Pages of originals with each detected block boxed and numbered, for choosing crops."""
	cell_width, cell_height = 420, 230
	font = ImageFont.load_default(size=16)
	for page, first in enumerate(range(0, len(logos), per_page), start=1):
		batch = logos[first : first + per_page]
		rows = -(-len(batch) // columns)
		sheet = Image.new("RGB", (columns * cell_width + 20, rows * cell_height + 20), (255, 255, 255))
		draw = ImageDraw.Draw(sheet)
		for index, logo in enumerate(batch):
			x = 20 + index % columns * cell_width
			y = 20 + index // columns * cell_height
			image = to_image(logo["original"])
			scale = min((cell_width - 40) / image.width, (cell_height - 60) / image.height)
			shown = image.resize(
				(max(round(image.width * scale), 1), max(round(image.height * scale), 1)), Image.LANCZOS
			)
			sheet.paste(Image.new("RGB", shown.size, (205, 205, 205)), (x, y))
			sheet.paste(shown, (x, y), shown)
			for number, (x0, y0, x1, y1) in enumerate(logo["blocks"], start=1):
				box = [x + x0 * scale - 2, y + y0 * scale - 2, x + x1 * scale + 2, y + y1 * scale + 2]
				draw.rectangle(box, outline=(230, 0, 90), width=2)
				draw.text((box[0] + 3, box[1] + 2), str(number), fill=(230, 0, 90), font=font)
			draw.text(
				(x, y + cell_height - 52),
				f"{first + index + 1}. {logo['name']}",
				fill=(40, 40, 40),
				font=font,
			)
		sheet.save(output / f"blocks-{page}.png")
