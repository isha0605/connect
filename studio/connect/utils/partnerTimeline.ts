// What the lead, customer and deal pages show alike: the Activity timeline and the Follow-ups
// cards, built from a record's own changes, follow-ups and notes.

import { capitalizeFirst } from "@app/utils/partnerLeads"
import { FOLLOW_UP_ICONS, isoDay, timeAgo, toTime } from "@app/utils/partnerRecords"

const DAY_MS = 24 * 60 * 60 * 1000
const startOfDay = (time) => new Date(time).setHours(0, 0, 0, 0)

export const FOLLOW_UP_VERBS = { Meeting: "logged a meeting", Call: "logged a call", Demo: "logged a demo", Email: "logged an email" }
const ACTIVITY_ICONS = { file: "lucide-paperclip", created: "lucide-sparkles", change: "lucide-pencil", note: "lucide-link", help: "lucide-life-buoy" }

// "Tomorrow, 11:00 am", or "Dec 19" for a follow-up logged with a day and no time.
export function whenLabel(value) {
	const dayOnly = String(value).length <= 10
	const date = new Date(dayOnly ? `${value}T00:00` : toTime(value))
	const midnight = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()
	const days = Math.round((midnight(date) - midnight(new Date())) / 86400000)
	const RELATIVE = { "-1": "Yesterday", 0: "Today", 1: "Tomorrow" }
	const day = RELATIVE[days] || date.toLocaleDateString("en-US", { month: "short", day: "numeric" })
	if (dayOnly) return day
	return `${day}, ${date.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" }).toLowerCase()}`
}

// "Tomorrow", "In 3 days", "2 days overdue", or "None": the deal's next follow-up.
export function nextFollowUpLabel(iso) {
	if (!iso) return { label: "None", overdue: false }
	const days = Math.round((startOfDay(toTime(iso)) - startOfDay(Date.now())) / DAY_MS)
	if (days < 0) return { label: `${-days} ${-days === 1 ? "day" : "days"} overdue`, overdue: true }
	if (days === 0) return { label: "Today", overdue: false }
	if (days === 1) return { label: "Tomorrow", overdue: false }
	return { label: `In ${days} days`, overdue: false }
}

// Only a scheduled meeting has a duration; every other follow-up is a log of what happened.
const isScheduled = (followUp) => Boolean(followUp.duration_minutes)

// A meeting stays open until someone marks it done or logs a follow-up after it.
export function isOpenMeeting(followUp, followUps) {
	if (!isScheduled(followUp) || followUp.done) return false
	return !followUps.some((row) => !isScheduled(row) && toTime(row.at) > toTime(followUp.at))
}

const followUpIcon = ({ mode }) => (mode === "Meeting" ? "lucide-video" : FOLLOW_UP_ICONS[mode])

// The follow-ups' own entries in the Activity.
export const followUpActivity = (followUps, isClosed) =>
	followUps.map((followUp) => ({
		id: `follow-up-${followUp.id}`,
		kind: "note",
		icon: followUpIcon(followUp),
		by: followUp.by_name || followUp.by,
		// A meeting's own time is still to come; the entry is for scheduling it.
		at: isScheduled(followUp) ? followUp.logged_at : followUp.at,
		text: followUpText(followUp),
		meeting: isScheduled(followUp) ? { title: `“${followUp.title}”`, ...meetingStatus(followUp, followUps, isClosed) } : null,
	}))

// A line for each note, read from the notes themselves: a new title shows, and a deleted note's
// line goes with it, as a follow-up's does.
export const noteActivity = (notes) =>
	notes.map((note) => ({
		id: `note-${note.id}`,
		kind: "note",
		icon: "lucide-file-text",
		by: note.by_name,
		at: note.at,
		text: "added a note ",
		linkedNote: note,
	}))

