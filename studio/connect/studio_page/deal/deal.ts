// One deal, the same shape as a lead: tabs (Activity, Data, Follow-ups, Notes) and a docked panel of
// facts on the right. Messages is copied from the lead but hidden until messaging returns.
// Reads a sample deal until the Deal record lands (issue 1): every change stays in the page.

import { computed, markRaw, onScopeDispose, nextTick, ref, watch } from "vue"
import { FILES_CHANGED } from "@app/utils/recordAttachments"
import { dialog, toast } from "frappe-ui"
import {
	DEAL_HELP_TYPES,
	DEAL_LOST_REASONS,
	DEAL_STAGES,
	IMPLEMENTATIONS,
	dealStageColor,
	stageDot,
	toDealActivity,
	firstAndMore,
	followUpActivity,
	noteActivity,
	getDeal,
	isDealClosed,
	lostReasonLabel,
} from "@app/utils/partnerDeals"
import { PROBABILITY, ownerOptions } from "@app/utils/partnerLeads"
import {
	clockOrDate,
	copyText,
	toActivityEntries,
	toTime,
} from "@app/utils/partnerRecords"
import { STAGES_WITH_HOSTING, useDealData } from "@app/utils/dealData"
import { useDealFollowUps } from "@app/utils/dealFollowUps"
import { useConversation } from "@app/utils/partnerConversation"
import { startTracking } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"
import { withOwnerIcon } from "@app/utils/listFilters"
import DetailsIcon from "@app/studio_components/DetailsIcon.vue"

// Messaging comes back in the next release; until then the deal has no Messages tab.
const SHOW_MESSAGES = false
const TABS = [
	{ value: "activity", label: "Activity", iconLeft: "lucide-sparkle" },
	{ value: "data", label: "Data", iconLeft: markRaw(DetailsIcon) },
	{ value: "followups", label: "Follow-ups", iconLeft: "lucide-phone" },
	{ value: "attachments", label: "Attachments", iconLeft: "lucide-paperclip" },
	{ value: "notes", label: "Notes", iconLeft: "lucide-file-text" },
	...(SHOW_MESSAGES ? [{ value: "messages", label: "Messages", iconLeft: "lucide-message-square" }] : []),
]
const asOptions = (values) => values.map((value) => ({ label: value, value }))
const STAGE_OPTIONS = asOptions(DEAL_STAGES.filter((stage) => stage !== "Won"))

