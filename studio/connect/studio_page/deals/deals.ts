// The partner's Deals, styled as the Leads list (Frappe CRM's list): quick filters with Refresh, Filter, Sort and Columns, a full-width table and a footer with
// page size and count. A row opens the deal's page. Reads sample deals until the Deal record
// lands (issue 1).

import { computed, h, ref } from "vue"
import { Avatar } from "frappe-ui"
import { DEAL_STAGES, dealStageColor, listDeals, nextFollowUpLabel, stageDot } from "@app/utils/partnerDeals"
import { PROBABILITY, ownerOptions } from "@app/utils/partnerLeads"
import { matchesFilters } from "@app/utils/listFilters"
import { clockOrDate, toTime } from "@app/utils/partnerRecords"
import { startTracking } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"


const STAGE_OPTIONS = [{ label: "Any stage", value: "" }, ...DEAL_STAGES.map((stage) => ({ label: stage, value: stage, icon: stageDot(stage) }))]
const PROBABILITY_ORDER = ["Hot", "Warm", "Cold", ""]
const SORTS = [
	{ value: "updated", label: "Updated" },
	{ value: "followup", label: "Next follow-up" },
	{ value: "stage", label: "Stage" },
	{ value: "probability", label: "Probability" },
	{ value: "name", label: "Company" },
]
// In the table's order. Frappe owner starts hidden.
const COLUMNS = [
	{ key: "stage", label: "Stage", width: "11rem" },
	{ key: "probability", label: "Probability", width: "7rem" },
	{ key: "owner", label: "Assigned to", width: "11rem" },
	{ key: "followup", label: "Next follow-up", width: "9rem" },
	{ key: "frappe_owner", label: "Frappe owner", width: "11rem" },
]
const HIDDEN_AT_FIRST = ["frappe_owner"]
const PAGE_SIZES = [20, 50, 100].map((n) => ({ label: String(n), value: n }))
const asOptions = (values) => values.map((value) => ({ label: value, value }))

// What the Filter button can filter on, and each deal's value for it.
// A person's avatar as the option icon; Unassigned gets an empty dashed circle.
const withAvatar = (option) => ({
	...option,
	icon: option.value === "none" ? "lucide-circle-dashed" : () => h(Avatar, { label: option.label, size: "xs" }),
})

function filterFields(team) {
	return [
		{ fieldname: "company", label: "Company", type: "text" },
		{ fieldname: "stage", label: "Stage", type: "select", options: asOptions(DEAL_STAGES) },
		{ fieldname: "owner", label: "Assigned to", type: "select", options: ownerOptions(team).slice(1) },
		{ fieldname: "probability", label: "Probability", type: "select", options: asOptions(PROBABILITY) },
		{ fieldname: "frappe_owner", label: "Frappe owner", type: "text" },
		{ fieldname: "updated", label: "Updated", type: "date" },
	]
}
const filterValues = (deal) => ({ ...deal, updated: deal.modified })

const FOLLOW_UP_COLORS = { overdue: "var(--ink-red-4)", none: "var(--ink-gray-5)", due: "var(--ink-gray-7)" }