// Where a scheduled meeting stands: when it is, how overdue it is, or that it's done. One closed by
// a later follow-up, or by the deal being won or lost, only says when it was.
function meetingStatus(followUp, followUps, isClosed) {
	if (followUp.done) return { status: "Done", isOverdue: false }
	const next = nextFollowUpLabel(followUp.at)
	const isOverdue = !isClosed && isOpenMeeting(followUp, followUps) && next.overdue
	return { status: isOverdue ? next.label : whenLabel(followUp.at), isOverdue }
}

function followUpText(followUp) {
	if (isScheduled(followUp)) return "scheduled the meeting "
	const verb = FOLLOW_UP_VERBS[followUp.mode] || "logged a follow-up"
	return followUp.spoke_to ? `${verb} with ${followUp.spoke_to}` : verb
}

// The Follow-ups tab as Frappe CRM's call log, newest first: who did what and when, then a card.
export function toFollowUpCards(followUps, isClosed) {
	const rows = [...followUps].sort((a, b) => toTime(b.at) - toTime(a.at))
	return rows.map((followUp, index) => {
		const isUpcoming = isScheduled(followUp) && toTime(followUp.at) > Date.now()
		const isOpen = isOpenMeeting(followUp, followUps)
		const isOverdue = !isClosed && isOpen && nextFollowUpLabel(followUp.at).overdue
		const byName = followUp.by_name || followUp.by
		return {
			id: followUp.id,
			icon: followUpIcon(followUp),
			byName,
			verb: isScheduled(followUp) ? "scheduled a meeting" : FOLLOW_UP_VERBS[followUp.mode] || "logged a follow-up",
			ago: timeAgo(Math.min(toTime(followUp.logged_at || followUp.at), Date.now())),
			title: followUp.title || (followUp.spoke_to ? `${followUp.mode} with ${followUp.spoke_to}` : followUp.mode),
			notes: followUp.notes,
			// A logged follow-up has only a day: an earlier one is saved at midday, not when it happened.
			meta: [whenLabel(isScheduled(followUp) ? followUp.at : isoDay(new Date(toTime(followUp.at)))), followUp.duration_minutes && `${followUp.duration_minutes} min`, followUp.done && "Done"].filter(Boolean).join(" · "),
			metaColor: isOverdue ? "var(--ink-red-7)" : "var(--ink-gray-5)",
			canMarkDone: isOpen && !isUpcoming,
			canJoin: isUpcoming && !followUp.done && Boolean(followUp.meeting_link),
			link: followUp.meeting_link,
			isLast: index === rows.length - 1,
		}
	})
}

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
	const verb = entry.file ? `${entry.text.replace(entry.file.name, "").trim()} ` : entry.text
	return { verb, file: entry.file, meeting: entry.meeting, linkedNote: entry.linkedNote }
}

// Frappe CRM's timeline: one person's changes made within 10 minutes of each
// other fold into "Pragati made 3 changes over 5 minutes", and open into a line each. A
// stage change always keeps its own line: it is what people look for in a deal's history.
const SAME_SITTING = 10 * 60000

function foldedActivityRows(entries, expanded) {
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

// A stage change has a circle color for each stage it names.
export const toTimeline = (entries, expanded, colorOf) =>
	foldedActivityRows(entries, expanded).map((row) => ({ ...row, lines: row.lines.map((line) => withOldText(withStageColors(line, colorOf))) }))

const withStageColors = (line, colorOf) =>
	line.field === "stage" ? { ...line, fromColor: colorOf(line.from), toColor: colorOf(line.to) } : line

// A long text, such as a company's description, doesn't fit "from … to …": the line says what
// happened, and the text it replaced goes under it.
const LONG_TEXT = 60
const isLongText = (text) => text?.length > LONG_TEXT || text?.includes("\n")
function withOldText(line) {
	if (!line.field || !(isLongText(line.from) || isLongText(line.to))) return line
	const verb = line.from === "not set" ? "added " : line.to === "not set" ? "cleared " : "changed "
	const oldText = line.from === "not set" ? "" : line.from
	// A line opened from a folded group has no name before it.
	return { ...line, verb: line.by ? verb : capitalizeFirst(verb), isLongText: true, oldText }
}
