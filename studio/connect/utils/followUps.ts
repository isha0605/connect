import { computed, ref } from "vue"
import { dialog, toast } from "frappe-ui"
import { toFollowUpCards } from "@app/utils/partnerTimeline"
import { FOLLOW_UP_MODES, MEETING_DURATIONS, emptyFollowUp, emptyMeeting, followUpValues, isoDay, meetingValues, toTime } from "@app/utils/partnerRecords"

// The Follow-ups tab of a lead, customer or deal: log, schedule, mark done, reschedule, edit and
// delete. `store` saves each change; it has add(values), update(id, values) and remove(id).

const MEETING_DIALOGS = {
	schedule: { title: "Schedule meeting", action: "Schedule", done: "Meeting scheduled" },
	reschedule: { title: "Reschedule meeting", action: "Reschedule", done: "Meeting rescheduled" },
	edit: { title: "Edit meeting", action: "Save", done: "Meeting saved" },
}

// frappe-ui's DatePicker reads "YYYY-MM-DD" and its TimePicker "HH:mm".
function pickerValues(value) {
	const date = new Date(toTime(value))
	return { date: isoDay(date), time: date.toTimeString().slice(0, 5) }
}

// The server emails an invited customer about a meeting only while it's still to come.
const isEmailed = (row) => Boolean(row?.send_invite) && toTime(row.at) > Date.now()

// A new time is always still to come, so rescheduling an invite always emails.
function warningFor(mode, row) {
	if (mode === "reschedule" && row?.send_invite) return "The customer will get an email with the new time"
	if (mode === "edit" && isEmailed(row)) return "The customer will get an email with your changes"
	return ""
}

// The server's own rules, said under the field before anything is sent.
function meetingErrors(mode, { date, time, link }) {
	const isPast = mode !== "edit" && date && time && new Date(`${date}T${time}`).getTime() <= Date.now()
	const isBadLink = mode !== "reschedule" && link.trim() && !/^https:\/\/[^\s/]+\S*$/.test(link.trim())
	return {
		time: isPast ? "Pick a time that's still to come" : "",
		link: isBadLink ? "Enter a link that starts with https://" : "",
	}
}

const toMeetingForm = (row) => ({
	// A meeting that has passed can only move forward, so it starts from the usual next slot.
	...(toTime(row.at) > Date.now() ? pickerValues(row.at) : pickerValues(`${emptyMeeting().date} ${emptyMeeting().time}`)),
	title: row.title || "",
	duration: String(row.duration_minutes),
	link: row.meeting_link || "",
	agenda: row.notes || "",
})

