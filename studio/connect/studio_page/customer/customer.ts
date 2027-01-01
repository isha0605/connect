// One customer, laid out like a deal in Frappe CRM: owner and stage in the top bar, the record in
// tabs, and a side panel of facts. The same tabs a lead has (Messages, Follow-ups, Activity, Notes), so a
// lead that's won keeps its history. Read from connect.api.partner_customers. A customer who wants
// to link waits on the team's Approve link; sites and MRR are demo data until they come from
// Frappe Cloud.

import { computed, markRaw, onScopeDispose, nextTick, ref, watch } from "vue"
import { ownerOptions, stageColor as leadStageColor, namedStages } from "@app/utils/partnerLeads"
import { FILES_CHANGED } from "@app/utils/recordAttachments"
import { toast } from "frappe-ui"
import {
	BILLING,
	STAGES,
	AWAITING_APPROVAL,
	approveLink,
	isAwaitingApproval,
	longDate,
	money,
	toCustomer,
} from "@app/utils/partnerCustomers"
import {
	companyRows,
	copyText,
	toActivityEntries,
} from "@app/utils/partnerRecords"
import { revealLatestMessage, useConversation } from "@app/utils/partnerConversation"
import { useFollowUps } from "@app/utils/followUps"
import { useRecordData } from "@app/utils/recordData"
import { saveProblem } from "@app/utils/dataFields"
import { IMPLEMENTATIONS } from "@app/utils/partnerDeals"
import DetailsIcon from "@app/studio_components/DetailsIcon.vue"
import { useTeamNotes } from "@app/utils/teamNotes"
import { followUpActivity, noteActivity, toTimeline } from "@app/utils/partnerTimeline"
import { recordStores } from "@app/utils/recordStores"
import { useSidePanel } from "@app/utils/sidePanel"
import { startTracking } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"
import { dotIcon, withOwnerIcon } from "@app/utils/listFilters"

// The Activity also shows the stages of this customer's leads.
const stageColor = (stage) => STAGES[stage]?.color || leadStageColor(stage)

// A linked customer moves between these by hand; Awaiting approval only leaves through Approve link.
const LINKED_STAGES = Object.keys(STAGES).filter((stage) => stage !== AWAITING_APPROVAL)

// Messaging comes back in the next release; until then a customer has no Messages tab.
const SHOW_MESSAGES = false

