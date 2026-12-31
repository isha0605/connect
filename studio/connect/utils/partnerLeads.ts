// What the partner's Leads pages share. A lead is a customer's conversation with the partner
// (a Partner Lead) and every requirement they sent in it; connect.api.leads serves it.

import { toTime } from "@app/utils/partnerRecords"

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

// The lead's title is its newest requirement.
export const leadTitle = (lead) => capitalizeFirst(lead.project_name)

export function capitalizeFirst(text) {
	const value = String(text || "")
	return value.charAt(0).toUpperCase() + value.slice(1)
}

const FOLLOW_UP_COLORS = { overdue: "var(--ink-red-7)", none: "var(--ink-gray-5)", due: "var(--ink-gray-7)" }
const startOfDay = (time) => new Date(time).setHours(0, 0, 0, 0)

// The row fields of a next follow-up: "Tomorrow", "In 3 days", "2 days overdue" or "None".
export function followUpCell(value) {
	if (!value) return { hasFollowUp: false, followUpLabel: "None", followUpColor: FOLLOW_UP_COLORS.none }
	const days = Math.round((startOfDay(toTime(value)) - startOfDay(Date.now())) / 86400000)
	let label = days === 0 ? "Today" : days === 1 ? "Tomorrow" : `In ${days} days`
	if (days < 0) label = `${-days} ${days === -1 ? "day" : "days"} overdue`
	return { hasFollowUp: true, followUpLabel: label, followUpColor: FOLLOW_UP_COLORS[days < 0 ? "overdue" : "due"] }
}

// Times sort soonest first, so overdue ones lead; rows without one go last.
export const followUpTime = (value) => (value ? toTime(value) : Infinity)
