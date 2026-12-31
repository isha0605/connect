// One customer, laid out like a deal in Frappe CRM: owner and stage in the top bar, the record in
// tabs, and a side panel of facts. The same tabs a lead has (Messages, Follow-ups, Activity, Notes), so a
// lead that's won keeps its history. Read from connect.api.partner_customers. A customer who wants
// to link waits on the team's Approve link; sites and MRR are demo data until they come from
// Frappe Cloud.

import { computed, onScopeDispose, ref, watch } from "vue"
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
	FOLLOW_UP_MODES,
	activityRows,
	companyRows,
	copyText,
	emptyFollowUp,
	followUpValues,
	toActivityEntries,
	toFollowUpRows,
	toNoteRows,
} from "@app/utils/partnerRecords"
import { revealLatestMessage, useConversation } from "@app/utils/partnerConversation"
import { useSidePanel } from "@app/utils/sidePanel"
import { startTracking } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"

// A linked customer moves between these by hand; Awaiting approval only leaves through Approve link.
const LINKED_STAGES = Object.keys(STAGES).filter((stage) => stage !== AWAITING_APPROVAL)

export default function setup(context) {
	startTracking(context)

	const { call } = context
	const customerId = computed(() => context.router.currentRoute.value.params.customer_id)
	// The customer as get_customer returns it, with its notes, follow-ups and activity.
	const record = ref(null)
	const team = ref([])
	const me = ref("")
	const loading = ref(false)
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
		} catch {
			record.value = null
		} finally {
			loading.value = false
		}
	}
	watch(customerId, load, { immediate: true })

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
	const ownerOptions = computed(() =>
		team.value.map((member) => ({ label: member.full_name || member.user, value: member.user })),
	)

	function setStage(stage) {
		if (stage !== customer.value.stage) save({ stage }, `Moved to ${stage}`)
	}

	function setOwner(user) {
		if (user === customer.value.owner) return
		const owner = ownerOptions.value.find((option) => option.value === user)
		save({ assigned_to: user }, `Assigned to ${owner.label}`)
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
	const tab = ref("sites")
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
		followUpMethod: "connect.api.partner_customers.log_customer_follow_up",
		me,
		socket: context.socket,
	})
	const hasThread = computed(() => Boolean(record.value?.thread))
	watch(customerId, () => {
		tab.value = "sites"
		sideOpen.value = false
		conversation.resetDraft()
	})
	const tabs = [
		{ value: "sites", label: "Sites", iconLeft: "lucide-globe" },
		{ value: "messages", label: "Messages", iconLeft: "lucide-message-square" },
		{ value: "followups", label: "Follow-ups", iconLeft: "lucide-phone" },
		{ value: "activity", label: "Activity", iconLeft: "lucide-history" },
		{ value: "attachments", label: "Attachments", iconLeft: "lucide-paperclip" },
		{ value: "notes", label: "Notes", iconLeft: "lucide-notebook-pen" },
	]
	// ?tab=messages, from a link to this customer's chat (search, a notification), opens on that tab.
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

	// ── Follow-ups ──────────────────────────────────────────────────────────
	const followUpOpen = ref(false)
	const followUpForm = ref(emptyFollowUp())

	function startFollowUp() {
		followUpForm.value = emptyFollowUp(customer.value.contact || "")
		followUpOpen.value = true
	}

	async function saveFollowUp() {
		try {
			record.value = await call("connect.api.partner_customers.log_customer_follow_up", {
				name: customerId.value,
				values: followUpValues(followUpForm.value),
			})
		} catch (error) {
			toast.error(error?.messages?.[0] || "Couldn't add the follow-up.")
			return
		}
		followUpOpen.value = false
		toast.success("Follow-up added")
	}

	// ── Activity ────────────────────────────────────────────────────────────
	const expandedGroups = ref({})
	const activity = computed(() =>
		record.value ? activityRows(toActivityEntries(record.value.activity), expandedGroups.value) : [],
	)

	function toggleGroup(id) {
		expandedGroups.value = { ...expandedGroups.value, [id]: !expandedGroups.value[id] }
	}

	// ── Notes: the team's own about this customer, never sent to them ─────
	// Written in a dialog; the list shows it once saved.
	const noteDraft = ref("")
	const noteOpen = ref(false)
	const savingNote = ref(false)

	function openNote() {
		noteDraft.value = ""
		noteOpen.value = true
	}

	async function addNote() {
		const text = noteDraft.value.trim()
		if (!text || savingNote.value) return
		savingNote.value = true
		try {
			const notes = await call("connect.api.partner_customers.add_customer_note", { name: customerId.value, content: text })
			record.value = { ...record.value, notes }
		} catch (error) {
			toast.error(error?.messages?.[0] || "Couldn't add the note.")
			return
		} finally {
			savingNote.value = false
		}
		noteDraft.value = ""
		noteOpen.value = false
		toast.success("Note added")
	}

	// ── Side panel ──────────────────────────────────────────────────────────
	const { sideOpen, openSide, closeSide } = useSidePanel({
		panel: "cd-aside",
		openButton: "cd-details-btn",
		closeButton: "cd-aside-close",
		page: "cd-record",
	})
	const openSections = ref({ customer: true, billing: true, company: true, contact: true })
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
		crumb: computed(() => customer.value?.name || (loading.value ? "" : "Not found")),
		ownerName: computed(() => customer.value?.ownerName || "Assign"),
		hasOwner: computed(() => Boolean(customer.value?.owner)),
		stageLabel: computed(() => customer.value?.stage || ""),
		stageMenu: LINKED_STAGES.map((stage) => ({ label: stage, onClick: () => setStage(stage) })),
		ownerMenu: computed(() =>
			ownerOptions.value.map((option) => ({ label: option.label, onClick: () => setOwner(option.value) })),
		),
		stageOptions: LINKED_STAGES.map((stage) => ({ label: stage, value: stage })),
		ownerOptions,
		ownerValue: computed(() => customer.value?.owner || ""),
		setStage,
		setOwner,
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
		followUps: computed(() => toFollowUpRows(record.value?.follow_ups || [])),
		followUpOpen,
		followUpForm,
		followUpModes: FOLLOW_UP_MODES,
		startFollowUp,
		saveFollowUp,
		closeFollowUp: () => (followUpOpen.value = false),
		activity,
		toggleGroup,
		notes: computed(() => toNoteRows(record.value?.notes || [])),
		noteDraft,
		noteOpen,
		savingNote,
		openNote,
		closeNote: () => (noteOpen.value = false),
		addNote,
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
