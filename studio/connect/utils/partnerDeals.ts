import { capitalizeFirst } from "@app/utils/partnerLeads"
import { dotIcon } from "@app/utils/listFilters"
import { FOLLOW_UP_ICONS, foldedActivityRows, timeAgo, toTime } from "@app/utils/partnerRecords"

// What the partner's Deals pages share. A deal is a lead the partner qualified, followed until
// it is won or lost. The Deal record isn't built yet (issue 1), so `listDeals` and `getDeal`
// answer from the sample deals below, and the deal page keeps every change to itself.

// Frappe CRM's deal statuses, in its order, with its colors.
export const DEAL_STAGES = [
	"Qualification", "Demo/Making", "Proposal/Quotation", "Negotiation", "Ready to Close", "Won", "Lost",
]
const STAGE_COLORS = {
	Qualification: "var(--surface-gray-6)",
	"Demo/Making": "var(--surface-orange-6)",
	"Proposal/Quotation": "var(--surface-blue-6)",
	Negotiation: "var(--surface-yellow-6)",
	"Ready to Close": "var(--surface-purple-6)",
	Won: "var(--surface-green-6)",
	Lost: "var(--surface-red-6)",
}
export const dealStageColor = (stage) => STAGE_COLORS[stage] || "var(--surface-gray-6)"
// The stage's colored dot, as a menu or select option icon. The outer span takes the icon's 16px box.
export const stageDot = (stage) => dotIcon(dealStageColor(stage))
// The deal's activity, with a circle color for each stage a stage change names.
export const toDealActivity = (entries, expanded) =>
	foldedActivityRows(entries, expanded).map((row) => ({ ...row, lines: row.lines.map(withStageColors).map(withOldText) }))
const withStageColors = (line) =>
	line.field === "stage" ? { ...line, fromColor: dealStageColor(line.from), toColor: dealStageColor(line.to) } : line
// A long text, such as the company's description, doesn't fit "from … to …": the line says what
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
export const isDealClosed = (deal) => ["Won", "Lost"].includes(deal.stage)

export const IMPLEMENTATIONS = ["Starter Pack", "Custom"]

// What partners read, and the value saved: the names of Frappe CRM's default CRM Lost Reasons, so
// they sync as they are. "Declined by partner" is Connect's own.
export const DEAL_LOST_REASONS = [
	{ label: "Price too high", value: "Pricing" },
	{ label: "Customer had no budget", value: "Budget constraints" },
	{ label: "Customer chose a competitor", value: "Competition" },
	{ label: "Missing features", value: "Missing features" },
	{ label: "Poor fit", value: "Poor fit" },
	{ label: "Sales process took too long", value: "Long sales cycle" },
	{ label: "Customer didn’t respond", value: "Unresponsive prospect" },
	{ label: "Contact wasn’t the decision-maker", value: "No decision-maker" },
	{ label: "We declined it", value: "Declined by partner" },
	{ label: "Other", value: "Other" },
]
// A reason a partner added in their own CRM has no label here, so it shows as it is.
export const lostReasonLabel = (reason) => DEAL_LOST_REASONS.find((option) => option.value === reason)?.label || reason || ""

// What a partner can ask Frappe for on a deal, as Frappe Cloud's PRM asks it.
export const DEAL_HELP_TYPES = ["Pre-sales demo", "Plan suggestion", "Proposal", "Closing the deal", "Other"]

// "Tomorrow", "In 3 days", "2 days overdue", or "None": the deal's next follow-up.
export function nextFollowUpLabel(iso) {
	if (!iso) return { label: "None", overdue: false }
	const days = Math.round((startOfDay(toTime(iso)) - startOfDay(Date.now())) / DAY_MS)
	if (days < 0) return { label: `${-days} ${-days === 1 ? "day" : "days"} overdue`, overdue: true }
	if (days === 0) return { label: "Today", overdue: false }
	if (days === 1) return { label: "Tomorrow", overdue: false }
	return { label: `In ${days} days`, overdue: false }
}

