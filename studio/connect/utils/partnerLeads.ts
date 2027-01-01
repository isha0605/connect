import { toTime } from "@app/utils/partnerRecords"

// What the partner's Leads pages share. A lead is a customer's conversation with the partner
// (a Partner Lead) and every requirement they sent in it; connect.api.leads serves it.

// Frappe CRM's lead statuses. Won is a hired lead: only the customer hiring the partner sets it.
export const PRM_STAGES = ["New", "Contacted", "Qualified", "Won", "Unqualified", "Junk"]
export const CLOSED_STAGES = ["Won", "Unqualified", "Junk"]
export const PROBABILITY = ["Hot", "Warm", "Cold"]
export const LOST_REASONS = ["Lost to competitor", "No budget", "Not responding", "Chose another product", "Other"]

// A Partner Lead still saves the earlier stages (issue 1), so they're translated here until it
// saves these. CRM's Nurture has no earlier stage to save as, so it comes with them.
const STAGE_NAMES = {
	Open: "New",
	"Follow Up": "Contacted",
	Qualification: "Qualified",
	"Demo/Making": "Qualified",
	"Proposal/Quotation": "Qualified",
	Negotiation: "Qualified",
	"Ready to Close": "Qualified",
	Lost: "Unqualified",
}
const SAVED_STAGES = { New: "Open", Contacted: "Follow Up", Qualified: "Qualification", Unqualified: "Lost" }

export const stageName = (saved) => STAGE_NAMES[saved] || saved
export const savedStage = (stage) => SAVED_STAGES[stage] || stage
// Activity entries with their saved stages by the names the pages show. A move between two saved
// stages that share a name says nothing, so it's left out.
export const namedStages = (entries) =>
	entries
		.map((entry) => (entry.field === "stage" ? { ...entry, from: stageName(entry.from), to: stageName(entry.to) } : entry))
		.filter((entry) => entry.field !== "stage" || entry.from !== entry.to)

// A colored dot for the stage, in CRM's status colors.
const STAGE_COLORS = {
	New: "var(--surface-gray-6)",
	Contacted: "var(--surface-orange-6)",
	Qualified: "var(--surface-green-6)",
	Won: "var(--surface-green-6)",
	Unqualified: "var(--surface-red-6)",
	Junk: "var(--surface-purple-6)",
}
export const stageColor = (stage) => STAGE_COLORS[stageName(stage)] || "var(--surface-gray-6)"

export const isClosed = (lead) => CLOSED_STAGES.includes(lead.stage)
export const lastAt = (lead) => toTime(lead.last_message_at)

// The assignable team as Select options, with "Unassigned" first. With CRM sync on, someone
// without a CRM user is marked: they can't take a lead until they're on the CRM.
export const ownerOptions = (team) => [
	{ label: "Unassigned", value: "none" },
	...team.map((member) => ({ label: ownerLabel(member), value: member.user, isPast: member.is_past })),
]

// The team, then anyone who left it but still has one of these records: a list's filters offer both.
// Assigning offers only the team. A record here is { owner, owner_name }.
export function teamAndPastOwners(team, records) {
	const users = new Set(team.map((member) => member.user))
	const past = new Map()
	for (const { owner, owner_name } of records) {
		if (owner && !users.has(owner)) past.set(owner, { user: owner, full_name: owner_name, is_past: true })
	}
	return [...team, ...past.values()]
}

const ownerLabel = (member) => {
	const name = member.full_name || member.user
	return member.in_crm === false ? `${name} · Not in CRM` : name
}

// The lead's title is its newest requirement. With several, a badge beside it counts them all.
export const leadTitle = (lead) => capitalizeFirst(lead.project_name)
export const requirementBadge = (lead) => (lead.requirement_count > 1 ? String(lead.requirement_count) : "")

// The badge's tooltip: how many requirements this company has shared.
export const requirementTooltip = (lead) => `${lead.requirement_count} requirements shared`

export function capitalizeFirst(text) {
	const value = String(text || "")
	return value.charAt(0).toUpperCase() + value.slice(1)
}