export default function setup(context) {
	startTracking(context)
	const { call } = context

	const dealId = computed(() => context.router.currentRoute.value.params.deal_id)
	const data = ref(null)
	const team = ref([])
	const me = ref("")
	const loading = ref(true)
	const loadFailed = ref(false)
	const retrying = ref(false)
	const packOptions = ref([])

	async function load() {
		// The route has no params on the first run, before the router resolves it.
		const requested = dealId.value
		if (!requested) return
		// Opening another deal meanwhile makes this answer out of date.
		const isStale = () => requested !== dealId.value
		try {
			const result = await getDeal(requested)
			if (isStale()) return
			data.value = result.deal
			team.value = result.team
			me.value = result.me
			loadFailed.value = false
			openLinkedTab()
			openLinkedNote()
		} catch (error) {
			if (isStale()) return
			data.value = null
			// A deal that's gone, or another team's, isn't a failed load: trying again won't help.
			loadFailed.value = !["DoesNotExistError", "PermissionError"].includes(error?.exc_type)
		} finally {
			if (!isStale()) loading.value = false
		}
	}

	async function retry() {
		retrying.value = true
		await load()
		retrying.value = false
	}

	async function loadPacks() {
		try {
			const catalog = await call("connect.api.starter_pack.get_catalog")
			packOptions.value = catalog.packs.map((pack) => ({ label: pack.pack_name, value: pack.pack_key }))
		} catch {
			toast.error("Couldn't load the Starter Packs. Refresh the page to try again.")
		}
	}
	loadPacks()

	const deal = computed(() => (data.value ? toDeal(data.value) : null))
	const closed = computed(() => (deal.value ? isDealClosed(deal.value) : false))
	const nameOf = (user) => team.value.find((member) => member.user === user)?.full_name || user || ""
	const myName = computed(() => nameOf(me.value) || "You")

	// ── Changes ─────────────────────────────────────────────────────────────
	// Each change is kept on the sample deal and logged in its Activity, as the server will.
	let logged = 0
	function logActivity(entry) {
		// One save can log several entries in the same millisecond.
		const id = `local-${Date.now()}-${logged++}`
		data.value = { ...data.value, activity: [{ id, by: myName.value, at: new Date().toISOString(), ...entry }, ...data.value.activity] }
	}

	function change(field, label, value, done) {
		const from = data.value[field]
		if ((from || "") === (value || "")) return
		data.value = { ...data.value, [field]: value }
		logActivity({ kind: "change", field: label, from: from || "not set", to: value || "not set" })
		if (done) toast.success(done)
	}

	const packNames = (keys) => packOptions.value.filter((o) => keys.includes(o.value)).map((o) => o.label).join(", ")

	function setPacks(packs) {
		const from = packNames(deal.value.packs)
		data.value = { ...data.value, packs }
		logActivity({ kind: "change", field: "packs", from: from || "not set", to: packNames(packs) || "not set" })
	}

	const lostOpen = ref(false)

	function setStage(stage) {
		if (stage === deal.value.stage) return
		if (stage === "Lost") {
			lostOpen.value = true
			return
		}
		if (STAGES_WITH_HOSTING.includes(stage)) {
			stageMove.value = stage
			stageMoveOpen.value = true
			return
		}
		change("stage", "stage", stage, "Stage updated")
	}

	const { dealData, lastSaved, saveData, undoData, resetUndo } = useDealData({ data, logActivity })
	const stageMoveOpen = ref(false)
	const stageMove = ref("")

	async function confirmStageMove({ dealValue, hosting, hostingReason, hostingReasonNote, hostingCost, notOnCloudReason, expectedClose }) {
		await saveData({ deal_value: dealValue, hosting, hosting_cost: hostingCost, not_on_cloud_reason: notOnCloudReason, expected_close: expectedClose })
		data.value = { ...data.value, hosting_reason: hostingReason, hosting_reason_note: hostingReasonNote }
		resetUndo()
		change("stage", "stage", stageMove.value, "Stage updated")
		stageMoveOpen.value = false
	}

	// The dialog opens from a menu item that is gone by the time it closes, so focus would be lost.
	const focusStage = () => document.querySelector('[data-component-id="de-stage-dot"]')?.closest("button")?.focus()

	function confirmLost({ reason, note }) {
		const from = data.value.stage
		data.value = { ...data.value, stage: "Lost", lost_reason: reason, lost_note: note }
		logActivity({ kind: "change", field: "stage", from, to: "Lost", note: [lostReasonLabel(reason), note].filter(Boolean).join(" · ") })
		lostOpen.value = false
		toast.success("Marked as lost")
	}

	function setOwner(user) {
		const next = user === "none" ? "" : user
		const from = nameOf(deal.value.owner)
		if (next === (deal.value.owner || "")) return
		data.value = { ...data.value, owner: next }
		logActivity({ kind: "change", field: "assignee", from: from || "Unassigned", to: nameOf(next) || "Unassigned" })
		toast.success(next ? `Assigned to ${nameOf(next)}` : "Unassigned")
	}

	// ── Ask Frappe for help ─────────────────────────────────────────────────
	const helpOpen = ref(false)

	function sendHelp({ type, note }) {
		const to = deal.value.frappeOwner || "Frappe's sales team"
		logActivity({ kind: "help", text: `asked ${to} for help with ${type.toLowerCase()}`, note })
		helpOpen.value = false
		tab.value = "activity"
	}

	// ── Tabs ────────────────────────────────────────────────────────────────
	const tab = ref("activity")
	const sideOpen = ref(false)

	// The deals list links a follow-up straight to its tab.
	function openLinkedTab() {
		const linked = context.router.currentRoute.value.query.tab
		if (TABS.some((option) => option.value === linked)) tab.value = linked
	}

	// Once another tab is open, a reload or a copied link shouldn't go back to the linked one.
	watch(tab, (value) => {
		const { tab: linked, ...query } = context.router.currentRoute.value.query
		if (linked && linked !== value) context.router.replace({ query })
	})

	// From a meeting in the Activity. Its line goes away with the tab, so focus moves to the new tab.
	async function openFollowUps() {
		tab.value = "followups"
		await nextTick()
		document.querySelector('[role="tab"][aria-selected="true"]')?.focus()
	}

	// Copied from the lead for when Messages comes back; reads the deal's thread, which is empty.
	const conversation = useConversation({
		call,
		toast,
		record: data,
		reload: load,
		followUpMethod: "",
		me,
		socket: context.socket,
	})

	// ── Follow-ups and activity ─────────────────────────────────────────────
	const followUps = useDealFollowUps({ data, myName, contact: computed(() => deal.value?.contact || {}) })

	const activityEntries = computed(() =>
		toActivityEntries([
			...(data.value?.activity || []),
			...followUpActivity(data.value?.follow_ups || [], closed.value),
			...noteActivity(data.value?.notes || []),
		]).sort((a, b) => b.at - a.at),
	)
	const expandedGroups = ref({})
	function toggleGroup(id) {
		expandedGroups.value = { ...expandedGroups.value, [id]: !expandedGroups.value[id] }
	}

	// ── Notes: the team's own about this customer, as Frappe CRM's note cards ──
	const noteOpen = ref(false)
	const noteEditing = ref("")
	const noteTitle = ref("")
	const noteDraft = ref("")

	const notes = computed(() =>
		[...(data.value?.notes || [])]
			.sort((a, b) => Number(b.pinned) - Number(a.pinned) || toTime(b.at) - toTime(a.at))
			.map((note) => ({
				...note,
				byName: note.by_name,
				time: clockOrDate(toTime(note.at)),
				pinnedText: "Pinned",
				menu: noteMenu(note),
			})),
	)

	function noteMenu(note) {
		return [
			{ label: "Edit", icon: "lucide-pencil", onClick: () => openNoteCard(note) },
			{ label: note.pinned ? "Unpin" : "Pin to top", icon: note.pinned ? "lucide-pin-off" : "lucide-pin", onClick: () => togglePin(note) },
			{ label: "Copy link", icon: "lucide-link", onClick: () => copyText(noteLink(note), toast, "Link copied") },
			{ label: "Delete", icon: "lucide-trash-2", onClick: () => deleteNote(note) },
		]
	}

	const noteLink = (note) => `${window.location.origin}${window.location.pathname}?note=${note.id}`

	function openNote() {
		noteEditing.value = ""
		noteTitle.value = ""
		noteDraft.value = ""
		noteOpen.value = true
	}

	function openNoteCard(note) {
		noteEditing.value = note.id
		noteTitle.value = note.title
		noteDraft.value = note.text
		noteOpen.value = true
	}

	// A copied note link opens that note.
	function openLinkedNote() {
		const id = context.router.currentRoute.value.query.note
		const note = data.value?.notes.find((row) => row.id === id)
		if (note) openNoteCard(note)
	}

	function updateNotes(fn) {
		data.value = { ...data.value, notes: fn(data.value.notes) }
	}

	function saveNote() {
		const title = noteTitle.value.trim()
		if (!title) return
		const text = noteDraft.value.trim()
		if (noteEditing.value) {
			updateNotes((rows) => rows.map((row) => (row.id === noteEditing.value ? { ...row, title, text } : row)))
			toast.success("Note saved")
		} else {
			const note = { id: `local-${Date.now()}`, title, text, by_name: myName.value, at: new Date().toISOString(), pinned: false }
			updateNotes((rows) => [note, ...rows])
			toast.success("Note added")
		}
		noteOpen.value = false
	}

	function togglePin(note) {
		updateNotes((rows) => rows.map((row) => (row.id === note.id ? { ...row, pinned: !row.pinned } : row)))
	}

	function deleteNote(note) {
		dialog.confirm({
			title: "Delete note?",
			message: `"${note.title}" will be deleted for your whole team.`,
			confirmLabel: "Delete",
			theme: "red",
			onConfirm: ({ close }) => {
				updateNotes((rows) => rows.filter((row) => row.id !== note.id))
				close()
				toast.success("Note deleted")
			},
		})
	}

	// ── Requirements ────────────────────────────────────────────────────────
	const requirementsOpen = ref(false)
	const requirementsCard = ref(null)
	function viewRequirements(message) {
		requirementsCard.value = message.card
		requirementsOpen.value = true
	}

	function viewLatestRequirements() {
		requirementsCard.value = deal.value?.requirementCard || null
		requirementsOpen.value = true
	}

	// ── The panel ───────────────────────────────────────────────────────────
	const openSections = ref({ deal: true, project: true, company: true, contact: true })
	function toggleSection(key) {
		openSections.value = { ...openSections.value, [key]: !openSections.value[key] }
	}

	const ownerChoices = computed(() => ownerOptions(team.value))
	const ownerName = computed(() => nameOf(deal.value?.owner) || "Assign")
	// Unassigned takes the owner off, so it's only there when the deal has one.
	const ownerMenu = computed(() =>
		ownerChoices.value
			.filter((o) => o.value !== "none" || deal.value?.owner)
			.map(withOwnerIcon)
			.map((o) => ({ label: o.label, icon: o.icon, selected: o.value === deal.value?.owner, onClick: () => setOwner(o.value) })),
	)
	const stageMenu = computed(() =>
		STAGE_OPTIONS.map((o) => ({ label: o.label, icon: stageDot(o.value), selected: o.value === deal.value?.stage, onClick: () => setStage(o.value) })),
	)

	// Declared last: the first run resets state defined above.
	watch(
		dealId,
		() => {
			tab.value = "activity"
			sideOpen.value = false
			conversation.resetDraft()
			noteOpen.value = false
			helpOpen.value = false
			stageMoveOpen.value = false
			resetUndo()
			// The last deal goes, so the next one shows as loading.
			data.value = null
			loading.value = true
			load()
		},
		{ immediate: true },
	)

	// Named as the file's row names them: the person signed in, not the sample deal's team.
	const signedIn = useMyContext()
	const logFileChange = (event) =>
		logActivity({ kind: "file", ...event.detail, by: signedIn.data?.full_name || myName.value })
	// The Attachments tab says when a file is added or deleted, for the Activity tab.
	window.addEventListener(FILES_CHANGED, logFileChange)
	onScopeDispose(() => window.removeEventListener(FILES_CHANGED, logFileChange))

	return {
		myContext: useMyContext(),
		requirementsOpen,
		requirementsCard,
		viewRequirements,
		viewLatestRequirements,
		deal,
		loading,
		closed,
		crumb: computed(() => deal.value?.title || (loading.value ? "" : loadFailed.value ? "Deal" : "Not found")),
		missingTitle: computed(() => (loadFailed.value ? "Couldn't load this deal" : "This deal isn't in your list")),
		missingActionLabel: computed(() => (loadFailed.value ? "Try again" : "All deals")),
		missingAction: () => (loadFailed.value ? retry() : context.router.push("/deals")),
		retrying,
		ownerName,
		hasOwner: computed(() => Boolean(deal.value?.owner)),
		ownerValue: computed(() => deal.value?.owner || "none"),
		ownerMenu,
		stageMenu,
		stageColor: computed(() => dealStageColor(deal.value?.stage)),
		stageOptions: STAGE_OPTIONS,
		ownerOptions: ownerChoices,
		probabilityOptions: asOptions(PROBABILITY),
		implementationOptions: asOptions(IMPLEMENTATIONS),
		setStage,
		setOwner,
		setProbability: (value) => value && change("probability", "probability", value, `Probability set to ${value}`),
		setExpectedClose: (value) => saveData({ expected_close: value || "" }),
		packOptions,
		setPacks,
		setImplementation: (value) => value && change("implementation", "implementation", value),
		// The CRM's owner note is the lead's; a deal has no CRM sync until issue 1.
		crmNote: "",
		canInviteCrmOwner: false,
		inviting: false,
		inviteCrmOwner: () => {},
		helpOpen,
		helpTypes: DEAL_HELP_TYPES,
		openHelp: () => (helpOpen.value = true),
		sendHelp,
		tab,
		tabs: TABS,
		openFollowUps,
		sideOpen,
		openSide: () => (sideOpen.value = true),
		closeSide: () => (sideOpen.value = false),
		companyLabel: computed(() => deal.value?.company?.name || ""),
		...conversation,
		// after the conversation, whose chat meeting invite these replace
		...followUps,
		activity: computed(() => toDealActivity(activityEntries.value, expandedGroups.value)),
		toggleGroup,
		noteOpen,
		noteEditing,
		noteTitle,
		noteDraft,
		savingNote: false,
		notes,
		openNote,
		openNoteCard,
		saveNote,
		closeNote: () => (noteOpen.value = false),
		openSections,
		toggleSection,
		companyRows: computed(() => deal.value?.companyRows || []),
		emailHref: computed(() => (deal.value?.contact?.email ? `mailto:${deal.value.contact.email}` : "")),
		emailTooltip: computed(() => `Email ${deal.value?.contact?.name || ""}`),
		copyLink: () => copyText(window.location.href, toast, "Link copied"),
		lostOpen,
		lostReasons: DEAL_LOST_REASONS,
		confirmLost,
		focusStage,
		dealData,
		lastSaved,
		saveData,
		undoData,
		stageMoveOpen,
		stageMove,
		confirmStageMove,
	}
}

// The deal in the shape the page's blocks read.
function toDeal(deal) {
	const industry = firstAndMore(deal.industries)
	const projectRows = [
		{ label: "Apps", value: deal.apps.join(", ") },
		{ label: "Budget", value: deal.budget },
	].filter((row) => row.value)
	const companyRows = [
		{ label: "Industry", value: industry.first, more: industry.more, rest: industry.rest },
		{ label: "Size", value: deal.size && `${deal.size} people` },
		{ label: "Location", value: [deal.city, deal.country].filter(Boolean).join(", ") },
	].filter((row) => row.value)
	return {
		id: deal.name,
		title: deal.company,
		stage: deal.stage,
		probability: deal.probability || "",
		expectedClose: deal.expected_close || "",
		implementation: deal.implementation || "",
		packs: deal.packs || [],
		frappeOwner: deal.frappe_owner?.name || "",
		source: deal.source,
		owner: deal.owner || "",
		projectRows,
		companyRows,
		requirementCard: deal.requirement_card,
		company: { name: deal.company },
		contact: deal.contact,
	}
}
