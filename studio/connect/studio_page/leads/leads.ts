// The partner's Leads, styled as Frappe CRM's list: quick filters with Refresh, Filter, Sort
// and Columns, a full-width table and a footer with page size and count.
// A row opens the lead's page. No Create: every lead here is a customer who sent the partner a
// brief, with all the briefs they sent since.

import { computed, onScopeDispose, ref } from "vue"
import { PRM_STAGES, PROBABILITY, lastAt, leadTitle, ownerOptions, requirementBadge, requirementTooltip, stageColor, stageName } from "@app/utils/partnerLeads"
import { matchesFilters } from "@app/utils/listFilters"
import { dealForLead } from "@app/utils/partnerDeals"
import { clockOrDate } from "@app/utils/partnerRecords"
import { startTracking } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"

const STAGE_OPTIONS = [{ label: "Any stage", value: "" }, ...PRM_STAGES.map((stage) => ({ label: stage, value: stage }))]
const PROBABILITY_ORDER = ["Hot", "Warm", "Cold", ""]
const SORTS = [
	{ value: "reply", label: "Last reply" },
	{ value: "stage", label: "Stage" },
	{ value: "probability", label: "Probability" },
	{ value: "name", label: "Lead name" },
]
const COLUMNS = [
	{ key: "company", label: "Company", width: "minmax(0,1fr)" },
	{ key: "stage", label: "Stage", width: "11rem" },
	{ key: "status", label: "Status", width: "7rem" },
	{ key: "owner", label: "Assigned to", width: "11rem" },
	{ key: "probability", label: "Probability", width: "7rem" },
]
const PAGE_SIZES = [20, 50, 100].map((n) => ({ label: String(n), value: n }))
const asOptions = (values) => values.map((value) => ({ label: value, value }))

// What the Filter button can filter on, and each lead's value for it.
function filterFields(team) {
	return [
		{ fieldname: "project_name", label: "Lead", type: "text" },
		{ fieldname: "company", label: "Company", type: "text" },
		{ fieldname: "stage", label: "Stage", type: "select", options: asOptions(PRM_STAGES) },
		{ fieldname: "communication_status", label: "Status", type: "select", options: asOptions(["Open", "Replied"]) },
		{ fieldname: "owner", label: "Assigned to", type: "select", options: ownerOptions(team).slice(1) },
		{ fieldname: "probability", label: "Probability", type: "select", options: asOptions(PROBABILITY) },
		{ fieldname: "updated", label: "Updated", type: "date" },
	]
}
const filterValues = (lead) => ({ ...lead, updated: lead.last_message_at })

export default function setup(context) {
	startTracking(context)
	const { call } = context

	const leads = ref([])
	const team = ref([])
	const loading = ref(true)
	const loadError = ref("")

	const query = ref("")
	const stage = ref("")
	const owner = ref("")
	const filters = ref([])
	const sort = ref("reply")
	const shownColumns = ref(COLUMNS.map((c) => c.key))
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
			const data = await call("connect.api.leads.list_leads")
			// A converted lead is in Deals now.
			leads.value = data.leads
				.filter((lead) => !dealForLead(lead.name))
				.map((lead) => ({ ...lead, stage: stageName(lead.stage) }))
			team.value = data.team
			loadError.value = ""
		} catch (err) {
			// A Finance or Member login opening /leads by URL is told why.
			loadError.value = err?.messages?.[0] || "Couldn't load your leads. Refresh to try again."
		} finally {
			loading.value = false
		}
	}
	load()

	// A message in any lead's thread can change its status or stage, as a customer withdrawing a hire does.
	context.socket?.on("connect_new_message", load)
	onScopeDispose(() => context.socket?.off("connect_new_message", load))

	async function refresh() {
		refreshing.value = true
		await load()
		refreshing.value = false
	}

	// Only the business moves a row: newest reply first unless another sort is picked.
	function compare(a, b) {
		if (sort.value === "stage") return PRM_STAGES.indexOf(a.stage) - PRM_STAGES.indexOf(b.stage)
		if (sort.value === "probability") return PROBABILITY_ORDER.indexOf(a.probability) - PROBABILITY_ORDER.indexOf(b.probability)
		if (sort.value === "name") return a.project_name.localeCompare(b.project_name)
		return lastAt(b) - lastAt(a)
	}

	function matches(lead, q) {
		if (q && !lead.project_name.toLowerCase().includes(q) && !lead.company?.toLowerCase().includes(q)) return false
		if (stage.value && lead.stage !== stage.value) return false
		if (owner.value && (owner.value === "none" ? lead.owner : lead.owner !== owner.value)) return false
		return matchesFilters(filterValues(lead), filters.value)
	}

	const rows = computed(() => {
		const q = query.value.trim().toLowerCase()
		return leads.value
			.filter((lead) => matches(lead, q))
			.sort(compare)
			.map(toRow)
	})
	const page = computed(() => rows.value.slice(0, pageSize.value))
	const isFiltered = computed(() => Boolean(query.value.trim() || stage.value || owner.value || filters.value.length))

	// Bold while a reply waits on you, as CRM bolds an unseen row.
	function toRow(lead) {
		const waiting = lead.needs_reply
		return {
			...lead,
			project: leadTitle(lead),
			requirementBadge: requirementBadge(lead),
			requirementTooltip: requirementTooltip(lead),
			route: `/leads/${lead.name}`,
			companyLabel: lead.company,
			stageColor: stageColor(lead.stage),
			// Open while the customer wrote last, as Frappe CRM shows it; Replied once you answered.
			statusTheme: lead.communication_status === "Open" ? "amber" : "gray",
			ownerName: lead.owner_name || lead.owner || "",
			probabilityLabel: lead.probability || "—",
			updated: clockOrDate(lastAt(lead)),
			titleWeight: waiting ? "500" : "420",
			titleColor: waiting ? "var(--ink-gray-9)" : "var(--ink-gray-8)",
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
		ownerOptions: computed(() => [{ label: "Anyone", value: "" }, ...ownerOptions(team.value)]),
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
			if (loading.value) return "Loading leads…"
			if (loadError.value) return loadError.value
			return isFiltered.value ? "No leads match" : "No leads yet"
		}),
		emptyDescription: computed(() =>
			loading.value || loadError.value || isFiltered.value ? "" : "Briefs from customers show up here",
		),
		emptyIcon: "lucide-users",
	}
}
