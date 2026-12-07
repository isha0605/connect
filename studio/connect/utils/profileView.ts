// What the shared profile sections show: the Studio components partnerprofilesections (photos to
// "In their words"), partnerprofilestories (Featured by Frappe and Success stories) and
// partnerprofilefounding (the founders' letter). The Listing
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

// The questions, in the order "In their words" asks them. The origin story has its own letter
// at the end of the profile (partnerprofilefounding).
const ANSWERS = [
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

// "A", "A & B", "A, B & C": how the founders sign the letter.
function joinNames(names) {
	if (names.length < 2) return names[0] || ""
	return `${names.slice(0, -1).join(", ")} & ${names[names.length - 1]}`
}

// The founders' names in the letter are written in Caveat, a handwriting face frappe-ui doesn't have.
// Served from the app (connect/public/fonts/caveat): Latin, and Latin Extended for accented names.
const SIGNATURE_FONT_ID = "connect-signature-font"
const SIGNATURE_FONT_FACES = [
	["caveat-500-latin.woff2", "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD"],
	["caveat-500-latin-ext.woff2", "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF"],
]

function loadSignatureFont() {
	if (document.getElementById(SIGNATURE_FONT_ID)) return
	const style = document.createElement("style")
	style.id = SIGNATURE_FONT_ID
	style.textContent = SIGNATURE_FONT_FACES.map(
		([file, range]) =>
			`@font-face { font-family: "Caveat"; font-style: normal; font-weight: 500; font-display: swap; src: url("/assets/connect/fonts/caveat/${file}") format("woff2"); unicode-range: ${range}; }`,
	).join("\n")
	document.head.append(style)
}

// profile, stories and isEditing are refs or computeds; selectedStoryIndustry is the page's variable.
// viewerCurrency, a ref, is the customer's currency: the rate shows in it first. draft, a ref, is the
// Listing's edited profile: while editing, the letter signs off with the founders being edited.
export function useProfileView({
	profile,
	stories,
	isEditing,
	selectedStoryIndustry,
	forCustomers = false,
	viewerCurrency = null,
	draft = null,
}) {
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

	// The founders' letter: the title names the company by its short name, and a blank line starts a paragraph.
	// Every founder signs it. Customers see Frappe's default story until the partner writes one; the partner sees an empty state.
	loadSignatureFont()
	const foundingStory = computed(() => {
		const p = profile.value || {}
		const text = (p.origin_story || "").trim() || (forCustomers ? DEFAULT_ANSWERS.origin_story : "")
		const companyName = p.short_name || p.company_name || ""
		const signers = isEditing.value && draft ? draft.value.founders : p.founders
		const founders = (signers || []).filter((founder) => founder.member_name)
		return {
			title: `How ${companyName} came to be`,
			signoff: {
				founders: founders.map((founder, index) => ({ ...founder, index })),
				names: joinNames(founders.map((founder) => founder.member_name)),
				role: `${founders.length > 1 ? "Founders" : "Founder"} of ${companyName}`,
				hasFounders: founders.length > 0,
			},
			paragraphs: text
				.split(/\n\s*\n/)
				.map((paragraph) => paragraph.trim())
				.filter(Boolean)
				.map((paragraph, index) => ({ text: paragraph, index })),
			hasStory: Boolean(text),
			// The partner's own Listing asks for the story while there's none.
			invite: `Tell customers how ${companyName} came to be`,
			// The story box speaks as the founders will sign it.
			placeholder: `${founders.length === 1 ? "I" : "We"} started ${companyName} in 2015 because…`,
		}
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
		answers,
		foundingStory,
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