// "Chemical Manufacturing" and "+2", with the industries behind the +2, one per line, for its tooltip.
export function firstAndMore(values) {
	const list = values || []
	return { first: list[0] || "", more: list.length > 1 ? `+${list.length - 1}` : "", rest: list.slice(1).join("\n") }
}

export async function listDeals() {
	return { deals: SAMPLE_DEALS.map(toListRow), team: SAMPLE_TEAM, me: ME }
}

export async function getDeal(name) {
	const deal = SAMPLE_DEALS.find((row) => row.name === name)
	// The error Frappe sends for a missing record, which the page tells apart from a failed load.
	if (!deal) throw Object.assign(new Error("Deal not found"), { exc_type: "DoesNotExistError" })
	return { deal: structuredClone(deal), team: SAMPLE_TEAM, me: ME }
}

// Only a scheduled meeting has a duration; every other follow-up is a log of what happened.
const isScheduled = (followUp) => Boolean(followUp.duration_minutes)

// A meeting stays open until someone marks it done or logs a follow-up after it.
function isOpenMeeting(followUp, followUps) {
	if (!isScheduled(followUp) || followUp.done) return false
	return !followUps.some((row) => !isScheduled(row) && toTime(row.at) > toTime(followUp.at))
}

// The next scheduled follow-up: the soonest open meeting from today on, or else the latest open
// one that has passed (it's overdue). A won or lost deal has nothing overdue.
function nextFollowUp(deal) {
	const today = startOfDay(Date.now())
	const times = deal.follow_ups.filter((row) => isOpenMeeting(row, deal.follow_ups)).map((row) => toTime(row.at)).sort((a, b) => a - b)
	const next = times.find((time) => time >= today) || (isDealClosed(deal) ? 0 : times.at(-1))
	return next ? new Date(next).toISOString() : ""
}

const followUpIcon = ({ mode }) => (mode === "Meeting" ? "lucide-video" : FOLLOW_UP_ICONS[mode])
const FOLLOW_UP_VERBS = { Meeting: "logged a meeting", Call: "logged a call", Demo: "logged a demo", Email: "logged an email" }

// The follow-ups' own entries in the Activity, worded as the lead's are (customer_records.py).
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
export function toDealFollowUps(followUps, isClosed) {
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
			meta: [whenLabel(followUp.at), followUp.duration_minutes && `${followUp.duration_minutes} min`, followUp.done && "Done"].filter(Boolean).join(" · "),
			metaColor: isOverdue ? "var(--ink-red-7)" : "var(--ink-gray-5)",
			canMarkDone: isOpen && !isUpcoming,
			canJoin: isUpcoming && !followUp.done && Boolean(followUp.meeting_link),
			link: followUp.meeting_link,
			isLast: index === rows.length - 1,
		}
	})
}

// "Tomorrow, 11:00 am", or "Dec 19" for a follow-up logged with a day and no time.
function whenLabel(value) {
	const dayOnly = String(value).length <= 10
	const date = new Date(dayOnly ? `${value}T00:00` : toTime(value))
	const midnight = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()
	const days = Math.round((midnight(date) - midnight(new Date())) / 86400000)
	const RELATIVE = { "-1": "Yesterday", 0: "Today", 1: "Tomorrow" }
	const day = RELATIVE[days] || date.toLocaleDateString("en-US", { month: "short", day: "numeric" })
	if (dayOnly) return day
	return `${day}, ${date.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" }).toLowerCase()}`
}

const toListRow = (deal) => ({
	name: deal.name,
	company: deal.company,
	stage: deal.stage,
	probability: deal.probability,
	deal_value: deal.deal_value || 0,
	currency: deal.currency || "USD",
	expected_close: deal.expected_close,
	owner: deal.owner,
	owner_name: SAMPLE_TEAM.find((member) => member.user === deal.owner)?.full_name || "",
	frappe_owner: deal.frappe_owner?.name || "",
	next_follow_up: nextFollowUp(deal),
	modified: deal.modified,
})

