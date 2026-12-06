// The partners on a project's page, in tabs by where each stands (Pragati's ProjectBids, the boxed
// list): Quotes, Waiting, Suggested, and Closed for every "no". Suggested lists the partners the
// project matches that nobody has written to; Contact opens their conversation beside the list.

import { computed, ref, watch } from "vue"
import { moneyFor } from "@app/utils/money"

const TAB_LABELS = { quoted: "Quotes", waiting: "Waiting", suggested: "Suggested", closed: "Closed" }
// Quotes and Waiting always show; the others only while someone is in them.
const ALWAYS_SHOWN = ["quoted", "waiting"]
const QUOTED_STATUSES = ["Quoted", "Interested", "Hire Requested"]
// A waiting firm takes the open-lead blue; a "no" from the partner takes red, yours gray.
const CLOSED = {
	passed: { label: "You passed", dot: "var(--surface-gray-5)" },
	hidden: { label: "Hidden", dot: "var(--surface-gray-5)" },
	declined: { label: "Declined to quote", dot: "var(--surface-red-6)" },
	"hire-declined": { label: "Declined the hire", dot: "var(--surface-red-6)" },
}
const CLOSED_KIND = { "Not Interested": "passed", "Hire Declined": "hire-declined", "Partner Declined": "declined" }
const EMPTY = {
	quoted: { icon: "lucide-inbox", title: "No quotes yet", text: "Quotes from partners you contact show here." },
	waiting: { icon: "lucide-clock", title: "No one is preparing a quote", text: "Partners you contact show here until they quote." },
}
const HIRE_REQUEST_DAYS = 7

