// What a partner card in a list shows besides the partner's own fields: the directory and the
// Saved partners page show the same card.

const NAMES_SHOWN = 3

// The line under the stats: success stories first, then the partner's industries.
// "1 success story in Discrete Manufacturing", "Works across A, B, C, and 1 more".
export function partnerSummary(partner): string {
	const storyCount = partner.success_story_count || 0
	if (storyCount) {
		const stories = `${storyCount} success ${storyCount === 1 ? "story" : "stories"}`
		const categories = partner.success_story_categories || []
		return categories.length ? `${stories} in ${listOf(categories)}` : stories
	}

	if (partner.industries?.length) return `Works across ${listOf(partner.industries)}`
	if (partner.business_processes?.length) return `Expertise across ${listOf(partner.business_processes)}`
	return ""
}

// "A", "A and B", "A, B, and C", "A, B, C, and 2 more".
function listOf(names: string[]): string {
	if (names.length <= 2) return names.join(" and ")

	const shown = names.slice(0, NAMES_SHOWN)
	const rest = names.length - shown.length
	if (rest) return `${shown.join(", ")}, and ${rest} more`
	return `${shown.slice(0, -1).join(", ")}, and ${shown[shown.length - 1]}`
}
