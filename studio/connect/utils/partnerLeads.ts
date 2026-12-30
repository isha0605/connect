import { toTime } from "@app/utils/partnerRecords"

// What the partner's Leads pages share. A lead is a customer's conversation with the partner
// (a Partner Lead) and every requirement they sent in it; connect.api.leads serves it.

// The PRM portal's stages. Won comes from the customer hiring the partner, never by hand.
export const PRM_STAGES = [
	"Open", "Qualification", "Demo/Making", "Proposal/Quotation", "Follow Up",
	"Negotiation", "Ready to Close", "Won", "Lost", "Junk",
]
export const CLOSED_STAGES = ["Won", "Lost", "Junk"]
export const PROBABILITY = ["Hot", "Warm", "Cold"]
export const LOST_REASONS = ["Lost to competitor", "No budget", "Not responding", "Chose another product", "Other"]

// A coloured dot for the stage, as CRM shows status; colour only where the lead is finished.
const STAGE_COLORS = { Won: "var(--surface-green-7)", Lost: "var(--surface-red-6)", Junk: "var(--surface-gray-5)" }
export const stageColor = (stage) => STAGE_COLORS[stage] || "var(--surface-blue-7)"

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
