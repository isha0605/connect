// The partner's Leads, styled as Frappe CRM's list: quick filters with Refresh, Filter, Sort
// and Columns, a full-width table and a footer with page size and count.
// A row opens the lead's page. No Create: every lead here is a customer who sent the partner a
// brief, with all the briefs they sent since.

import { computed, nextTick, onScopeDispose, ref } from "vue"
import { toast } from "frappe-ui"
import { PRM_STAGES, PROBABILITY, leadTitle, ownerOptions, stageColor, teamAndPastOwners, followUpCell, followUpTime, isClosed } from "@app/utils/partnerLeads"
import { dotIcon, isFilterSet, matchesFilters, withOwnerIcon } from "@app/utils/listFilters"
import { clockOrDate, toTime } from "@app/utils/partnerRecords"
import { startTracking } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"

const STAGE_OPTIONS = PRM_STAGES.map((stage) => ({ label: stage, value: stage, icon: dotIcon(stageColor(stage)) }))
const PROBABILITY_ORDER = ["Hot", "Warm", "Cold", ""]
const SORTS = [
	{ value: "updated", label: "Updated" },
	{ value: "followup", label: "Next follow-up" },
	{ value: "stage", label: "Stage" },
	{ value: "probability", label: "Probability" },
	{ value: "name", label: "Company" },
]
const COLUMNS = [
	{ key: "stage", label: "Stage", width: "10rem" },
	{ key: "followup", label: "Next follow-up", width: "8rem" },
	{ key: "probability", label: "Probability", width: "6rem" },
	{ key: "owner", label: "Assigned to", width: "10rem" },
]
const PAGE_SIZES = [20, 50, 100].map((n) => ({ label: String(n), value: n }))
const asOptions = (values) => values.map((value) => ({ label: value, value }))

