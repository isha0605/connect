// One lead, the same shape as a deal: tabs (Activity, Data, Follow-ups, Attachments, Notes) and a
// docked panel of facts on the right. A lead is the customer's whole conversation with the
// partner, with every requirement they sent in it. Messages, that thread, is hidden until
// messaging returns. Notes and follow-ups are the team's own about
// the customer (only the partner's team sees them); Activity is this lead's history.

import { computed, markRaw, onScopeDispose, nextTick, ref, watch } from "vue"
import DetailsIcon from "@app/studio_components/DetailsIcon.vue"
import { FILES_CHANGED } from "@app/utils/recordAttachments"
import { toast } from "frappe-ui"
import { LOST_REASONS, PRM_STAGES, PROBABILITY, isClosed, leadTitle, ownerOptions, savedStage, stageColor, stageName, namedStages } from "@app/utils/partnerLeads"
import {
	companyRows,
	copyText,
	firstAndMore,
	toActivityEntries,
} from "@app/utils/partnerRecords"
import { revealLatestMessage, useConversation } from "@app/utils/partnerConversation"
import { useFollowUps } from "@app/utils/followUps"
import { useTeamNotes } from "@app/utils/teamNotes"
import { followUpActivity, noteActivity, toTimeline } from "@app/utils/partnerTimeline"
import { recordStores } from "@app/utils/recordStores"
import { useRecordData } from "@app/utils/recordData"
import { saveProblem } from "@app/utils/dataFields"
import { IMPLEMENTATIONS, convertLead, dealForLead, dealFromLead } from "@app/utils/partnerDeals"
import { useSidePanel } from "@app/utils/sidePanel"
import { startTracking } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"
import { dotIcon, withOwnerIcon } from "@app/utils/listFilters"

// Messaging comes back in the next release; until then a lead has no Messages tab, as on a deal.
const SHOW_MESSAGES = false
const TABS = [
	{ value: "activity", label: "Activity", iconLeft: "lucide-sparkle" },
	{ value: "data", label: "Data", iconLeft: markRaw(DetailsIcon) },
	{ value: "followups", label: "Follow-ups", iconLeft: "lucide-phone" },
	{ value: "attachments", label: "Attachments", iconLeft: "lucide-paperclip" },
	{ value: "notes", label: "Notes", iconLeft: "lucide-file-text" },
	...(SHOW_MESSAGES ? [{ value: "messages", label: "Messages", iconLeft: "lucide-message-square" }] : []),
]
const STAGE_OPTIONS = PRM_STAGES.filter((stage) => stage !== "Won").map((stage) => ({ label: stage, value: stage }))
const PROBABILITY_OPTIONS = PROBABILITY.map((p) => ({ label: p, value: p }))
const SCOPE_OPTIONS = IMPLEMENTATIONS.map((scope) => ({ label: scope, value: scope }))
const REASON_OPTIONS = LOST_REASONS.map((r) => ({ label: r, value: r }))

