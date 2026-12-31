// The fields and checks a record's Data tab shares between deals and customers.
import { currencySymbol } from "@app/utils/money"

export const companyFields = (stateOptions) => [
	{ key: "website", label: "Website", kind: "website", wide: true },
	stateOptions.length
		? { key: "state", label: "State", kind: "menu", options: stateOptions, placeholder: "Select a state" }
		: { key: "state", label: "State" },
	{ key: "annual_revenue", label: "Company annual revenue", kind: "money" },
	{ key: "company_description", label: "Company description", kind: "long", wide: true },
]

// "18000", "$18,000.50" and "₹15,00,000" are amounts. "2.4M" and "2,4" aren't: read as digits they
// would save as 2 and 24.
// The server keeps an amount in a column with 12 digits before the point.
const MAX_AMOUNT = 999999999999
const AMOUNT = /^[$₹]?\s*(\d+|\d{1,3}(,\d{2,3})*,\d{3})(\.\d{1,2})?$/
export function amountProblem(text, currency) {
	const amount = text.trim()
	const symbol = currencySymbol(currency)
	if (!amount) return ""
	// "₹25,000" on a dollar deal would save as $25,000.
	if (/^[$₹]/.test(amount) && !amount.startsWith(symbol)) return `Enter the amount in ${symbol}, such as ${symbol}18,000`
	if (!AMOUNT.test(amount)) return "Enter the full amount in digits, such as 18,000"
	return parseNumber(amount) > MAX_AMOUNT ? "Enter a smaller amount" : ""
}

// Keeps letters and symbols out of a number field as they are typed. Two things stay for the field's
// check to reject: pasted text, as "₹25,000" without its symbol would become $25,000, and the letters
// of a shortened amount (18k, 2.4M, 5L, 1cr), as "2.4M" without its letter would save as 2.
export function blockNonNumbers(event) {
	if (event.inputType === "insertText" && /[^\d.,kmblc]/i.test(event.data || "")) event.preventDefault()
}

// The number in a text that has passed its check, to two decimals, or "" when there is none.
export const parseNumber = (text) => Math.round(Number(text.replace(/[^\d.]/g, "")) * 100) / 100 || ""


const COUNT = /^(\d+|\d{1,3}(,\d{2,3})*,\d{3})$/
// The server keeps a count in a 32-bit column.
const MAX_COUNT = 2147483647
// "example.com", with or without "https://" and a path. It checks the format, not that the site exists.
const WEB_ADDRESS = /^(https?:\/\/)?([\p{L}\p{N}-]+\.)+\p{L}[\p{L}\p{N}-]+(:\d+)?([/?#]\S*)?$/iu
// One address: no lists, spaces or doubled dots, which the server refuses or keeps as typed.
const EMAIL = /^(?!.*\.\.)[^\s@,;<>()"]+@[^\s@,;<>()".]+(\.[^\s@,;<>()".]+)+$/
// The server strips anything that reads as a tag, without saying so.
const TAG = /<[a-z/!]/i

function countProblem(text) {
	if (!text) return ""
	if (!COUNT.test(text)) return "Enter a whole number, such as 40"
	return parseNumber(text) > MAX_COUNT ? "Enter a smaller number" : ""
}

function textProblem(kind, text) {
	if (TAG.test(text)) return "Text inside < > can't be saved. Use ( ) instead."
	const limit = kind === "long" ? 10000 : 140
	if (text.length > limit) return `Use ${limit.toLocaleString("en-US")} characters or fewer`
	if (!text) return ""
	if (kind === "website" && !WEB_ADDRESS.test(text)) return "Enter a full web address, such as example.com"
	if (kind === "email" && !EMAIL.test(text)) return "Enter one email address, such as name@example.com"
	if (kind === "server" && /\s/.test(text)) return "Enter the server name without spaces"
	return ""
}

// Why what was typed in a field can't be saved, or "".
export function fieldProblem({ kind, requiredMessage }, draft, currency) {
	const text = (draft || "").trim()
	if (requiredMessage && !text) return requiredMessage
	if (kind !== "money" && kind !== "count") return textProblem(kind, text)
	const problem = kind === "money" ? amountProblem(text, currency) : countProblem(text)
	// Zero is kept as an empty field.
	return problem || (text && !parseNumber(text) ? "Enter a number above 0, or leave it empty" : "")
}

// A first "Not on Frappe Cloud" saves with its reason. The reason field shows "Saved", without Undo:
// it can't go back to empty.
export const savedReason = (patch) =>
	Object.keys(patch).join() === "hosting,not_on_cloud_reason" && patch.not_on_cloud_reason
		? { field: "not_on_cloud_reason", previous: patch.not_on_cloud_reason, isFinal: true }
		: null

// Why a save or an Undo failed, from what the call threw. A dropped connection has no exc_type.
export function saveProblem(error, failed = "Couldn't save.") {
	if (error?.timedOut) return `${failed} The server didn't answer. Check your connection and try again.`
	const type = error?.exc_type
	if (!type) return `${failed} Check your connection and try again.`
	if (type === "PermissionError") return `${failed} Refresh the page to check you're still signed in and have access.`
	if (type === "DoesNotExistError") return `${failed} This record was removed or you can no longer open it.`
	const reason = /Validation|CharacterLength|InvalidEmail/.test(type) && error.messages?.[0]
	return reason ? `${failed} ${String(reason).replace(/<[^>]*>/g, "")}` : `${failed} Refresh the page and try again.`
}