export default function setup(context) {
	startTracking(context)

	const { call } = context
	const customerId = computed(() => context.router.currentRoute.value.params.customer_id)
	// The customer as get_customer returns it, with its notes, follow-ups and activity.
	const record = ref(null)
	const team = ref([])
	const me = ref("")
	const loading = ref(false)
	const loadFailed = ref(false)
	const retrying = ref(false)
	const customer = computed(() => (record.value ? toCustomer(record.value) : null))

	async function load() {
		if (!customerId.value) return
		// Another customer's record mustn't show while this one loads.
		if (record.value?.name !== customerId.value) record.value = null
		loading.value = !record.value
		try {
			const result = await call("connect.api.partner_customers.get_customer", { name: customerId.value })
			record.value = result.customer
			team.value = result.team
			me.value = result.me
			loadFailed.value = false
		} catch (error) {
			record.value = null
			// A customer that's gone, or another team's, isn't a failed load: trying again won't help.
			loadFailed.value = !["DoesNotExistError", "PermissionError"].includes(error?.exc_type)
		} finally {
			loading.value = false
		}
	}
	watch(customerId, load, { immediate: true })

	async function retry() {
		retrying.value = true
		await load()
		retrying.value = false
	}

	// Saves what the team changed, then reads the customer again for its Activity.
	// `done` is the toast that confirms it.
	async function save(values, done = "") {
		try {
			await call("connect.api.partner_customers.update_customer", { name: customerId.value, ...values })
			await load()
			if (done) toast.success(done)
		} catch (error) {
			toast.error(error?.messages?.[0] || "Couldn't save the change.")
		}
	}

	// ── Top bar: owner, stage and Approve link ──────────────────────────────
	const isWaiting = computed(() => Boolean(customer.value && isAwaitingApproval(customer.value)))
	const ownerChoices = computed(() => ownerOptions(team.value))

	function setStage(stage) {
		if (stage !== customer.value.stage) save({ stage }, `Moved to ${stage}`)
	}

	function setOwner(user) {
		const next = user === "none" ? "" : user
		if (next === (customer.value.owner || "")) return
		const owner = ownerChoices.value.find((option) => option.value === next)
		save({ assigned_to: next }, next ? `Assigned to ${owner.label}` : "Unassigned")
	}

	const approving = ref(false)
	async function approve() {
		approving.value = true
		try {
			await approveLink(call, customerId.value)
			toast.success(`${customer.value.name} linked. They're Onboarding now.`)
			await load()
		} catch (error) {
			toast.error(error?.messages?.[0] || "Couldn't approve the link.")
		} finally {
			approving.value = false
		}
	}

	// ── Tabs ────────────────────────────────────────────────────────────────
	const tab = ref("activity")
	// Opening Messages eases down to the newest message.
	watch([tab, loading], ([current, busy]) => {
		if (current === "messages" && !busy) revealLatestMessage("cd-msg")
	})

	// ── Messages: their chat with the partner, the same one their lead showed ──
	const conversation = useConversation({
		call,
		toast,
		record,
		reload: load,
		me,
		socket: context.socket,
	})
	const hasThread = computed(() => Boolean(record.value?.thread))
	watch(customerId, () => {
		tab.value = "activity"
		sideOpen.value = false
		conversation.resetDraft()
		teamNotes.closeNote()
		// A dialog left open would save to the record now on screen.
		followUps.closeFollowUp()
		followUps.closeMeeting()
	})
	const tabs = [
		{ value: "activity", label: "Activity", iconLeft: "lucide-sparkle" },
		{ value: "data", label: "Data", iconLeft: markRaw(DetailsIcon) },
		{ value: "sites", label: "Sites", iconLeft: "lucide-globe" },
		{ value: "followups", label: "Follow-ups", iconLeft: "lucide-phone" },
		{ value: "attachments", label: "Attachments", iconLeft: "lucide-paperclip" },
		{ value: "notes", label: "Notes", iconLeft: "lucide-file-text" },
		...(SHOW_MESSAGES ? [{ value: "messages", label: "Messages", iconLeft: "lucide-message-square" }] : []),
	]
	// ?tab=, from a link (search, a notification), opens on that tab.
	// Watched, not read once: Studio runs this before a navigation into the page lands.
	watch(
		() => context.router.currentRoute.value.query.tab,
		(requested) => {
			if (tabs.some((item) => item.value === requested)) tab.value = requested
		},
		{ immediate: true },
	)

	const isPartnerPays = computed(() => customer.value?.billing === "Partner")
	const sites = computed(() =>
		(customer.value?.sites || []).map((site) => ({
			...site,
			meta: isPartnerPays.value
				? site.plan
				: [site.plan, site.region, site.status, site.apps.join(", ")].filter(Boolean).join(" · "),
			amountLabel: money(site.amount),
		})),
	)

	// ── Follow-ups, notes and activity: the same tabs as a deal's ───────────
	const stores = recordStores({ call, page: "customer", name: customerId, reload: () => refresh() })
	const followUps = useFollowUps({
		data: record,
		// A customer is never lost or won again, so a meeting that has passed stays overdue.
		closed: computed(() => false),
		// An invite is posted in the customer's chat, so it takes an open chat and an email.
		contact: computed(() => ({
			name: customer.value?.contact,
			email: record.value?.thread && !record.value.thread_closed ? customer.value?.email : "",
		})),
		store: stores.followUps,
	})
	const teamNotes = useTeamNotes({ data: record, store: stores.notes })
	// A copied note link opens that note, once its record has loaded.
	watch(
		() => record.value?.name,
		() => teamNotes.openLinkedNote(context.router.currentRoute.value.query.note),
	)

	const expandedGroups = ref({})
	function toggleGroup(id) {
		expandedGroups.value = { ...expandedGroups.value, [id]: !expandedGroups.value[id] }
	}

	// From a meeting in the Activity. Its line goes away with the tab, so focus moves to the new tab.
	async function openFollowUps() {
		tab.value = "followups"
		await nextTick()
		document.querySelector('[role="tab"][aria-selected="true"]')?.focus()
	}

	const { recordData: customerData, lastSaved, saveData, undoData, withMoney } = useRecordData({
		method: "connect.api.partner_customers.update_customer",
		call,
		record,
		name: customerId,
		refresh: () => refresh(),
	})

	// Scope and packs save in the Data tab's queue: two saves at once on a record deadlock.
	async function setScope(scope) {
		if (!scope || scope === customerData.value.values.project_scope) return
		try {
			await saveData({ project_scope: scope })
			toast.success(`Scope set to ${scope}`)
		} catch (error) {
			toast.error(saveProblem(error))
		}
	}
	const setPacks = (starter_packs) => saveData({ starter_packs }).catch((error) => toast.error(saveProblem(error)))

	const activity = computed(() => {
		const entries = toActivityEntries([
			...(record.value?.activity || []).map(withMoney),
			...followUpActivity(record.value?.follow_ups || [], false),
			...noteActivity(record.value?.notes || []),
		]).sort((a, b) => b.at - a.at)
		return toTimeline(namedStages(entries), expandedGroups.value, stageColor)
	})

	// ── Side panel ──────────────────────────────────────────────────────────
	const { sideOpen, openSide, closeSide } = useSidePanel({
		panel: "cd-aside",
		openButton: "cd-details-btn",
		closeButton: "cd-aside-close",
		page: "cd-record",
	})
	const openSections = ref({ customer: true, project: true, billing: true, company: true, contact: true })
	function toggleSection(key) {
		openSections.value = { ...openSections.value, [key]: !openSections.value[key] }
	}

	// The Attachments tab says when a file is added or deleted, for the Activity tab. A failed
	// read leaves the page as it is: the file change itself went through.
	async function refresh() {
		const name = customerId.value
		const result = await call("connect.api.partner_customers.get_customer", { name }).catch(() => null)
		if (result && name === customerId.value) record.value = result.customer
	}
	window.addEventListener(FILES_CHANGED, refresh)
	onScopeDispose(() => window.removeEventListener(FILES_CHANGED, refresh))

	return {
		myContext: useMyContext(),
		customer,
		loadingSaved: loading,
		crumb: computed(() => customer.value?.name || (loading.value ? "" : loadFailed.value ? "Customer" : "Not found")),
		missingTitle: computed(() => (loadFailed.value ? "Couldn't load this customer" : "This customer isn't in your list")),
		missingActionLabel: computed(() => (loadFailed.value ? "Try again" : "All customers")),
		missingAction: () => (loadFailed.value ? retry() : context.router.push("/customers")),
		retrying,
		ownerName: computed(() => customer.value?.ownerName || "Assign"),
		hasOwner: computed(() => Boolean(customer.value?.owner)),
		stageLabel: computed(() => customer.value?.stage || ""),
		stageColor: computed(() => stageColor(customer.value?.stage)),
		stageMenu: computed(() =>
			LINKED_STAGES.map((stage) => ({ label: stage, icon: dotIcon(stageColor(stage)), selected: stage === customer.value?.stage, onClick: () => setStage(stage) })),
		),
		// Unassigned takes the owner off, so it's only there when the customer has one.
		ownerMenu: computed(() =>
			ownerChoices.value
				.filter((o) => o.value !== "none" || customer.value?.owner)
				.map(withOwnerIcon)
				.map((o) => ({ label: o.label, icon: o.icon, selected: o.value === customer.value?.owner, onClick: () => setOwner(o.value) })),
		),
		stageOptions: LINKED_STAGES.map((stage) => ({ label: stage, value: stage })),
		ownerOptions: ownerChoices,
		ownerValue: computed(() => customer.value?.owner || "none"),
		setStage,
		setOwner,
		scopeOptions: IMPLEMENTATIONS.map((scope) => ({ label: scope, value: scope })),
		setScope,
		setPacks,
		isWaiting,
		approving,
		approve,
		tab,
		tabs,
		...conversation,
		hasThread,
		// The blocks are the lead's, which call a chat nobody can write in "closed".
		closed: computed(() => !hasThread.value || Boolean(record.value?.thread_closed)),
		sites,
		isPartnerPays,
		sitesEmptyTitle: computed(() => (isWaiting.value ? "Not linked yet" : "No sites yet")),
		sitesEmptyText: computed(() =>
			isWaiting.value ? "Approve the link to see their sites" : "Their sites show up here",
		),
		// after the conversation, whose message box schedules with the same dialog
		...followUps,
		activity,
		customerData,
		lastSaved,
		saveData,
		undoData,
		toggleGroup,
		openFollowUps,
		...teamNotes,
		sideOpen,
		openSide,
		closeSide,
		openSections,
		toggleSection,
		companyRows: computed(() => (customer.value ? companyRows(customer.value) : [])),
		sourceLabel: computed(() => customer.value?.source || ""),
		mrrLabel: computed(() => (customer.value?.mrr ? money(customer.value.mrr) : "—")),
		whoPaysLabel: computed(() => BILLING[customer.value?.billing] || "—"),
		linkedLabel: computed(() => {
			const c = customer.value
			if (!c) return ""
			if (isAwaitingApproval(c)) return "Not yet"
			return c.linkedOn ? longDate(c.linkedOn) : "Yes"
		}),
		isDemo: computed(() => Boolean(customer.value?.isDemo && customer.value.sites.length)),
		emailHref: computed(() => (customer.value?.email ? `mailto:${customer.value.email}` : "")),
		emailTooltip: computed(() => `Email ${customer.value?.contact || customer.value?.name || ""}`),
		copyLink: () => copyText(window.location.href, toast, "Link copied"),
	}
}
