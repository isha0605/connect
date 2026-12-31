// The partner's Customers, as Frappe CRM's list: quick filters with Refresh, Filter, Sort and
// Columns, a full-width table and a footer with page size and count. Customers awaiting approval
// come first, as they wait on the team: approving the link moves them to Onboarding. Sites and MRR
// are demo data until they come from Frappe Cloud. Past projects (PastProjects.vue) are the work
// done before Connect, whose customers the partner asks for a review.

import { computed, ref } from "vue"
import { toast } from "frappe-ui"
import { BILLING, STAGES, approveLink, isAwaitingApproval, money, toCustomer } from "@app/utils/partnerCustomers"
import { followUpCell, followUpTime, ownerOptions, teamAndPastOwners } from "@app/utils/partnerLeads"
import { dotIcon, isFilterSet, matchesFilters, withOwnerIcon } from "@app/utils/listFilters"
import { startTracking } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"

const STAGE_OPTIONS = Object.keys(STAGES).map((stage) => ({ label: stage, value: stage, icon: dotIcon(STAGES[stage].color) }))
const PAYS_OPTIONS = Object.entries(BILLING).map(([value, label]) => ({ label, value }))
const SORTS = [
	{ value: "name", label: "Customer" },
	{ value: "followup", label: "Next follow-up" },
	{ value: "mrr", label: "MRR" },
	{ value: "linked", label: "Linked" },
]
const COLUMNS = [
	{ key: "stage", label: "Stage", width: "9rem" },
	{ key: "followup", label: "Next follow-up", width: "8rem" },
	{ key: "pays", label: "Who pays", width: "11rem" },
	{ key: "owner", label: "Assigned to", width: "9rem" },
	{ key: "sites", label: "Sites", width: "4rem" },
	{ key: "mrr", label: "MRR", width: "6rem" },
]
const NUMBER_COLUMNS = ["sites", "mrr"]
const PAGE_SIZES = [20, 50, 100].map((n) => ({ label: String(n), value: n }))

// What the Filter button can filter on.
function filterFields(owners) {
	return [
		{ fieldname: "name", label: "Customer", type: "text" },
		{ fieldname: "contact", label: "Contact", type: "text" },
		{ fieldname: "stage", label: "Stage", type: "select", options: STAGE_OPTIONS },
		{ fieldname: "billing", label: "Who pays", type: "select", options: PAYS_OPTIONS },
		{ fieldname: "owner", label: "Assigned to", type: "select", options: ownerOptions(owners).slice(1).map(withOwnerIcon) },
	]
}

const bySort = {
	followup: (a, b) => (a.stage === "Churned") - (b.stage === "Churned") || followUpTime(a.nextFollowUp) - followUpTime(b.nextFollowUp) || a.name.localeCompare(b.name),
	name: (a, b) => a.name.localeCompare(b.name),
	mrr: (a, b) => b.mrr - a.mrr,
	linked: (a, b) => String(b.linkedOn || "").localeCompare(String(a.linkedOn || "")),
}

const matchesQuery = (query, ...fields) => !query || fields.some((field) => field?.toLowerCase().includes(query))