// What the Filter button can filter on, and each lead's value for it.
function filterFields(owners) {
	return [
		{ fieldname: "company", label: "Company", type: "text" },
		{ fieldname: "stage", label: "Stage", type: "select", options: STAGE_OPTIONS },
		{ fieldname: "probability", label: "Probability", type: "select", options: asOptions(PROBABILITY) },
		{ fieldname: "owner", label: "Assigned to", type: "select", options: ownerOptions(owners).slice(1).map(withOwnerIcon) },
		{ fieldname: "updated", label: "Updated", type: "date" },
	]
}
// A save from the list records its time apart from `modified`, which breaks ties in the default
// sort: the row shows the new time without moving.
const changedAt = (lead) => lead.savedAt || lead.modified
const filterValues = (lead) => ({ ...lead, updated: changedAt(lead) })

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
	const sort = ref("followup")
	const shownColumns = ref(COLUMNS.map((c) => c.key))
	const pageSize = ref(20)

	const owners = computed(() => teamAndPastOwners(team.value, leads.value))

	const isShown = (key) => shownColumns.value.includes(key)

	const sortMenu = computed(() =>
		SORTS.map((o) => ({ label: o.label, selected: sort.value === o.value, onClick: () => (sort.value = o.value) })),
	)

	const visibleColumns = computed(() => COLUMNS.filter((c) => isShown(c.key)))
	// Spare width is shared, so the name doesn't push the other columns far away. Every column keeps
	// a readable width, so in a narrow window the table scrolls sideways instead.
	const gridColumns = computed(() => ({
		base: ["minmax(0,1fr)", "auto"],
		md: ["minmax(11.5rem,1.5fr)", ...visibleColumns.value.map((c) => `minmax(${c.width},1fr)`), "6rem"],
	}))

	async function load() {
		try {
			const data = await call("connect.api.leads.list_leads")
			leads.value = data.leads
			team.value = data.team
			loadError.value = ""
		} catch (err) {
			// A failed refresh keeps the rows already on the page.
			if (leads.value.length) toast.error("Couldn't refresh your leads. Try again.")
			// A Finance or Member login opening /leads by URL is told why.
			else loadError.value = err?.messages?.[0] || "Couldn't load your leads. Refresh to try again."
		} finally {
			loading.value = false
		}
	}
	load()

	// A message in any lead's thread can change its status or stage, as a customer withdrawing a hire does.
	context.socket?.on("connect_new_message", load)
	onScopeDispose(() => context.socket?.off("connect_new_message", load))

	// What the first column shows.
	const companyName = (lead) => lead.company || leadTitle(lead)

	// Latest update first unless another sort is picked.
	function compare(a, b) {
		if (sort.value === "stage") return PRM_STAGES.indexOf(a.stage) - PRM_STAGES.indexOf(b.stage)
		if (sort.value === "probability") return PROBABILITY_ORDER.indexOf(a.probability) - PROBABILITY_ORDER.indexOf(b.probability)
		if (sort.value === "followup") return isClosed(a) - isClosed(b) || followUpTime(a.next_follow_up) - followUpTime(b.next_follow_up) || toTime(b.modified) - toTime(a.modified)
		if (sort.value === "name") return companyName(a).localeCompare(companyName(b))
		return toTime(changedAt(b)) - toTime(changedAt(a))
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
	const isFiltered = computed(() => Boolean(query.value.trim() || stage.value || owner.value || filters.value.some(isFilterSet)))

	// Saved from the list itself and patched in place, without reloading. The sort and filters apply
	// to the new value at once.
	async function save(lead, values, changes, done) {
		try {
			const saved = await call("connect.api.leads.update_lead", { name: lead.name, ...values })
			const focused = document.activeElement
			Object.assign(lead, changes, { savedAt: saved.modified })
			// A row that re-sorts upwards is re-inserted, which drops focus from its button.
			await nextTick()
			if (focused?.isConnected && document.activeElement === document.body) focused.focus()
			toast.success(done)
		} catch (error) {
			toast.error(error?.messages?.[0] || "Couldn't save the change.")
		}
	}

	// With CRM sync on, a lead's CRM Lead goes to the same person, so they need a user there.
	function setOwner(lead, member) {
		const user = member?.user || ""
		if (user === (lead.owner || "")) return
		if (member?.in_crm === false) {
			toast.error(`${member.full_name} isn't on your CRM. Create their account there, then match them in Settings → Users.`)
			return
		}
		save(lead, { owner: user }, { owner: user, owner_name: member?.full_name || "" }, user ? `Assigned to ${member.full_name}` : "Unassigned")
	}

	function setProbability(lead, probability) {
		if (probability === (lead.probability || "")) return
		save(lead, { probability }, { probability }, probability ? `Probability set to ${probability}` : "Probability cleared")
	}

	const ownerMenu = (lead) =>
		[...team.value, ...(lead.owner ? [null] : [])].map((member) =>
			withOwnerIcon({
				label: member?.full_name || (member ? member.user : "Unassigned"),
				value: member?.user || "none",
				selected: (member?.user || "") === (lead.owner || ""),
				onClick: () => setOwner(lead, member),
			}),
		)

	// "Clear" undoes a probability picked by mistake. It shows only when there is something to clear,
	// under a divider so it doesn't read as another level.
	function probabilityMenu(lead) {
		const levels = PROBABILITY.map((probability) => ({
			label: probability,
			selected: probability === lead.probability,
			onClick: () => setProbability(lead, probability),
		}))
		if (!lead.probability) return levels
		const clear = [{ label: "Clear", onClick: () => setProbability(lead, "") }]
		return [
			{ group: "Probability", hideLabel: true, options: levels },
			{ group: "Clear", hideLabel: true, options: clear },
		]
	}

	function toRow(lead) {
		return {
			...lead,
			isClosed: isClosed(lead),
			ownerMenu: ownerMenu(lead),
			probabilityMenu: probabilityMenu(lead),
			...followUpCell(lead.next_follow_up),
			project: leadTitle(lead),
			route: `/leads/${lead.name}`,
			companyLabel: companyName(lead),
			stageColor: stageColor(lead.stage),
			ownerName: lead.owner_name || lead.owner || "",
			probabilityLabel: lead.probability || "—",
			updated: clockOrDate(toTime(changedAt(lead))),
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
		query,
		stage,
		owner,
		stageOptions: STAGE_OPTIONS,
		ownerOptions: computed(() => ownerOptions(owners.value).map(withOwnerIcon)),
		filters,
		filterFields: computed(() => filterFields(owners.value)),
		sortMenu,
		sortLabel: computed(() => SORTS.find((o) => o.value === sort.value).label),
		columns: COLUMNS,
		shownColumns,
		gridColumns,
		shownOptionalColumns: computed(() => visibleColumns.value.map((c) => c.key)),
		loading,
		isShown,
		pageSize,
		pageSizes: PAGE_SIZES,
		refresh: load,
		page,
		isFiltered,
		clearFilters,
		openFollowUps,
		footerCount: computed(() => (loading.value || loadError.value ? "" : `${page.value.length} of ${rows.value.length}`)),
		emptyTitle: computed(() => {
			if (loadError.value) return loadError.value
			return isFiltered.value ? "No leads match" : "No leads yet"
		}),
		emptyDescription: computed(() =>
			loadError.value || isFiltered.value ? "" : "Briefs from customers show up here",
		),
		emptyIcon: "lucide-users",
	}
}