export default function setup(context) {
	startTracking(context)

	const deals = ref([])
	const team = ref([])
	const loading = ref(true)
	const loadError = ref("")

	const query = ref("")
	const stage = ref("")
	const owner = ref("")
	const filters = ref([])
	const sort = ref("updated")
	const shownColumns = ref(COLUMNS.map((c) => c.key).filter((key) => !HIDDEN_AT_FIRST.includes(key)))
	const pageSize = ref(20)
	const refreshing = ref(false)

	const isShown = (key) => shownColumns.value.includes(key)

	const sortMenu = computed(() =>
		SORTS.map((o) => ({ label: o.label, selected: sort.value === o.value, onClick: () => (sort.value = o.value) })),
	)
	const columnsMenu = computed(() =>
		COLUMNS.map((c) => ({ label: c.label, selected: isShown(c.key), onClick: () => toggleColumn(c.key) })),
	)

	function toggleColumn(key) {
		shownColumns.value = isShown(key) ? shownColumns.value.filter((k) => k !== key) : [...shownColumns.value, key]
	}

	const gridColumns = computed(() => ({
		base: ["minmax(0,1fr)", "auto"],
		md: ["minmax(0,2fr)", ...COLUMNS.filter((c) => isShown(c.key)).map((c) => c.width), "6rem"],
	}))

	async function load() {
		try {
			const data = await listDeals()
			deals.value = data.deals
			team.value = data.team
			loadError.value = ""
		} catch (err) {
			loadError.value = err?.messages?.[0] || "Couldn't load your deals. Refresh to try again."
		} finally {
			loading.value = false
		}
	}
	load()

	async function refresh() {
		refreshing.value = true
		await load()
		refreshing.value = false
	}

	// A deal with no follow-up sorts last.
	const followUpTime = (deal) => (deal.next_follow_up ? toTime(deal.next_follow_up) : Infinity)

	function compare(a, b) {
		if (sort.value === "followup") return followUpTime(a) - followUpTime(b)
		if (sort.value === "stage") return DEAL_STAGES.indexOf(a.stage) - DEAL_STAGES.indexOf(b.stage)
		if (sort.value === "probability") return PROBABILITY_ORDER.indexOf(a.probability) - PROBABILITY_ORDER.indexOf(b.probability)
		if (sort.value === "name") return a.company.localeCompare(b.company)
		return toTime(b.modified) - toTime(a.modified)
	}

	function matches(deal, q) {
		if (q && !deal.company.toLowerCase().includes(q)) return false
		if (stage.value && deal.stage !== stage.value) return false
		if (owner.value && (owner.value === "none" ? deal.owner : deal.owner !== owner.value)) return false
		return matchesFilters(filterValues(deal), filters.value)
	}

	const rows = computed(() => {
		const q = query.value.trim().toLowerCase()
		return deals.value
			.filter((deal) => matches(deal, q))
			.sort(compare)
			.map(toRow)
	})
	const page = computed(() => rows.value.slice(0, pageSize.value))
	const isFiltered = computed(() => Boolean(query.value.trim() || stage.value || owner.value || filters.value.length))

	function toRow(deal) {
		const followUp = nextFollowUpLabel(deal.next_follow_up)
		const followUpTone = followUp.overdue ? "overdue" : deal.next_follow_up ? "due" : "none"
		return {
			...deal,
			id: deal.name,
			route: `/deals/${deal.name}`,
			stageColor: dealStageColor(deal.stage),
			ownerName: deal.owner_name || deal.owner || "",
			frappeOwner: deal.frappe_owner,
			probabilityLabel: deal.probability || "—",
			followUpLabel: followUp.label,
			followUpColor: FOLLOW_UP_COLORS[followUpTone],
			updated: clockOrDate(toTime(deal.modified)),
		}
	}

	function clearFilters() {
		query.value = ""
		stage.value = ""
		owner.value = ""
		filters.value = []
	}

	return {
		myContext: useMyContext(),
		query,
		stage,
		owner,
		stageOptions: STAGE_OPTIONS,
		ownerOptions: computed(() => [{ label: "Anyone", value: "" }, ...ownerOptions(team.value).map(withAvatar)]),
		filters,
		filterFields: computed(() => filterFields(team.value)),
		sortMenu,
		sortLabel: computed(() => SORTS.find((o) => o.value === sort.value).label),
		columnsMenu,
		gridColumns,
		isShown,
		pageSize,
		pageSizes: PAGE_SIZES,
		refreshing,
		refresh,
		page,
		isFiltered,
		clearFilters,
		footerCount: computed(() => `${page.value.length} of ${rows.value.length}`),
		emptyTitle: computed(() => {
			if (loading.value) return "Loading deals…"
			if (loadError.value) return loadError.value
			return isFiltered.value ? "No deals match" : "No deals yet"
		}),
		emptyDescription: computed(() =>
			loading.value || loadError.value || isFiltered.value ? "" : "Qualified leads show up here",
		),
		emptyIcon: "lucide-briefcase-business",
	}
}