export default function setup(context) {
	startTracking(context)
	const { route } = context

	// Which list shows. Past projects has no control here: Getting started, the public profile and
	// review request notifications link to it.
	const view = computed(() => (route.query.view === "past" ? "past" : "customers"))

	const query = ref("")
	const stage = ref("")
	const owner = ref("")
	const filters = ref([])
	const sort = ref("followup")
	const shownColumns = ref(COLUMNS.map((c) => c.key))
	const pageSize = ref(20)
	const customers = ref([])
	const team = ref([])

	const owners = computed(() => teamAndPastOwners(team.value, customers.value.map((c) => ({ owner: c.owner, owner_name: c.ownerName }))))

	const isShown = (key) => shownColumns.value.includes(key)
	const sortMenu = computed(() =>
		SORTS.map((o) => ({ label: o.label, selected: sort.value === o.value, onClick: () => (sort.value = o.value) })),
	)
	const sortLabel = computed(() => SORTS.find((o) => o.value === sort.value).label)

	// Without any row menu, its column would only leave a gap after the last one. Read from every
	// customer, so filtering or paging doesn't move the columns.
	const hasActions = computed(() => customers.value.some(isAwaitingApproval))
	const visibleColumns = computed(() => COLUMNS.filter((c) => isShown(c.key)))
	// Spare width is shared, so the name doesn't push the other columns far away. Every column keeps
	// a readable width, so in a narrow window the table scrolls sideways instead. Numbers stay narrow.
	const gridColumns = computed(() => {
		const menu = hasActions.value ? ["2rem"] : []
		return {
			base: ["minmax(0,1fr)", ...menu],
			md: ["minmax(11.5rem,1.5fr)", ...visibleColumns.value.map((c) => (NUMBER_COLUMNS.includes(c.key) ? c.width : `minmax(${c.width},1fr)`)), ...menu],
		}
	})

	const loadError = ref("")
	// Only the first load: Refresh keeps the rows.
	const loading = ref(true)
	async function load() {
		try {
			const data = await context.call("connect.api.partner_customers.list_customers")
			customers.value = data.customers.map(toCustomer)
			team.value = data.team
			loadError.value = ""
		} catch (err) {
			// A failed refresh keeps the rows already on the page.
			if (customers.value.length) toast.error("Couldn't refresh your customers. Try again.")
			// A Member opening /customers by URL is told why.
			else loadError.value = err?.messages?.[0] || "Couldn't load customers. Refresh to try again."
		} finally {
			loading.value = false
		}
	}
	load()

	const rank = (customer) => (isAwaitingApproval(customer) ? 0 : 1)
	const allRows = computed(() =>
		[...customers.value].sort((a, b) => rank(a) - rank(b) || bySort[sort.value](a, b)).map(toRow),
	)

	const rows = computed(() => {
		const q = query.value.trim().toLowerCase()
		return allRows.value
			.filter((c) => matchesQuery(q, c.name, c.contact))
			.filter((c) => !stage.value || c.stage === stage.value)
			.filter((c) => !owner.value || (owner.value === "none" ? !c.owner : c.owner === owner.value))
			.filter((c) => matchesFilters(c, filters.value))
	})
	const page = computed(() => rows.value.slice(0, pageSize.value))
	const isFiltered = computed(() => Boolean(query.value.trim() || stage.value || owner.value || filters.value.some(isFilterSet)))
	const footerCount = computed(() => (loading.value || loadError.value ? "" : `${page.value.length} of ${rows.value.length}`))

	// Everything a row shows, worked out once so the template only reads fields.
	function toRow(customer) {
		return {
			...customer,
			...followUpCell(customer.nextFollowUp),
			stageLabel: customer.stage,
			stageColor: STAGES[customer.stage]?.color,
			paysLabel: BILLING[customer.billing] || "—",
			siteCount: customer.sites.length,
			mrrLabel: customer.mrr ? money(customer.mrr) : "—",
			route: `/customers/${customer.id}`,
			actions: isAwaitingApproval(customer)
				? [{ label: "Approve link", icon: "lucide-check", onClick: () => approve(customer) }]
				: [],
		}
	}

	async function approve(customer) {
		try {
			await approveLink(context.call, customer.id)
			toast.success(`${customer.name} linked. They're Onboarding now.`)
			await load()
		} catch (error) {
			toast.error(error?.messages?.[0] || "Couldn't approve the link.")
		}
	}

	// The follow-up sits in a row that opens the record, so its own click stops there. A click meant
	// for a new tab stays the row's.
	function openFollowUps(event, row) {
		if (event.metaKey || event.ctrlKey) return
		event.preventDefault()
		event.stopPropagation()
		context.router.push(`${row.route}?tab=followups`)
	}

	function clearFilters() {
		query.value = ""
		stage.value = ""
		owner.value = ""
		filters.value = []
	}

	return {
		myContext: useMyContext(),
		view,
		query,
		stage,
		owner,
		stageOptions: STAGE_OPTIONS,
		ownerOptions: computed(() => ownerOptions(owners.value).map(withOwnerIcon)),
		filters,
		filterFields: computed(() => filterFields(owners.value)),
		sortMenu,
		sortLabel,
		columns: COLUMNS,
		shownColumns,
		gridColumns,
		shownOptionalColumns: computed(() => visibleColumns.value.map((c) => c.key)),
		loading,
		hasActions,
		isShown,
		pageSize,
		pageSizes: PAGE_SIZES,
		refresh: load,
		page,
		isFiltered,
		clearFilters,
		openFollowUps,
		footerCount,
		emptyTitle: computed(() => {
			if (loadError.value) return loadError.value
			return isFiltered.value ? "No customers match" : "No customers yet"
		}),
		emptyDescription: computed(() =>
			loadError.value || isFiltered.value ? "" : "Linked customers show up here",
		),
		hasDemoData: computed(() => customers.value.some((c) => c.isDemo && c.sites.length)),
	}
}
