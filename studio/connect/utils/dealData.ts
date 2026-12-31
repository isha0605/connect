import { computed, ref } from "vue"
import { STATE_OPTIONS } from "@app/utils/billing"
import { currencySymbol, formatMoney } from "@app/utils/money"

// A deal's Data tab: what the partner knows about the deal and the company. Every change stays on
// the page's deal until the Deal record lands (issue 1). `saveData` is what the server call replaces.

// What the partner proposes the deal runs on. The exact plan, provider and region come from the
// customer's real site or server once the deal is won.
export const NOT_ON_CLOUD = "Not on Frappe Cloud"
const SITE_PLAN = "Site plan"
const DEDICATED_SERVER = "Dedicated server"
export const HOSTING_OPTIONS = [SITE_PLAN, DEDICATED_SERVER, NOT_ON_CLOUD].map((value) => ({ label: value, value }))

// Which record the hosting runs on.
const HOST_FIELDS = { [SITE_PLAN]: "site_url", [DEDICATED_SERVER]: "server_name" }

// "Other" offers a text field.
export const OTHER_REASON = "Other"

// Why the hosting was proposed, for Frappe: asked in the stage dialog, not logged in the Activity.
export const HOSTING_REASONS = [
	"Price",
	"Needs more server resources",
	"Data must stay in their country",
	"Region close to their users",
	"Customer prefers a specific provider",
	OTHER_REASON,
].map((value) => ({ label: value, value }))

// Moving a deal to these stages asks for its value, hosting and expected close.
export const STAGES_WITH_HOSTING = ["Proposal/Quotation", "Ready to Close"]

// "18000", "$18,000.50" and "₹15,00,000" are amounts. "2.4M" and "2,4" aren't: read as digits they
// would save as 2 and 24.
const AMOUNT = /^[$₹]?\s*(\d+|\d{1,3}(,\d{2,3})*,\d{3})(\.\d{1,2})?$/
export function amountProblem(text, currency) {
	const amount = text.trim()
	const symbol = currencySymbol(currency)
	if (!amount) return ""
	// "₹25,000" on a dollar deal would save as $25,000.
	if (/^[$₹]/.test(amount) && !amount.startsWith(symbol)) return `Enter the amount in ${symbol}, such as ${symbol}18,000`
	return AMOUNT.test(amount) ? "" : "Enter the full amount in digits, such as 18,000"
}

// Keeps letters and symbols out of a number field as they are typed. Two things stay for the field's
// check to reject: pasted text, as "₹25,000" without its symbol would become $25,000, and the letters
// of a shortened amount (18k, 2.4M, 5L, 1cr), as "2.4M" without its letter would save as 2.
export function blockNonNumbers(event) {
	if (event.inputType === "insertText" && /[^\d.,kmblc]/i.test(event.data || "")) event.preventDefault()
}

// The number in a text that has passed its check, or "" when there is none.
export const parseNumber = (text) => Math.round(Number(text.replace(/[^\d.]/g, ""))) || ""

// What the Activity calls each field.
const FIELD_NAMES = {
	deal_value: "deal value",
	users: "expected users",
	hosting: "proposed hosting",
	hosting_cost: "hosting cost per month",
	not_on_cloud_reason: "reason for not using Frappe Cloud",
	site_url: "site URL",
	server_name: "server name",
	cloud_email: "customer's Frappe Cloud email",
	website: "website",
	state: "state",
	annual_revenue: "company annual revenue",
	company_description: "company description",
	expected_close: "expected close",
}
const MONEY_FIELDS = ["deal_value", "hosting_cost", "annual_revenue"]
// Picked from a menu or a calendar, so the old value can be picked again: no Undo.
const PICKED_FIELDS = ["hosting", "state", "expected_close"]

// "Jan 16, 2027", as the side panel shows it.
export const dateLabel = (day) => new Date(`${day}T00:00`).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })

export function useDealData({ data, logActivity }) {
	// The text field saved last, with what it held before: the only one that shows Undo.
	const lastSaved = ref(null)

	function shown(field, value) {
		if (!value) return ""
		if (MONEY_FIELDS.includes(field)) return formatMoney(value, data.value.currency)
		return field === "expected_close" ? dateLabel(value) : String(value)
	}

	// Saves the changed fields together and logs each in the Activity.
	async function saveData(patch) {
		const changed = Object.keys(patch).filter((field) => (data.value[field] || "") !== (patch[field] || ""))
		if (!changed.length) return
		const before = data.value
		data.value = { ...before, ...patch }
		// The reason was for the hosting it replaces.
		if (changed.includes("hosting")) Object.assign(data.value, { hosting_reason: "", hosting_reason_note: "" })
		for (const field of changed) {
			logActivity({
				kind: "change",
				field: FIELD_NAMES[field],
				from: shown(field, before[field]) || "not set",
				to: shown(field, patch[field]) || "not set",
			})
		}
		const [field] = changed
		const canUndo = changed.length === 1 && !PICKED_FIELDS.includes(field)
		lastSaved.value = canUndo ? { field, previous: before[field] || "" } : null
	}

	async function undoData() {
		if (!lastSaved.value) return
		const { field, previous } = lastSaved.value
		await saveData({ [field]: previous })
		lastSaved.value = null
	}

	const dealData = computed(() => {
		const deal = data.value || {}
		return {
			currency: deal.currency || "USD",
			stage: deal.stage || "",
			hosting: deal.hosting || "",
			hostingReason: deal.hosting_reason || "",
			hostingReasonNote: deal.hosting_reason_note || "",
			hostField: HOST_FIELDS[deal.hosting] || "",
			// India's states come from a list; every other country's are typed.
			stateOptions: deal.country === "India" ? STATE_OPTIONS : [],
			values: Object.fromEntries(Object.keys(FIELD_NAMES).map((field) => [field, deal[field] || ""])),
		}
	})

	return { dealData, lastSaved, saveData, undoData, resetUndo: () => (lastSaved.value = null) }
}
