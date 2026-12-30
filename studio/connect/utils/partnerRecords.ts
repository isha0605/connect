// What a partner's lead and customer pages share: dates, follow-up and activity rows, notes,
// and the meeting invite form. The records themselves come from connect.api.leads and
// connect.api.partner_customers.

const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short" })
export const shortDate = (iso) => DAY.format(new Date(iso))

// Today's messages show the time, older ones the date, as Frappe CRM's lists do.
export function clockOrDate(time) {
	const date = new Date(time)
	return new Date().toDateString() === date.toDateString()
		? date.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" }).toLowerCase()
		: date.toLocaleDateString("en-US", { month: "short", day: "numeric" })
}

export function timeAgo(time) {
	const minutes = Math.round((Date.now() - time) / 60000)
	const format = new Intl.RelativeTimeFormat("en", { numeric: "auto" })
	if (minutes < 60) return format.format(-Math.max(minutes, 1), "minute")
	if (minutes < 60 * 24) return format.format(-Math.round(minutes / 60), "hour")
	if (minutes < 60 * 24 * 30) return format.format(-Math.round(minutes / 1440), "day")
	if (minutes < 60 * 24 * 365) return format.format(-Math.round(minutes / 43200), "month")
	return format.format(-Math.round(minutes / 525600), "year")
}

// Frappe sends "2026-10-30 20:16:18.138995"; Safari only parses it with a "T".
export const toTime = (value) => (value ? new Date(String(value).replace(" ", "T")).getTime() : 0)

export async function copyText(text, toast, done) {
	try {
		await navigator.clipboard.writeText(text)
		toast.success(done)
	} catch {
		toast.error("Couldn't copy. Select the text and copy it instead.")
	}
}

// ── The side panel's Company rows ───────────────────────────────────────────
// A long list as its first value and a "+2"; the rest, one per line, show on hover (MoreValues.vue).
export function firstAndMore(values) {
	const list = values || []
	return { first: list[0] || "", more: list.length > 1 ? `+${list.length - 1}` : "", rest: list.slice(1).join("\n") }
}

export function companyRows({ industries, size, country }) {
	const industry = firstAndMore(industries)
	return [
		{ label: "Industry", value: industry.first, more: industry.more, rest: industry.rest },
		{ label: "Size", value: size },
		{ label: "Location", value: country },
	].filter((row) => row.value)
}

// ── Follow-ups and activity ─────────────────────────────────────────────────
export const FOLLOW_UP_ICONS = { Call: "lucide-phone", Demo: "lucide-presentation", Email: "lucide-mail", Meeting: "lucide-users" }
export const FOLLOW_UP_MODES = Object.keys(FOLLOW_UP_ICONS).map((mode) => ({ label: mode, value: mode }))
const ACTIVITY_ICONS = { file: "lucide-paperclip", created: "lucide-sparkles", change: "lucide-pencil", note: "lucide-link", help: "lucide-life-buoy" }

// Consecutive changes by one person fold into one entry with "Show +N changes". A change that
// `standsAlone` never folds.
function groupActivity(entries, longestGap = Infinity, standsAlone = (entry) => false) {
	const groups = []
	for (const entry of entries) {
		const last = groups.at(-1)
		const isNear = last && (last.rest.at(-1) || last).at - entry.at <= longestGap
		const canFold = entry.kind === "change" && last?.kind === "change" && !standsAlone(entry) && !standsAlone(last)
		if (canFold && last.by === entry.by && isNear) last.rest.push(entry)
		else groups.push({ ...entry, rest: [] })
	}
	return groups
}

const describe = (entry) =>
	{
	if (entry.kind === "change") return { verb: "changed ", field: entry.field, from: entry.from, to: entry.to }
	// A file's name is its own link, so the line's words stop before it.
	const verb = entry.file ? entry.text.slice(0, -entry.file.name.length) : entry.text
	return { verb, file: entry.file, meeting: entry.meeting, linkedNote: entry.linkedNote }
}

// The timeline's rows; `expanded` holds the group ids whose folded changes are shown.
export function activityRows(entries, expanded) {
	const groups = groupActivity(entries)
	return groups.map((group, index) => {
		const isOpen = Boolean(expanded[group.id])
		const shown = [group, ...(isOpen ? group.rest : [])]
		const count = group.rest.length
		return {
			id: group.id,
			icon: ACTIVITY_ICONS[group.kind],
			isLast: index === groups.length - 1,
			lines: shown.map((entry) => ({ id: entry.id, by: entry.by, ago: timeAgo(entry.at), ...describe(entry) })),
			toggleLabel: count ? `${isOpen ? "Hide" : "Show"} +${count} ${count === 1 ? "change" : "changes"} from ${group.by}` : "",
		}
	})
}

// Frappe CRM's timeline, used on the deal page: one person's changes made within 10 minutes of each
// other fold into "Pragati made 3 changes over 5 minutes", and open into a line each. A
// stage change always keeps its own line: it is what people look for in a deal's history.
const SAME_SITTING = 10 * 60000

