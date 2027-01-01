import { computed, markRaw, ref } from "vue"
import FrappeCloudIcon from "@app/studio_components/FrappeCloudIcon.vue"
import { STATE_OPTIONS } from "@app/utils/billing"
import { savedReason } from "@app/utils/dataFields"
import { formatMoney } from "@app/utils/money"

// A deal's Data tab: what the partner knows about the deal and the company. Every change stays on
// the page's deal until the Deal record lands (issue 1). `saveData` is what the server call replaces.

// What the partner proposes the deal runs on. The exact plan, provider and region come from the
// customer's real site or server once the deal is won.
export const NOT_ON_CLOUD = "Not on Frappe Cloud"
const SITE_PLAN = "Site plan"
const DEDICATED_SERVER = "Dedicated server"
const CLOUD_ICON = markRaw(FrappeCloudIcon)
export const HOSTING_OPTIONS = [
	{ label: SITE_PLAN, value: SITE_PLAN, icon: CLOUD_ICON },
	{ label: DEDICATED_SERVER, value: DEDICATED_SERVER, icon: CLOUD_ICON },
	{ label: NOT_ON_CLOUD, value: NOT_ON_CLOUD, icon: "lucide-cloud-off" },
]

// Which record the hosting runs on.
export const HOST_FIELDS = { [SITE_PLAN]: "site_url", [DEDICATED_SERVER]: "server_name" }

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
		lastSaved.value = canUndo ? { field, previous: before[field] || "" } : savedReason(patch)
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
