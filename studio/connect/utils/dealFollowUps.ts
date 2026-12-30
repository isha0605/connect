import { computed, ref } from "vue"
import { dialog, toast } from "frappe-ui"
import { isDealClosed, toDealFollowUps } from "@app/utils/partnerDeals"
import { FOLLOW_UP_MODES, emptyFollowUp, emptyMeeting, followUpValues, isoDay, meetingValues, toTime } from "@app/utils/partnerRecords"

// A deal's Follow-ups tab: log, schedule, mark done, reschedule, edit and delete. Every change
// stays on the page's deal until the Deal record lands (issue 1), which also sends the invites.

const MEETING_DIALOGS = {
	schedule: { title: "Schedule meeting", action: "Schedule", done: "Meeting scheduled" },
	reschedule: { title: "Reschedule meeting", action: "Reschedule", done: "Meeting rescheduled" },
	edit: { title: "Edit meeting", action: "Save", done: "Meeting saved" },
}

// frappe-ui's DateTimePicker reads "YYYY-MM-DD HH:mm:ss".
function pickerTime(value) {
	const date = new Date(toTime(value))
	return `${isoDay(date)} ${date.toTimeString().slice(0, 8)}`
}

const toMeetingForm = (row) => ({
	title: row.title || "",
	// A meeting that has passed can only move forward, so it starts from the usual next slot.
	startsAt: toTime(row.at) > Date.now() ? pickerTime(row.at) : emptyMeeting().startsAt,
	duration: String(row.duration_minutes),
	link: row.meeting_link || "",
	agenda: row.notes || "",
})

export function useDealFollowUps({ data, myName, contact }) {
	const update = (fn) => (data.value = { ...data.value, follow_ups: fn(data.value.follow_ups) })
	const patch = (id, values) => update((rows) => rows.map((row) => (row.id === id ? { ...row, ...values } : row)))
	const add = (values) =>
		update((rows) => [{ id: `local-${Date.now()}`, by_name: myName.value, logged_at: new Date().toISOString(), ...values }, ...rows])

	// ── Logged follow-ups ──
	const followUpOpen = ref(false)
	const followUpForm = ref(emptyFollowUp())
	const editedFollowUp = ref(null)

	function startFollowUp() {
		editedFollowUp.value = null
		followUpForm.value = emptyFollowUp(contact.value.name)
		followUpOpen.value = true
	}

	function editFollowUp(row) {
		editedFollowUp.value = row
		followUpForm.value = { date: isoDay(new Date(toTime(row.at))), mode: row.mode, spokeTo: row.spoke_to || "", notes: row.notes || "" }
		followUpOpen.value = true
	}

	const canSaveFollowUp = computed(() => Boolean(followUpForm.value.date))

	function saveFollowUp() {
		if (!canSaveFollowUp.value) return
		const { followed_up_on, ...values } = followUpValues(followUpForm.value)
		const edited = editedFollowUp.value
		if (edited) {
			// The same day keeps the time it was logged with.
			const sameDay = isoDay(new Date(toTime(edited.at))) === followUpForm.value.date
			patch(edited.id, { ...values, at: sameDay ? edited.at : followed_up_on })
		} else {
			add({ ...values, at: followed_up_on })
		}
		followUpOpen.value = false
		toast.success(edited ? "Follow-up saved" : "Follow-up added")
	}

	// ── Meetings: Reschedule changes the time, Edit changes the rest ──
	const meetingOpen = ref(false)
	const meetingForm = ref(emptyMeeting())
	const meetingMode = ref("schedule")
	const editedMeeting = ref("")

	function openMeeting(mode, row = null) {
		meetingMode.value = mode
		editedMeeting.value = row?.id || ""
		meetingForm.value = row ? toMeetingForm(row) : { ...emptyMeeting(), sendInvite: true }
		meetingOpen.value = true
	}

	// Only a new meeting asks. Later changes email the customer only if they were invited.
	const canInvite = computed(() => meetingMode.value === "schedule" && Boolean(contact.value.email))

	// Reschedule shows only the time, and Edit everything else.
	const canSaveMeeting = computed(() => {
		const { title, startsAt } = meetingForm.value
		const hasTitle = meetingMode.value === "reschedule" || Boolean(title.trim())
		const hasTime = meetingMode.value === "edit" || Boolean(startsAt)
		return hasTitle && hasTime
	})

	function saveMeeting() {
		if (!canSaveMeeting.value) return
		const { followed_up_on, duration_minutes, ...details } = meetingValues(meetingForm.value)
		const time = { at: followed_up_on, duration_minutes }
		if (meetingMode.value === "schedule") add({ ...details, ...time, send_invite: canInvite.value && meetingForm.value.sendInvite })
		else patch(editedMeeting.value, meetingMode.value === "reschedule" ? time : details)
		meetingOpen.value = false
		toast.success(MEETING_DIALOGS[meetingMode.value].done)
	}

	function setDone(row, done) {
		patch(row.id, { done })
		toast.success(done ? "Marked as done" : "Marked as not done")
	}

	function remove(row, title) {
		dialog.confirm({
			title: row.duration_minutes ? "Delete meeting?" : "Delete follow-up?",
			message: `"${title}" will be deleted for your whole team.`,
			confirmLabel: "Delete",
			theme: "red",
			onConfirm: ({ close }) => {
				update((rows) => rows.filter((other) => other.id !== row.id))
				close()
				toast.success(row.duration_minutes ? "Meeting deleted" : "Follow-up deleted")
			},
		})
	}

	function menuOf(row, title) {
		const isMeeting = Boolean(row.duration_minutes)
		return [
			row.done && { label: "Mark as not done", icon: "lucide-undo-2", onClick: () => setDone(row, false) },
			isMeeting && !row.done && { label: "Reschedule", icon: "lucide-calendar-sync", onClick: () => openMeeting("reschedule", row) },
			{ label: "Edit", icon: "lucide-pencil", onClick: () => (isMeeting ? openMeeting("edit", row) : editFollowUp(row)) },
			{ label: "Delete", icon: "lucide-trash-2", theme: "red", onClick: () => remove(row, title) },
		].filter(Boolean)
	}

	const followUps = computed(() => {
		const rows = data.value?.follow_ups || []
		const byId = new Map(rows.map((row) => [row.id, row]))
		return toDealFollowUps(rows, Boolean(data.value) && isDealClosed(data.value)).map((card) => ({ ...card, menu: menuOf(byId.get(card.id), card.title) }))
	})

	return {
		followUps,
		followUpOpen,
		followUpForm,
		followUpModes: FOLLOW_UP_MODES,
		followUpTitle: computed(() => (editedFollowUp.value ? "Edit follow-up" : "Log follow-up")),
		followUpAction: computed(() => (editedFollowUp.value ? "Save" : "Log")),
		canSaveFollowUp,
		startFollowUp,
		saveFollowUp,
		closeFollowUp: () => (followUpOpen.value = false),
		markDone: (id) => setDone({ id }, true),
		meetingOpen,
		meetingForm,
		meetingMode,
		meetingTitle: computed(() => MEETING_DIALOGS[meetingMode.value].title),
		meetingAction: computed(() => MEETING_DIALOGS[meetingMode.value].action),
		startMeeting: () => openMeeting("schedule"),
		canInvite,
		inviteLabel: computed(() => `Email an invite to ${contact.value.name || contact.value.email}`),
		canSaveMeeting,
		saveMeeting,
		closeMeeting: () => (meetingOpen.value = false),
	}
}
