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

// Log a follow-up: the dialog's form, starting today with a call to `contact`.
export const TODAY = new Date().toISOString().slice(0, 10)
export const emptyFollowUp = (contact = "") => ({ date: TODAY, mode: "Call", spokeTo: contact, notes: "" })

export const toActivityEntries = (activity) => activity.map((entry) => ({ ...entry, at: toTime(entry.at) }))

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
	date: isoDay(new Date(Date.now() + 86400000)),
	time: "11:00",
	duration: "30",
	link: "",
	agenda: "",
})

export const meetingValues = (form) => ({
	mode: "Meeting",
	title: form.title.trim(),
	followed_up_on: `${form.date} ${form.time}:00`,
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