export function useFollowUps({ data, closed, contact, store }) {
	const saving = ref(false)

	// Says so when a change couldn't be saved, and leaves its dialog open.
	async function save(change, done) {
		if (saving.value) return false
		saving.value = true
		try {
			await change()
			toast.success(done)
			return true
		} catch (error) {
			toast.error(error?.messages?.[0] || "Couldn't save the change.")
			return false
		} finally {
			saving.value = false
		}
	}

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

	async function saveFollowUp() {
		if (!canSaveFollowUp.value) return
		const values = followUpValues(followUpForm.value)
		const edited = editedFollowUp.value
		// The same day keeps the time it was logged with.
		if (edited && isoDay(new Date(toTime(edited.at))) === followUpForm.value.date) delete values.followed_up_on
		const saved = edited
			? await save(() => store.update(edited.id, values), "Follow-up saved")
			: await save(() => store.add(values), "Follow-up added")
		if (saved) followUpOpen.value = false
	}

	// ── Meetings: Reschedule changes the time, Edit changes the rest ──
	const meetingOpen = ref(false)
	const meetingForm = ref(emptyMeeting())
	const meetingMode = ref("schedule")
	const editedRow = ref(null)
	const meetingWarning = ref("")
	// Errors show once Save has been tried, and go as each field is put right.
	const tried = ref(false)
	const errors = computed(() => (tried.value ? meetingErrors(meetingMode.value, meetingForm.value) : { time: "", link: "" }))

	function openMeeting(mode, row = null) {
		meetingMode.value = mode
		editedRow.value = row
		tried.value = false
		// Worked out on each opening: the meeting may have started since the last one.
		meetingWarning.value = warningFor(mode, row)
		meetingForm.value = row ? toMeetingForm(row) : { ...emptyMeeting(), sendInvite: true }
		meetingOpen.value = true
	}

	// Only a new meeting asks. Later changes email the customer only if they were invited.
	const canInvite = computed(() => meetingMode.value === "schedule" && Boolean(contact.value.email))
	const sendsInvite = () => canInvite.value && meetingForm.value.sendInvite

	// Reschedule shows only the time, and Edit everything else.
	const canSaveMeeting = computed(() => {
		const { title, date, time } = meetingForm.value
		const hasTitle = meetingMode.value === "reschedule" || Boolean(title.trim())
		const hasTime = meetingMode.value === "edit" || Boolean(date && time)
		return hasTitle && hasTime
	})

	// Reschedule sends the time, Edit everything else, and Schedule both.
	function meetingChange() {
		const { followed_up_on, duration_minutes, ...details } = meetingValues(meetingForm.value)
		const time = { followed_up_on, duration_minutes }
		if (meetingMode.value === "reschedule") return () => store.update(editedRow.value.id, time)
		if (meetingMode.value === "edit") return () => store.update(editedRow.value.id, details)
		return () => store.add({ ...details, ...time, send_invite: sendsInvite() ? 1 : 0 })
	}

	async function saveMeeting() {
		if (!canSaveMeeting.value) return
		tried.value = true
		if (errors.value.time || errors.value.link) return
		if (await save(meetingChange(), MEETING_DIALOGS[meetingMode.value].done)) meetingOpen.value = false
	}

	const setDone = (id, done) => save(() => store.update(id, { done: done ? 1 : 0 }), done ? "Marked as done" : "Marked as not done")

	function remove(row, title) {
		const kind = row.duration_minutes ? "Meeting" : "Follow-up"
		dialog.confirm({
			title: `Delete ${kind.toLowerCase()}?`,
			message: `"${title}" will be deleted for your whole team.${isEmailed(row) ? " The customer will get a cancellation email." : ""}`,
			confirmLabel: "Delete",
			theme: "red",
			size: "sm",
			onConfirm: async ({ close }) => {
				if (await save(() => store.remove(row.id), `${kind} deleted`)) close()
			},
		})
	}

	function menuOf(row, title) {
		const isMeeting = Boolean(row.duration_minutes)
		return [
			row.done && { label: "Mark as not done", icon: "lucide-undo-2", onClick: () => setDone(row.id, false) },
			isMeeting && !row.done && { label: "Reschedule", icon: "lucide-calendar-sync", onClick: () => openMeeting("reschedule", row) },
			{ label: "Edit", icon: "lucide-pencil", onClick: () => (isMeeting ? openMeeting("edit", row) : editFollowUp(row)) },
			{ label: "Delete", icon: "lucide-trash-2", theme: "red", onClick: () => remove(row, title) },
		].filter(Boolean)
	}

	const followUps = computed(() => {
		const rows = data.value?.follow_ups || []
		const byId = new Map(rows.map((row) => [row.id, row]))
		return toFollowUpCards(rows, closed.value).map((card) => ({ ...card, menu: menuOf(byId.get(card.id), card.title) }))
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
		markDone: (id) => setDone(id, true),
		meetingOpen,
		meetingForm,
		meetingMode,
		meetingTitle: computed(() => MEETING_DIALOGS[meetingMode.value].title),
		meetingAction: computed(() => MEETING_DIALOGS[meetingMode.value].action),
		startMeeting: () => openMeeting("schedule"),
		canInvite,
		meetingWarning,
		meetingTimeError: computed(() => errors.value.time),
		meetingLinkError: computed(() => errors.value.link),
		inviteLabel: computed(() => `Email an invite to ${contact.value.name || contact.value.email}`),
		canSaveMeeting,
		saveMeeting,
		closeMeeting: () => (meetingOpen.value = false),
		scheduling: saving,
		meetingDurations: MEETING_DURATIONS,
		// A meeting is still to come: earlier days are greyed out.
		meetingMinDate: isoDay(new Date()),
		joinMeeting: (link) => link && window.open(link, "_blank", "noopener"),
	}
}