export default function setup(context) {
	startTracking(context)
	const { call } = context

	const leadId = computed(() => context.router.currentRoute.value.params.lead_id)
	const data = ref(null)
	const team = ref([])
	const me = ref("")
	const canInvite = ref(false)
	const loading = ref(true)
	const loadFailed = ref(false)
	const retrying = ref(false)

	async function load() {
		// The route has no params on the first run, before the router resolves it.
		if (!leadId.value) return
		try {
			const result = await call("connect.api.leads.get_lead", { name: leadId.value })
			data.value = result.lead
			team.value = result.team
			me.value = result.me
			canInvite.value = result.can_invite
			loadFailed.value = false
		} catch (error) {
			data.value = null
			// A lead that's gone, or another team's, isn't a failed load: trying again won't help.
			loadFailed.value = !["DoesNotExistError", "PermissionError"].includes(error?.exc_type)
		} finally {
			loading.value = false
		}
	}

	async function retry() {
		retrying.value = true
		await load()
		retrying.value = false
	}

	const lead = computed(() => (data.value ? toLead(data.value) : null))

	// ── Convert to deal ─────────────────────────────────────────────────────
	const dealId = ref("")
	watch(leadId, (name) => (dealId.value = dealForLead(name)), { immediate: true })
	const converted = computed(() => Boolean(dealId.value))

	// Until the server converts, the deal is a sample one made from what this page holds.
	async function convert() {
		const deal = {
			...dealFromLead(data.value, leadData.value.values),
			team: team.value,
			me: me.value,
			activity: namedStages((data.value.activity || []).map(withMoney)),
		}
		dealId.value = convertLead(leadId.value, {
			by: nameOf(me.value) || "You",
			// A plain copy: the page's own data is reactive, which can't be cloned.
			deal: JSON.parse(JSON.stringify(deal)),
		})
		toast.success("Converted to deal")
		// A converted lead has the Activity tab alone.
		tab.value = "activity"
		await context.router.push(`/deals/${dealId.value}`)
	}
	const closed = computed(() => (lead.value ? isClosed(lead.value) : false))
	const nameOf = (user) => team.value.find((member) => member.user === user)?.full_name || user || ""

	// ── Stage, owner, probability ───────────────────────────────────────────
	// Lost always asks why. Moving a closed lead back to an open stage reopens it.
	const lostOpen = ref(false)

	// The server records the change in the lead's Activity, so the lead is read again after.
	// `done` is the toast that confirms it.
	async function save(values, done = "") {
		try {
			await call("connect.api.leads.update_lead", { name: leadId.value, ...values })
			await load()
			if (done) toast.success(done)
			return true
		} catch (error) {
			toast.error(error?.messages?.[0] || "Couldn't save the change.")
			return false
		}
	}

	function setStage(stage) {
		if (stage === lead.value.stage) return
		if (stage === "Unqualified") {
			lostOpen.value = true
			return
		}
		save({ stage: savedStage(stage) }, `Moved to ${stage}`)
	}

	// The dialog opens from a menu item that is gone by the time it closes, so focus would be lost.
	const focusStage = () => document.querySelector('[data-component-id="le-stage-dot"]')?.closest("button")?.focus()

	async function confirmLost({ reason }) {
		if (await save({ stage: "Lost", lost_reason: reason })) {
			lostOpen.value = false
			toast.success("Marked as unqualified")
		}
	}

	// With CRM sync on, a lead's CRM Lead goes to the same person, so they need a user there.
	function setOwner(user) {
		const next = user === "none" ? "" : user
		if (next === (lead.value.owner || "")) return
		const member = team.value.find((m) => m.user === next)
		if (member?.in_crm === false) {
			toast.error(`${nameOf(next)} isn't on your CRM. Create their account there, then match them in Settings → Users.`)
			return
		}
		save({ owner: next }, next ? `Assigned to ${nameOf(next)}` : "Unassigned")
	}

	function setProbability(probability) {
		if (!probability || probability === lead.value.probability) return
		save({ probability }, `Probability set to ${probability}`)
	}

	// ── The CRM's owner ─────────────────────────────────────────────────────
	// The lead's CRM Lead has one owner. Say when the two sides can't agree on who it is.
	const crmNote = computed(() => {
		const current = data.value
		if (!current) return ""
		// Why the last stage change didn't reach the CRM: the partner fixes it in Settings → CRM.
		if (current.crm_stage_note) return current.crm_stage_note
		if (current.crm_owner) {
			const why = current.crm_owner_on_team ? "who can't take leads on Connect" : "who isn't on your Connect team"
			return `Assigned in your CRM to ${current.crm_owner}, ${why}.`
		}
		const owner = team.value.find((member) => member.user === current.owner)
		if (owner?.in_crm === false) {
			return `${nameOf(owner.user)} isn't on your CRM, so its Lead there stays with whoever has it. Create their account there, then match them in Settings → Users.`
		}
		return ""
	})
	// A CRM user can be named without an email (Administrator); only an email can be invited.
	const canInviteCrmOwner = computed(
		() => canInvite.value && Boolean(data.value?.crm_owner?.includes("@")) && !data.value.crm_owner_on_team,
	)
	const inviting = ref(false)

	// Brings the CRM's owner onto the team as Sales, then gives them the lead here too.
	async function inviteCrmOwner() {
		const email = data.value.crm_owner
		inviting.value = true
		try {
			await call("connect.api.account.add_team_member", { email, access_level: "Sales" })
			if (await save({ owner: email })) toast.success(`Invited ${email} to your team`)
		} catch (error) {
			toast.error(error?.messages?.[0] || "Couldn't invite them.")
		} finally {
			inviting.value = false
		}
	}

	// ── Tabs ────────────────────────────────────────────────────────────────
	const tab = ref("activity")
	// Opening Messages eases down to the newest message.
	watch([tab, loading], ([current, busy]) => {
		if (current === "messages" && !busy) revealLatestMessage("le-msg")
	})
	const { sideOpen, openSide, closeSide } = useSidePanel({
		panel: "le-aside",
		openButton: "le-details-btn",
		closeButton: "le-aside-close",
		page: "le-timeline",
	})

	// ── Messages ────────────────────────────────────────────────────────────
	const conversation = useConversation({
		call,
		toast,
		record: data,
		reload: load,
		me,
		socket: context.socket,
	})

	// ── Follow-ups, notes and activity: the same tabs as a deal's ───────────
	const stores = recordStores({ call, page: "lead", name: leadId, reload: () => refresh() })
	const followUps = useFollowUps({
		data: data,
		closed,
		// An invite is posted in the customer's chat, so it takes an open chat and an email.
		contact: computed(() => ({
			name: lead.value?.company?.contact,
			email: data.value?.thread && !data.value.thread_closed ? lead.value?.company?.email : "",
		})),
		store: stores.followUps,
	})
	const teamNotes = useTeamNotes({ data: data, store: stores.notes })
	// A copied note link opens that note, once its record has loaded.
	watch(
		() => data.value?.name,
		() => {
			const note = context.router.currentRoute.value.query.note
			if (converted.value && note) context.router.replace(dealLink({ note }))
			else teamNotes.openLinkedNote(note)
		},
	)

	// A converted lead's follow-ups and notes are worked on its deal.
	const dealLink = (query) => ({ path: `/deals/${dealId.value}`, query })
	function openNoteCard(note) {
		if (converted.value) context.router.push(dealLink({ note: note.id }))
		else teamNotes.openNoteCard(note)
	}

	const expandedGroups = ref({})
	function toggleGroup(id) {
		expandedGroups.value = { ...expandedGroups.value, [id]: !expandedGroups.value[id] }
	}

	// From a meeting in the Activity. Its line goes away with the tab, so focus moves to the new tab.
	async function openFollowUps() {
		if (converted.value) return context.router.push(dealLink({ tab: "followups" }))
		tab.value = "followups"
		await nextTick()
		document.querySelector('[role="tab"][aria-selected="true"]')?.focus()
	}

	const { recordData: leadData, lastSaved, saveData, undoData, withMoney } = useRecordData({
		call,
		record: data,
		name: leadId,
		refresh: () => refresh(),
		method: "connect.api.leads.update_lead",
	})

	// Scope and packs save in the Data tab's queue: two saves at once on a record deadlock.
	async function setScope(scope) {
		if (!scope || scope === leadData.value.values.project_scope) return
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
			...(data.value?.activity || []).map(withMoney),
			...followUpActivity(data.value?.follow_ups || [], closed.value),
			...noteActivity(data.value?.notes || []),
		]).sort((a, b) => b.at - a.at)
		return toTimeline(namedStages(entries), expandedGroups.value, stageColor)
	})

	// A brief's Requirements button: the card's own version, read only, as the customer sees it.
	const requirementsOpen = ref(false)
	const requirementsCard = ref(null)
	function viewRequirements(message) {
		requirementsCard.value = message.card
		requirementsOpen.value = true
	}

	function viewLatestRequirements() {
		requirementsCard.value = lead.value?.requirementCard || null
		requirementsOpen.value = true
	}

	// ── The panel ───────────────────────────────────────────────────────────
	const openSections = ref({ lead: true, project: true, company: true, contact: true })
	function toggleSection(key) {
		openSections.value = { ...openSections.value, [key]: !openSections.value[key] }
	}

	const ownerChoices = computed(() => ownerOptions(team.value))

	// Declared last: the first run resets state defined above.
	watch(
		leadId,
		() => {
			tab.value = "activity"
			sideOpen.value = false
			conversation.resetDraft()
			teamNotes.closeNote()
			// A dialog left open would save to the record now on screen.
			followUps.closeFollowUp()
			followUps.closeMeeting()
			// The last lead goes, so the next one shows as loading.
			data.value = null
			loading.value = true
			load()
		},
		{ immediate: true },
	)

	// The Attachments tab says when a file is added or deleted, for the Activity tab.
	// A failed read leaves the page as it is: the file change itself went through.
	async function refresh() {
		const name = leadId.value
		const result = await call("connect.api.leads.get_lead", { name }).catch(() => null)
		if (result && name === leadId.value) data.value = result.lead
	}
	window.addEventListener(FILES_CHANGED, refresh)
	onScopeDispose(() => window.removeEventListener(FILES_CHANGED, refresh))

	return {
		myContext: useMyContext(),
		requirementsOpen,
		requirementsCard,
		viewRequirements,
		viewLatestRequirements,
		lead,
		loading,
		closed,
		converted,
		convert,
		// A hired lead is already a customer.
		canConvert: computed(() => !converted.value && lead.value?.stage !== "Won"),
		viewDeal: () => context.router.push(`/deals/${dealId.value}`),
		crumb: computed(() => lead.value?.title || (loading.value ? "" : loadFailed.value ? "Lead" : "Not found")),
		missingTitle: computed(() => (loadFailed.value ? "Couldn't load this lead" : "This lead isn't in your list")),
		missingActionLabel: computed(() => (loadFailed.value ? "Try again" : "All leads")),
		missingAction: () => (loadFailed.value ? retry() : context.router.push("/leads")),
		retrying,
		ownerName: computed(() => nameOf(lead.value?.owner) || "Assign"),
		hasOwner: computed(() => Boolean(lead.value?.owner)),
		ownerValue: computed(() => lead.value?.owner || "none"),
		// Unassigned takes the owner off, so it's only there when the lead has one.
		ownerMenu: computed(() =>
			ownerChoices.value
				.filter((o) => o.value !== "none" || lead.value?.owner)
				.map(withOwnerIcon)
				.map((o) => ({ label: o.label, icon: o.icon, selected: o.value === lead.value?.owner, onClick: () => setOwner(o.value) })),
		),
		stageMenu: computed(() =>
			STAGE_OPTIONS.map((o) => ({ label: o.label, icon: dotIcon(stageColor(o.value)), selected: o.value === lead.value?.stage, onClick: () => setStage(o.value) })),
		),
		stageColor: computed(() => stageColor(lead.value?.stage)),
		stageOptions: STAGE_OPTIONS,
		ownerOptions: ownerChoices,
		probabilityOptions: PROBABILITY_OPTIONS,
		scopeOptions: SCOPE_OPTIONS,
		setScope,
		setPacks,
		setStage,
		setOwner,
		setProbability,
		crmNote,
		canInviteCrmOwner: computed(() => !converted.value && canInviteCrmOwner.value),
		inviting,
		inviteCrmOwner,
		tab,
		// A converted lead is history: the work goes on in the deal.
		tabs: computed(() => (converted.value ? TABS.slice(0, 1) : TABS)),
		leadData,
		lastSaved,
		saveData,
		undoData,
		sideOpen,
		openSide,
		closeSide,
		companyLabel: computed(() => lead.value?.company?.name || data.value?.company || ""),
		...conversation,
		// after the conversation, whose message box schedules with the same dialog
		...followUps,
		activity,
		toggleGroup,
		openFollowUps,
		...teamNotes,
		openNoteCard,
		openSections,
		toggleSection,
		companyRows: computed(() => (lead.value ? companyRows(lead.value.companyFacts) : [])),
		emailHref: computed(() => (lead.value?.company?.email ? `mailto:${lead.value.company.email}` : "")),
		emailTooltip: computed(() => `Email ${lead.value?.company?.contact || ""}`),
		copyLink: () => copyText(window.location.href, toast, "Link copied"),
		lostOpen,
		lostReasons: REASON_OPTIONS,
		confirmLost,
		focusStage,
	}
}

// The server's lead in the shape the page's blocks read.
function toLead(lead) {
	return {
		id: lead.name,
		title: leadTitle(lead),
		project: lead.project_name,
		// A list of apps shows its first with "+N", like Industry.
		projectRows: lead.project_rows.map(([label, value]) => {
			const { first, more, rest } = firstAndMore([value].flat())
			return { label, value: first, more, rest }
		}),
		companyFacts: lead.company_facts,
		requirementCard: lead.requirement_card,
		stage: stageName(lead.stage),
		// The customer's own reasons when their decline lost the lead, else the lead's lost reason.
		lostReason: lead.declined_reason || lead.lost_reason,
		lostNote: lead.declined_note,
		probability: lead.probability || "",
		scope: lead.details.project_scope || "",
		owner: lead.owner || "",
		requirements: lead.requirements.map((requirement) => ({
			id: requirement.name,
			label: requirement.project_name,
			value: requirement.status_label,
		})),
		company: { name: lead.company, contact: lead.contact.name, email: lead.contact.email, phone: lead.contact.phone },
	}
}
