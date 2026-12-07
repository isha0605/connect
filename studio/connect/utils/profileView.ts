// What the shared profile sections show: the Studio components partnerprofilesections (photos to
// "In their words") and partnerprofilestories (Featured by Frappe and Success stories). The Listing
// and the public profile both spread this into their setup's return, so the sections read the same
// names on either page. Each page passes its own profile record and the stories in the order to show.
// On the public profile (forCustomers) a section with nothing in it is left out, since its empty
// note speaks to the partner ("Add your founder…"); the partner's own Listing keeps the notes.

import { computed, ref } from "vue"
import { currencySymbol, hourlyRate } from "@app/utils/money"
import {
	DEFAULT_ANSWERS,
	MIN_CLIENT_LOGOS,
	clientLogoCount,
	clientLogoRow,
	featureRows,
	imageTile,
	orderedLogoStories,
	storyIndustryOptions,
	storyLogo,
	storyRowLogoSize,
	storyView,
} from "@app/utils/partnerProfile"

// The three questions, in the order "In their words" asks them.
const ANSWERS = [
	{ key: "origin_story", icon: "lucide-book-open", label: "How we got here" },
	{ key: "why_choose_them", icon: "lucide-unplug", label: "Why work with us and who should work with us" },
	{ key: "how_we_work", icon: "lucide-wrench", label: "How we'll work together" },
]
// The grid shows the cover and two more; the second of those says how many more there are.
const GALLERY_TILES = 3
export const STORIES_SECTION = "stories-section"
// Reviews listed before "Show all", on both profile pages.
export const REVIEWS_SHOWN = 4
// Lucide's star, filled, as a CSS mask: icon classes draw outlines only, and a rating star is filled.
const STAR_PATH =
	"M11.525 2.295a.53.53 0 0 1 .95 0l2.31 4.679a2.123 2.123 0 0 0 1.595 1.16l5.166.756a.53.53 0 0 1 .294.904l-3.736 3.638a2.123 2.123 0 0 0-.611 1.878l.882 5.14a.53.53 0 0 1-.771.56l-4.618-2.428a2.122 2.122 0 0 0-1.973 0L6.396 21.01a.53.53 0 0 1-.77-.56l.881-5.139a2.122 2.122 0 0 0-.611-1.879L2.16 9.795a.53.53 0 0 1 .294-.906l5.165-.755a2.122 2.122 0 0 0 1.597-1.16z"
const FILLED_STAR_MASK = `url("data:image/svg+xml,${encodeURIComponent(
	`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" stroke="black" stroke-width="2" stroke-linejoin="round"><path d="${STAR_PATH}"/></svg>`,
)}")`

export function openInNewTab(url) {
	if (url) window.open(url, "_blank", "noopener")
}

// profile, stories and isEditing are refs or computeds; selectedStoryIndustry is the page's variable.
// viewerCurrency, a ref, is the customer's currency: the rate shows in it first.
export function useProfileView({ profile, stories, isEditing, selectedStoryIndustry, forCustomers = false, viewerCurrency = null }) {
	const photos = computed(() => (profile.value?.photos || []).map((photo, index) => ({ ...photo, index })))
	const sidePhotos = computed(() => {
		const more = photos.value.length - GALLERY_TILES
		return photos.value.slice(1, GALLERY_TILES).map((photo, index) => ({ ...photo, more: index === 1 && more > 0 ? `+${more}` : "" }))
	})

	// Shown instead of the row: why the public profile has no logos yet.
	const clientLogosNote = computed(() => {
		const count = clientLogoCount(stories.value)
		if (!orderedLogoStories(stories.value).length) return "No client logos yet. They come from your success stories."
		if (count < MIN_CLIENT_LOGOS) return `The logo row shows on your profile once it has ${MIN_CLIENT_LOGOS} logos. It has ${count}.`
		return ""
	})

	const details = computed(() => {
		const p = profile.value || {}
		const pmm = Math.round(Number(p.pmm_level) || 0)
		// An app chip shows the app's logo, when it has one.
		const logos = p.app_logos || {}
		return {
			pmm: pmm ? String(pmm) : "Not rated yet",
			certified: [
				p.erpnext_certified ? { label: `${p.erpnext_certified} ERPNext` } : null,
				p.framework_certified ? { label: `${p.framework_certified} Framework` } : null,
			].filter(Boolean),
			offices: p.offices || [],
			// A customer sees "Undisclosed"; the partner's own Listing asks them to add it.
			rate: p.hourly_rate
				? hourlyRate(p.hourly_rate, p.currency, viewerCurrency?.value)
				: forCustomers
					? "Undisclosed"
					: "Not added yet",
			hasRate: Boolean(p.hourly_rate),
			industries: p.industry_badges || [],
			// The partner's own picks, then the apps their success stories name on frappe.io.
			apps: [...new Set([...(p.apps || []), ...(p.story_apps || [])])].map((app) => ({ label: app, logo: logos[app] || "" })),
			migrations: p.migrations || [],
			languages: p.languages || [],
		}
	})

	// A written answer, or Frappe's default text where there is one, or a line saying it isn't written yet.
	const unanswered = forCustomers ? "They haven't shared this yet." : "You haven't answered this yet."
	const answers = computed(() => {
		const p = profile.value || {}
		return ANSWERS.map((row, index) => ({
			...row,
			text: p[row.key] || DEFAULT_ANSWERS[row.key] || unanswered,
			last: index === ANSWERS.length - 1,
		}))
	})

	// One story featured, then a list, filtered by industry except while the order is being set.
	const showAllStories = ref(false)
	const shownStories = computed(() =>
		storyView(
			stories.value.map((story, position) => ({ ...story, position })),
			isEditing.value ? "" : selectedStoryIndustry.value,
			showAllStories.value,
		),
	)

	// A verified industry has stories behind it: show only those, where the stories are.
	function showStoriesFor(industry) {
		selectedStoryIndustry.value = industry
		document.querySelector(`[data-component-id="${STORIES_SECTION}"]`)?.scrollIntoView({ behavior: "smooth" })
	}

	return {
		mainPhoto: computed(() => photos.value[0] || null),
		sidePhotos,
		photoColumns: computed(() => (sidePhotos.value.length ? "minmax(0, 2fr) minmax(0, 1fr)" : "minmax(0, 1fr)")),
		clientLogos: computed(() => clientLogoRow(stories.value)),
		clientLogosNote,
		details,
		// Beside the rate box in the Listing editor: the partner types their rate in their currency.
		rateSymbol: computed(() => currencySymbol(profile.value?.currency)),
		founder: computed(() => profile.value?.founder || {}),
		answers,
		featureRows: computed(() => featureRows(profile.value?.features)),
		openFeature: (feature) => openInNewTab(feature.url),
		storyView: shownStories,
		storyCount: computed(() => String(stories.value.length)),
		storyIndustryOptions: computed(() => storyIndustryOptions(stories.value)),
		storyLogo,
		storyRowLogoSize,
		showAllStories,
		showStoriesFor,
		openStory: (story) => openInNewTab(story?.url),
		filledStarMask: FILLED_STAR_MASK,
		imageTile,
		showEmptyNotes: !forCustomers,
	}
}
