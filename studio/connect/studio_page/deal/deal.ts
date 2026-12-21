// One deal, the same shape as a lead: tabs (Activity, Follow-ups, Notes) and a docked panel of
// facts on the right. Messages is copied from the lead but hidden until messaging returns.
// Reads a sample deal until the Deal record lands (issue 1): every change stays in the page.

import { computed, ref, watch } from "vue"
import { dialog, toast } from "frappe-ui"
import {
	DEAL_HELP_TYPES,
	DEAL_LOST_REASONS,
	DEAL_STAGES,
	IMPLEMENTATIONS,
	dealStageColor,
	stageDot,
	toDealFollowUps,
	firstAndMore,
	getDeal,
	isDealClosed,
} from "@app/utils/partnerDeals"
import { PROBABILITY, ownerOptions } from "@app/utils/partnerLeads"
import {
	FOLLOW_UP_MODES,
	activityRows,
	clockOrDate,
	copyText,
	emptyFollowUp,
	toActivityEntries,
	toTime,
	followUpValues,
} from "@app/utils/partnerRecords"
import { useConversation } from "@app/utils/partnerConversation"
import { startTracking } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"

// Messaging comes back in the next release; until then the deal has no Messages tab.
const SHOW_MESSAGES = false
const TABS = [
	{ value: "activity", label: "Activity", iconLeft: "lucide-sparkle" },
	{ value: "followups", label: "Follow-ups", iconLeft: "lucide-phone" },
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

	async function load() {
		// The route has no params on the first run, before the router resolves it.
		if (!dealId.value) return
		try {
			const result = await getDeal(dealId.value)
			data.value = result.deal
			team.value = result.team
			me.value = result.me
			openLinkedNote()
		} catch {
			data.value = null
		} finally {
			loading.value = false
		}
	}

	const deal = computed(() => (data.value ? toDeal(data.value) : null))
	const closed = computed(() => (deal.value ? isDealClosed(deal.value) : false))
	const nameOf = (user) => team.value.find((member) => member.user === user)?.full_name || user || ""
	const myName = computed(() => nameOf(me.value) || "You")

	// ── Changes ─────────────────────────────────────────────────────────────
	// Each change is kept on the sample deal and logged in its Activity, as the server will.
	function logActivity(entry) {
		const id = `local-${Date.now()}`
		data.value = { ...data.value, activity: [{ id, by: myName.value, at: new Date().toISOString(), ...entry }, ...data.value.activity] }
	}

	function change(field, label, value, done) {
		const from = data.value[field]
		if ((from || "") === (value || "")) return
		data.value = { ...data.value, [field]: value }
		logActivity({ kind: "change", field: label, from: from || "not set", to: value || "not set" })
		if (done) toast.success(done)
	}

	const lostOpen = ref(false)
	const lostReason = ref(DEAL_LOST_REASONS[0])
	const lostNote = ref("")

	function setStage(stage) {
		if (stage === deal.value.stage) return
		if (stage === "Lost") {
			lostReason.value = DEAL_LOST_REASONS[0]
			lostNote.value = ""
			lostOpen.value = true
			return
		}
		change("stage", "stage", stage, `Moved to ${stage}`)
	}

	function confirmLost() {
		data.value = { ...data.value, lost_reason: lostReason.value, lost_note: lostNote.value.trim() }
		change("stage", "stage", "Lost")
		lostOpen.value = false
		toast.success("Marked as lost")
	}

	function setOwner(user) {
		const next = user === "none" ? "" : user
		if (next === (deal.value.owner || "")) return
		data.value = { ...data.value, owner: next }
		logActivity({ kind: "change", field: "assigned to", from: nameOf(deal.value.owner) || "nobody", to: nameOf(next) || "nobody" })
		toast.success(next ? `Assigned to ${nameOf(next)}` : "Unassigned")
	}

	// ── Ask Frappe for help ─────────────────────────────────────────────────
	const helpOpen = ref(false)

	function sendHelp({ type }) {
		const to = deal.value.frappeOwner || "Frappe's sales team"
		logActivity({ kind: "help", text: `asked ${to} for help with ${type.toLowerCase()}` })
		helpOpen.value = false
		tab.value = "activity"
	}

	// ── Tabs ────────────────────────────────────────────────────────────────
	const tab = ref("activity")
	const sideOpen = ref(false)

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
	const followUpOpen = ref(false)
	const followUpForm = ref(emptyFollowUp())

	function startFollowUp() {
		followUpForm.value = emptyFollowUp(deal.value.company?.contact || "")
		followUpOpen.value = true
	}

	function saveFollowUp() {
		const form = followUpForm.value
		const followUp = {
			id: `local-${Date.now()}`,
			mode: form.mode,
			spoke_to: form.spokeTo,
			notes: form.notes.trim(),
			by_name: myName.value,
			at: followUpValues(form).followed_up_on,
			logged_at: new Date().toISOString(),
		}
		data.value = { ...data.value, follow_ups: [followUp, ...data.value.follow_ups] }
		followUpOpen.value = false
		toast.success("Follow-up added")
	}

	// The invite goes out from the deal's record once issue 1 lands; here it's kept as a follow-up.
	function saveMeeting() {
		const form = conversation.meetingForm.value
		const followUp = {
			id: `local-${Date.now()}`,
			mode: "Meeting",
			title: form.title.trim(),
			at: form.startsAt,
			duration_minutes: Number(form.duration),
			meeting_link: form.link.trim(),
			notes: form.agenda.trim(),
			by_name: myName.value,
			logged_at: new Date().toISOString(),
		}
		data.value = { ...data.value, follow_ups: [followUp, ...data.value.follow_ups] }
		conversation.meetingOpen.value = false
		toast.success("Meeting scheduled")
	}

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
	const openSections = ref({ deal: true, project: true, company: true })
	function toggleSection(key) {
		openSections.value = { ...openSections.value, [key]: !openSections.value[key] }
	}

	const companyRows = computed(() => {
		const company = deal.value?.company
		if (!company) return []
		return [
			{ label: "Name", value: company.name },
			{ label: "Contact", value: company.contact },
			{ label: "Email", value: company.email },
			{ label: "Phone", value: company.phone },
		].filter((row) => row.value)
	})

	const ownerChoices = computed(() => ownerOptions(team.value))
	const ownerName = computed(() => nameOf(deal.value?.owner) || "Assign")

	// Declared last: the first run resets state defined above.
	watch(
		dealId,
		() => {
			tab.value = "activity"
			sideOpen.value = false
			conversation.resetDraft()
			noteOpen.value = false
			helpOpen.value = false
			loading.value = true
			load()
		},
		{ immediate: true },
	)

	return {
		myContext: useMyContext(),
		requirementsOpen,
		requirementsCard,
		viewRequirements,
		viewLatestRequirements,
		deal,
		loading,
		closed,
		crumb: computed(() => deal.value?.title || (loading.value ? "" : "Not found")),
		ownerName,
		hasOwner: computed(() => Boolean(deal.value?.owner)),
		ownerValue: computed(() => deal.value?.owner || "none"),
		ownerMenu: computed(() => ownerChoices.value.map((o) => ({ label: o.label, onClick: () => setOwner(o.value) }))),
		stageMenu: STAGE_OPTIONS.map((o) => ({ label: o.label, icon: stageDot(o.value), onClick: () => setStage(o.value) })),
		stageColor: computed(() => dealStageColor(deal.value?.stage)),
		stageOptions: STAGE_OPTIONS,
		ownerOptions: ownerChoices,
		probabilityOptions: asOptions(PROBABILITY),
		implementationOptions: asOptions(IMPLEMENTATIONS),
		setStage,
		setOwner,
		setProbability: (value) => value && change("probability", "probability", value, `Probability set to ${value}`),
		setExpectedClose: (value) => change("expected_close", "expected close", value || ""),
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
		sideOpen,
		openSide: () => (sideOpen.value = true),
		closeSide: () => (sideOpen.value = false),
		companyLabel: computed(() => deal.value?.company?.name || ""),
		...conversation,
		saveMeeting,
		followUps: computed(() => toDealFollowUps(data.value?.follow_ups || [])),
		followUpOpen,
		followUpForm,
		followUpModes: FOLLOW_UP_MODES,
		startFollowUp,
		saveFollowUp,
		closeFollowUp: () => (followUpOpen.value = false),
		activity: computed(() => activityRows(toActivityEntries(data.value?.activity || []), expandedGroups.value)),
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
		companyRows,
		emailHref: computed(() => (deal.value?.company?.email ? `mailto:${deal.value.company.email}` : "")),
		emailTooltip: computed(() => `Email ${deal.value?.company?.contact || ""}`),
		copyLink: () => copyText(window.location.href, toast, "Link copied"),
		lostOpen,
		lostReason,
		lostNote,
		reasonOptions: asOptions(DEAL_LOST_REASONS),
		confirmLost,
		closeLost: () => (lostOpen.value = false),
	}
}

// The deal in the shape the page's blocks read.
function toDeal(deal) {
	const industry = firstAndMore(deal.industries)
	const projectRows = [
		{ label: "Apps", value: deal.apps.join(", ") },
		{ label: "Budget", value: deal.budget },
		{ label: "Timeline", value: deal.timeline },
		{ label: "Industry", value: industry.first, more: industry.more, all: industry.all },
		{ label: "Size", value: deal.size && `${deal.size} people` },
	].filter((row) => row.value)
	return {
		id: deal.name,
		title: deal.company,
		stage: deal.stage,
		lostReason: deal.lost_reason,
		lostNote: deal.lost_note,
		probability: deal.probability || "",
		expectedClose: deal.expected_close || "",
		implementation: deal.implementation || "",
		frappeOwner: deal.frappe_owner?.name || "",
		source: deal.source,
		owner: deal.owner || "",
		projectRows,
		requirementCard: deal.requirement_card,
		company: { name: deal.company, contact: deal.contact.name, email: deal.contact.email, phone: deal.contact.phone },
	}
}
