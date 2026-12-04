import { useColorScheme } from "frappe-ui"

// The logo sits in a box 80% of the tile (32px in a 40px tile).
const BOX_SHARE = 0.8
// A square logo with half its box inked fills 72% of that box. Lighter artwork gets more area, heavier less.
const SQUARE_FILL = 0.72
const TYPICAL_INK = 0.5
const MIN_INK = 0.05
// Sizing by area makes a narrow mark tall, so one at most 0.8 times as wide as tall stops at 26px of a 32px box.
const NARROW_RATIO = 0.8
const NARROW_MAX_SHARE = 26 / 32

export type PartnerTileLogo = {
	logo?: string
	logo_icon?: string
	logo_tile_enabled?: number
	logo_tile?: string
	logo_tile_dark?: string
	logo_tile_scale?: number
	logo_tile_ratio?: number
	logo_tile_ink?: number
}

export type PartnerTileStyle = { backgroundColor: string; backgroundImage: string; backgroundSize: string }

// The logo tile's background at `tileSize` px: the cleaned logomark (Partner's Logo Tile section) on a gray
// tile, sized by its measured shape so every logo looks the same size beside its neighbours. A partner
// whose cleaned copy is not shown shows its own upload as before, on white and fitted to the tile.
export function partnerTile(partner: PartnerTileLogo | null | undefined, tileSize = 40): PartnerTileStyle {
	const ratio = Number(partner?.logo_tile_ratio)
	if (!partner?.logo_tile_enabled || !partner.logo_tile || !ratio) {
		const upload = partner?.logo_icon || partner?.logo
		return {
			backgroundColor: upload ? "#ffffff" : "var(--surface-gray-2)",
			backgroundImage: upload ? `url("${upload}")` : "none",
			backgroundSize: "contain",
		}
	}

	const isDark = useColorScheme().resolvedColorScheme.value === "dark"
	const image = (isDark && partner.logo_tile_dark) || partner.logo_tile
	const [width, height] = tileLogoSize(ratio, Number(partner.logo_tile_ink), Number(partner.logo_tile_scale) || 1, tileSize * BOX_SHARE)
	return {
		backgroundColor: "var(--surface-gray-1)",
		backgroundImage: `url("${image}")`,
		backgroundSize: `${width.toFixed(1)}px ${height.toFixed(1)}px`,
	}
}

function tileLogoSize(ratio: number, ink: number, scale: number, box: number): [number, number] {
	const area = (SQUARE_FILL * box * scale) ** 2 * Math.sqrt(TYPICAL_INK / Math.max(ink || TYPICAL_INK, MIN_INK))
	let width = Math.sqrt(area * ratio)
	width /= Math.max(width / box, width / ratio / box, 1)
	if (ratio <= NARROW_RATIO) width = Math.min(width, NARROW_MAX_SHARE * box * ratio)
	return [width, width / ratio]
}