// ── Sample deals, until the Deal record lands (issue 1) ───────────────────────
const DAY_MS = 24 * 60 * 60 * 1000
const startOfDay = (time) => new Date(time).setHours(0, 0, 0, 0)
const daysFromNow = (days, hour = 10, minute = 0) => {
	const date = new Date(Date.now() + days * DAY_MS)
	date.setHours(hour, minute, 0, 0)
	return date.toISOString()
}
const dayOnly = (days) => daysFromNow(days).slice(0, 10)

const ME = "pragati@northstar.example"
const SAMPLE_TEAM = [
	{ user: ME, full_name: "Pragati Kandoi", in_crm: true },
	{ user: "arjun@northstar.example", full_name: "Arjun Rao", in_crm: true },
	{ user: "meera@northstar.example", full_name: "Meera Iyer", in_crm: true },
]

const requirementCard = ({ toFix, today, apps, budget, timeline, industries, employees, description }) => ({
	apps,
	description,
	rows: [
		{ label: "To fix", text: capitalizeFirst(toFix) },
		{ label: "Today", text: capitalizeFirst(today) },
		{ label: "Apps", text: apps.join(", ") },
		{ label: "Budget", text: budget },
		{ label: "Timeline", text: timeline },
		{ label: "Industries", text: industries.join(", ") },
		{ label: "Employees", text: `${employees} employees` },
	],
})