export function useProjectPartnerList({ project, quotes, suggestions, currency, route, router, actions }) {
	const quoteRows = computed(() =>
		quotes.value
			.filter((row) => QUOTED_STATUSES.includes(row.status))
			.sort((a, b) => pinnedFirst(a, b) || interestedFirst(a, b) || arrivedFirst(a, b))
			.map((row) => quoteRow(row)),
	)
	const waitingRows = computed(() => quotes.value.filter((row) => row.status === "Awaiting").map(waitingRow))
	const suggestedRows = computed(() => suggestions.value.filter((row) => !row.hidden).map(suggestedRow))
	const closedRows = computed(() => [
		...quotes.value.filter((row) => ["Not Interested", "Hire Declined"].includes(row.status)).map(closedQuoteRow),
		...suggestions.value.filter((row) => row.hidden).map(hiddenRow),
		...quotes.value.filter((row) => row.status === "Partner Declined").map(closedQuoteRow),
	])
	const rowsByTab = { quoted: quoteRows, waiting: waitingRows, suggested: suggestedRows, closed: closedRows }

	const tabs = computed(() =>
		Object.keys(TAB_LABELS)
			.filter((key) => ALWAYS_SHOWN.includes(key) || rowsByTab[key].value.length)
			.map((key) => ({ label: TAB_LABELS[key], value: key, count: String(rowsByTab[key].value.length) })),
	)

	// The open tab is in the URL (?tab=waiting), so a visit to Messages comes back to it. A link
	// without one opens on the first tab with someone in it, never on an empty Quotes, so the page
	// picks it once the partners have loaded (chooseFirstTab).
	const tab = ref("")
	const firstFull = () => ["quoted", "waiting", "suggested"].find((key) => rowsByTab[key].value.length) || "quoted"
	function chooseFirstTab() {
		const asked = String(route.query.tab || "")
		tab.value = tabs.value.some((option) => option.value === asked) ? asked : firstFull()
	}
	// A tab that empties and goes (the last hidden partner restored) falls back the same way.
	watch(tabs, (shown) => {
		if (tab.value && !shown.some((option) => option.value === tab.value)) tab.value = firstFull()
	})
	watch(tab, (value) => {
		if (value && route.query.tab !== value) router.replace({ query: { ...route.query, tab: value } })
	})

	const visibleRows = computed(() => (rowsByTab[tab.value] || quoteRows).value)
	const emptyState = computed(() => (visibleRows.value.length ? null : EMPTY[tab.value] || EMPTY.quoted))

	// ---- Rows ----
	function partnerOf(row) {
		return {
			partner: row.partner,
			name: row.company_name,
			logo: row.logo || "",
			tier: row.tier || "",
			place: row.city || row.country || "",
			thread: row.thread || null,
		}
	}

	function quoteRow(row) {
		const requested = row.status === "Hire Requested"
		const daysLeft = requested ? hireDaysLeft(row.hire_response_by) : 0
		return {
			...partnerOf(row),
			key: row.name,
			quote: row,
			badge: requested ? { label: "Hire requested", theme: "blue" } : null,
			meta: requested ? `· ${daysLeft} ${daysLeft === 1 ? "day" : "days"} left to reply` : "",
			price: moneyFor(row.amount, row.currency, currency()),
			weeks: weeksOf(row.timeline_weeks),
			isStale: !!row.quoted_before_update,
			menu: [
				requested && { label: "Cancel request", icon: "lucide-x", onClick: () => actions.cancelHireRequest() },
				!requested && { label: "Not interested", icon: "lucide-thumbs-down", onClick: () => actions.notInterested(row) },
			].filter(Boolean),
			hasMessage: true,
			primary: !isHiring() ? { label: "Hire", onClick: () => actions.hire(row) } : null,
		}
	}

	function waitingRow(row) {
		return {
			...partnerOf(row),
			key: row.name,
			quote: row,
			status: { label: "Awaiting quote", dot: "var(--surface-blue-7)" },
			menu: [],
			hasMessage: true,
			primary: null,
		}
	}

	function suggestedRow(row) {
		const item = {
			...partnerOf(row),
			key: `suggested-${row.partner}`,
			suggestion: row,
			isSuggested: true,
			menu: [{ label: "Hide", icon: "lucide-eye-off", onClick: () => actions.hide(row, true) }],
			hasMessage: false,
		}
		// "Contact", not "Send requirements": nothing goes until it's sent from the panel.
		item.primary = { label: "Contact", onClick: () => actions.contact(item) }
		return item
	}

	function closedQuoteRow(row) {
		const kind = CLOSED_KIND[row.status]
		const isHireDeclined = kind === "hire-declined"
		return {
			...partnerOf(row),
			key: row.name,
			quote: row,
			closed: {
				...CLOSED[kind],
				reason: isHireDeclined && row.decline_reason ? `“${row.decline_reason}”` : "",
				price: kind === "passed" && row.amount ? moneyFor(row.amount, row.currency, currency()) : "",
			},
			menu: [],
			restore: kind === "passed" ? () => actions.restore(row) : null,
			hasMessage: true,
			primary: null,
		}
	}

	function hiddenRow(row) {
		return {
			...partnerOf(row),
			key: `hidden-${row.partner}`,
			suggestion: row,
			closed: { ...CLOSED.hidden, reason: "", price: "" },
			menu: [],
			restore: () => actions.hide(row, false),
			hasMessage: true,
			primary: null,
		}
	}

	function isHiring() {
		return project.value?.status === "Hiring"
	}

	return { tabs, tab, chooseFirstTab, visibleRows, emptyState }
}

// The quote a hire request is out for stays first: with no alert above the list, its row is
// where the request shows. Then quotes the customer shared details with, then arrival order.
function pinnedFirst(a, b) {
	return Number(b.status === "Hire Requested") - Number(a.status === "Hire Requested")
}

function interestedFirst(a, b) {
	return Number(b.status === "Interested") - Number(a.status === "Interested")
}

function arrivedFirst(a, b) {
	const at = (row) => (row.quoted_on ? new Date(row.quoted_on).getTime() : Infinity)
	return at(a) - at(b)
}

function hireDaysLeft(responseBy) {
	if (!responseBy) return HIRE_REQUEST_DAYS
	return Math.max(1, Math.ceil((new Date(responseBy).getTime() - Date.now()) / 864e5))
}

function weeksOf(weeks) {
	return weeks ? `${weeks} ${weeks === 1 ? "week" : "weeks"}` : ""
}

export function shortDate(at) {
	return at ? new Date(at).toLocaleDateString("en-US", { month: "short", day: "numeric" }) : ""
}