export function foldedActivityRows(entries, expanded) {
	const groups = groupActivity(entries, SAME_SITTING, (entry) => entry.field === "stage")
	return groups.map((group, index) => {
		const all = [group, ...group.rest]
		// The oldest change's id, which stays the same when a new change joins the group.
		const id = all.at(-1).id
		const isFolded = all.length > 1
		const isOpen = Boolean(expanded[id])
		const lines = all.map((entry) => ({ id: entry.id, by: entry.by, ago: timeAgo(entry.at), note: entry.note, ...describe(entry) }))
		return {
			id,
			// Field changes and a plain "created" have no icon: the page draws a small dot, as Frappe CRM does.
			icon: group.icon || (["change", "created"].includes(group.kind) ? "" : ACTIVITY_ICONS[group.kind]),
			isLast: index === groups.length - 1,
			summary: isFolded ? { by: group.by, count: `${all.length} changes`, over: spanLabel(group.at - all.at(-1).at), ago: timeAgo(group.at), isOpen } : null,
			lines: isFolded ? (isOpen ? lines.map((line) => ({ ...line, by: "", verb: "Changed " })) : []) : lines,
		}
	})
}

// " over 5 minutes", or nothing under a minute.
function spanLabel(milliseconds) {
	const minutes = Math.round(milliseconds / 60000)
	if (milliseconds < 60000) return ""
	if (minutes < 60) return ` over ${minutes} ${minutes === 1 ? "minute" : "minutes"}`
	const hours = Math.round(minutes / 60)
	return ` over ${hours} ${hours === 1 ? "hour" : "hours"}`
}

// Log a follow-up: the dialog's form, starting today with a call to `contact`.
export const TODAY = new Date().toISOString().slice(0, 10)
export const emptyFollowUp = (contact = "") => ({ date: TODAY, mode: "Call", spokeTo: contact, notes: "" })

// ── Saved records (connect.partner.doctype.partner_customer.customer_records) ──
// The same shapes as the sample ones above, so a lead's and a customer's tabs read them alike.
export const toActivityEntries = (activity) => activity.map((entry) => ({ ...entry, at: toTime(entry.at) }))

export const toNoteRows = (notes) =>
	notes.map((note) => ({ id: note.id, text: note.text, byName: note.by_name || note.by, time: clockOrDate(toTime(note.at)) }))

export const toFollowUpRows = (followUps) => followUps.map((followUp) => (followUp.meeting_link ? toInviteRow(followUp) : toLoggedRow(followUp)))

const toLoggedRow = (followUp) => ({
	id: followUp.id,
	notes: followUp.notes,
	icon: FOLLOW_UP_ICONS[followUp.mode],
	title: followUp.spoke_to ? `${followUp.mode} with ${followUp.spoke_to}` : followUp.mode,
	byName: followUp.by_name || followUp.by,
	dateLabel: shortDate(String(followUp.at).slice(0, 10)),
})

// A meeting invite, with Join while it's still to come.
function toInviteRow(followUp) {
	const startsAt = toTime(followUp.at)
	return {
		...toLoggedRow(followUp),
		icon: "lucide-video",
		title: followUp.title,
		isInvite: true,
		link: followUp.meeting_link,
		dateLabel: meetingTimeLabel(startsAt, followUp.duration_minutes),
		canJoin: startsAt > Date.now(),
	}
}

// "Thu, Nov 6, 3:00 PM · 30 min"
export function meetingTimeLabel(time, minutes) {
	if (!time) return ""
	const when = new Date(time).toLocaleString("en-US", { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })
	return minutes ? `${when} · ${minutes} min` : when
}

// Schedule a meeting: the dialog's form, starting tomorrow at 11. frappe-ui's DateTimePicker
// reads and writes "YYYY-MM-DD HH:mm:ss" in the site's time zone, as the server stores it.
export const MEETING_DURATIONS = [15, 30, 45, 60, 90].map((minutes) => ({ label: `${minutes} min`, value: String(minutes) }))

export const isoDay = (date) => {
	const pad = (n) => String(n).padStart(2, "0")
	return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

export const emptyMeeting = () => ({
	title: "Intro call",
	startsAt: `${isoDay(new Date(Date.now() + 86400000))} 11:00:00`,
	duration: "30",
	link: "",
	agenda: "",
})

export const meetingValues = (form) => ({
	mode: "Meeting",
	title: form.title.trim(),
	followed_up_on: form.startsAt,
	duration_minutes: Number(form.duration),
	meeting_link: form.link.trim(),
	notes: form.agenda.trim(),
})

// The Log a follow-up dialog's form as log_*_follow_up takes it: today's is now, an earlier one midday.
export function followUpValues(form) {
	const pad = (n) => String(n).padStart(2, "0")
	const now = new Date()
	const clock = `${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`
	return {
		followed_up_on: `${form.date} ${form.date === TODAY ? clock : "12:00:00"}`,
		mode: form.mode,
		spoke_to: form.spokeTo.trim(),
		notes: form.notes.trim(),
	}
}