const SAMPLE_DEALS = [
	{
		name: "DEAL-0001",
		company: "Northwind Chemicals",
		city: "Pune",
		country: "India",
		contact: { name: "Kavya Shah", email: "kavya@northwind.example", phone: "+91 98200 11223" },
		stage: "Proposal/Quotation",
		probability: "Hot",
		expected_close: dayOnly(24),
		currency: "USD",
		deal_value: 18000,
		users: 40,
		hosting: "Dedicated server",
		hosting_cost: 200,
		server_name: "f1-mumbai.frappe.cloud",
		cloud_email: "kavya@northwind.example",
		website: "northwind.example",
		state: "Maharashtra",
		annual_revenue: 2400000,
		company_description:
			"Northwind Chemicals makes specialty resins for paint and packaging companies, with two plants near Pune.",
		implementation: "Custom",
		frappe_owner: { name: "Rohan Mehta", user: "rohan@frappe.io" },
		source: "Connect",
		owner: ME,
		modified: daysFromNow(0, 9),
		apps: ["ERPNext", "Frappe HR"],
		budget: "$10,000 to $25,000",
		industries: ["Chemical Manufacturing", "Process Manufacturing", "Food and Beverages"],
		size: "51 to 200",
		requirement_card: requirementCard({
			toFix: "batch tracking and month-end closing",
			today: "Tally and spreadsheets",
			apps: ["ERPNext", "Frappe HR"],
			budget: "$10,000 to $25,000",
			timeline: "Live in 3 months",
			industries: ["Chemical Manufacturing", "Process Manufacturing", "Food and Beverages"],
			employees: "51 to 200",
			description:
				"We make specialty resins at two plants. Batches are tracked in spreadsheets, so recalls take days. We want stock, batches and accounts in one place before the next audit.",
		}),
		notes: [
			{ id: "n1", title: "Budget is approved", text: "Kavya confirmed the board approved the budget last week. Finance wants the proposal by Friday.", by_name: "Pragati Kandoi", at: daysFromNow(-1, 15), pinned: true },
			{ id: "n2", title: "Two plants, one company", text: "Both plants file under one GSTIN. They want separate warehouses but one set of books.", by_name: "Arjun Rao", at: daysFromNow(-3, 11), pinned: false },
			{ id: "n3", title: "Payroll later", text: "Frappe HR can wait for phase two. Keep it out of the first quote.", by_name: "Meera Iyer", at: daysFromNow(-6, 17), pinned: false },
		],
		follow_ups: [
			{ id: "f3", mode: "Meeting", title: "Proposal walkthrough", at: daysFromNow(1), duration_minutes: 45, meeting_link: "https://meet.google.com/abc-defg-hij", send_invite: true, notes: "Go through the quote with Kavya and their finance lead.", by_name: "Pragati Kandoi", logged_at: daysFromNow(-1, 10) },
			{ id: "f1", mode: "Call", spoke_to: "Kavya Shah", notes: "Walked through batch tracking. They want a demo with their own data.", by_name: "Pragati Kandoi", at: daysFromNow(-2, 12) },
			{ id: "f2", mode: "Demo", spoke_to: "Kavya Shah", notes: "", by_name: "Arjun Rao", at: daysFromNow(-8, 16) },
		],
		activity: [
			{ id: "a4", kind: "change", by: "Pragati Kandoi", field: "stage", from: "Demo/Making", to: "Proposal/Quotation", at: daysFromNow(-1, 16) },
			{ id: "a3", kind: "change", by: "Pragati Kandoi", field: "probability", from: "Warm", to: "Hot", at: daysFromNow(-1, 15, 56) },
			{ id: "a2", kind: "change", by: "Arjun Rao", field: "stage", from: "Qualification", to: "Demo/Making", at: daysFromNow(-8, 17) },
			{ id: "a1", kind: "created", icon: "lucide-zap", by: "Pragati Kandoi", text: "created this deal from a lead", at: daysFromNow(-12, 10) },
		],
	},
	{
		name: "DEAL-0002",
		company: "Bluebell Retail",
		city: "Bengaluru",
		country: "India",
		contact: { name: "Imran Qureshi", email: "imran@bluebell.example", phone: "" },
		stage: "Demo/Making",
		probability: "Warm",
		expected_close: "",
		currency: "USD",
		website: "bluebell.example",
		state: "Karnataka",
		implementation: "Starter Pack",
		packs: ["core"],
		frappe_owner: null,
		source: "Connect",
		owner: "arjun@northstar.example",
		modified: daysFromNow(-1, 14),
		apps: ["ERPNext"],
		budget: "Under $5,000",
		industries: ["Retail"],
		size: "11 to 50",
		requirement_card: requirementCard({
			toFix: "stock counts across three stores",
			today: "a point-of-sale app and spreadsheets",
			apps: ["ERPNext"],
			budget: "Under $5,000",
			timeline: "As soon as possible",
			industries: ["Retail"],
			employees: "11 to 50",
			description: "Three stores, one warehouse. We want to see stock in every store and reorder before we run out.",
		}),
		notes: [],
		follow_ups: [
			{ id: "g1", mode: "Meeting", title: "Store walkthrough demo", at: daysFromNow(-2, 15), duration_minutes: 30, meeting_link: "https://meet.google.com/klm-nopq-rst", send_invite: true, notes: "", by_name: "Arjun Rao", logged_at: daysFromNow(-4, 11) },
		],
		activity: [{ id: "b1", kind: "created", icon: "lucide-zap", by: "Arjun Rao", text: "created this deal from a lead", at: daysFromNow(-5, 10) }],
	},
	{
		name: "DEAL-0003",
		company: "Kestrel Logistics",
		country: "India",
		contact: { name: "Anita Desai", email: "anita@kestrel.example", phone: "+91 99000 44556" },
		stage: "Negotiation",
		probability: "Cold",
		expected_close: dayOnly(45),
		implementation: "Custom",
		frappe_owner: { name: "Sana Kapoor", user: "sana@frappe.io" },
		source: "Your own",
		owner: "",
		modified: daysFromNow(-4, 11),
		apps: [],
		budget: "",
		industries: [],
		size: "",
		requirement_card: null,
		notes: [],
		follow_ups: [],
		activity: [{ id: "c1", kind: "created", by: "Meera Iyer", text: "created this deal", at: daysFromNow(-20, 10) }],
	},
]
