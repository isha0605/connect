// Money as the pages show it. A guest or a partner sees each amount in the currency it comes in. A
// customer sees a quote in their own currency only, and an hourly rate in their currency first with
// the partner's own figure beside it.

// A partner with no country yet has no currency.
export const DEFAULT_CURRENCY = "INR"

// Rupees group as 1,00,000; dollars as 100,000.
const LOCALES = { INR: "en-IN", USD: "en-US" }

// The company rate Frappe Cloud uses (USD_TO_INR in connect/partner/press_integration.py), for the
// sample pages written in rupees and for the rough amounts beside a rate.
const INR_PER_USD = 83

function localeOf(currency) {
	return LOCALES[currency] || LOCALES[DEFAULT_CURRENCY]
}

// "₹" or "$", for a field's label.
export function currencySymbol(currency = DEFAULT_CURRENCY) {
	const parts = new Intl.NumberFormat(localeOf(currency), { style: "currency", currency }).formatToParts(0)
	return parts.find((part) => part.type === "currency")?.value || currency
}

// Paise or cents show only when there are some.
function fractionDigits(amount) {
	const digits = Math.round((amount || 0) * 100) % 100 ? 2 : 0
	return { minimumFractionDigits: digits, maximumFractionDigits: digits }
}

// An amount grouped as the currency writes it, with no symbol: 50,000 or 5,00,000. For a price field.
export function formatAmount(amount, currency = DEFAULT_CURRENCY) {
	return new Intl.NumberFormat(localeOf(currency), fractionDigits(amount)).format(amount || 0)
}

export function formatMoney(amount, currency = DEFAULT_CURRENCY) {
	const format = new Intl.NumberFormat(localeOf(currency), { style: "currency", currency, ...fractionDigits(amount) })
	return format.format(amount || 0)
}

// India pays in rupees; every other country in dollars, as for a partner's own currency.
export function currencyOfCountry(country) {
	return country === "India" ? "INR" : "USD"
}

// The signed-in customer's currency, from their company's country. Empty for a guest, a partner, or a
// customer with no country, who see each rate as it is.
export function viewerCurrency(myContext) {
	// A partner reads quotes and rates in their own currency, even when they also buy as a customer.
	if (myContext?.partner) return ""
	const country = myContext?.customer?.country
	return country ? currencyOfCountry(country) : ""
}

function convert(amount, from, to) {
	if (from === "USD" && to === "INR") return Math.round(amount * INR_PER_USD)
	if (from === "INR" && to === "USD") return Math.round(amount / INR_PER_USD)
	return null
}

// For sorting amounts in different currencies, never for showing one.
export const inRupees = (amount, currency) => convert(amount, currency, "INR") ?? amount

const OTHER_CURRENCY = { INR: "USD", USD: "INR" }

// An amount for the viewer, as [main, beside]: in their currency first, then the other one. A
// quote of ₹4,00,000 reads "≈ $4,819" and "₹4,00,000" for a US customer, and "₹4,00,000" and
// "≈ $4,819" for an Indian one. Without a viewer currency it is the amount as it is.
function viewerAmounts(amount, currency, inCurrency, suffix = "") {
	const exact = `${formatMoney(amount, currency)}${suffix}`
	if (!inCurrency) return [exact, ""]

	const other = inCurrency === currency ? OTHER_CURRENCY[currency] : inCurrency
	const rough = other ? convert(amount, currency, other) : null
	if (rough === null) return [exact, ""]

	const roughText = `≈ ${formatMoney(rough, other)}${suffix}`
	return inCurrency === currency ? [exact, roughText] : [roughText, exact]
}

// A quote for the viewer, in their currency only: a US customer reads a ₹4,00,000 quote as "$4,819".
// Without a viewer currency it is the amount as quoted.
export function moneyFor(amount, currency, inCurrency = "") {
	const converted = inCurrency && inCurrency !== currency ? convert(amount, currency, inCurrency) : null
	return converted === null ? formatMoney(amount, currency) : formatMoney(converted, inCurrency)
}

// A partner's hourly rate for the viewer: "From ₹2,000/hr" for a guest, "From ≈ $24/hr (₹2,000/hr)"
// for a US customer, and "From $25/hr (≈ ₹2,075/hr)" when the partner charges in dollars too.
export function hourlyRate(amount, currency, inCurrency = "") {
	const [main, beside] = viewerAmounts(amount, currency, inCurrency, "/hr")
	return beside ? `From ${main} (${beside})` : `From ${main}`
}

// The icon beside a rate: the currency the viewer reads it in first.
export function rateIcon(currency, inCurrency = "") {
	return (inCurrency || currency) === "INR" ? "lucide-indian-rupee" : "lucide-circle-dollar-sign"
}

// The example in a quote box: about the same project in either currency.
const EXAMPLE_QUOTES = { INR: 400000, USD: 5000 }

export function exampleQuote(currency = DEFAULT_CURRENCY) {
	return String(EXAMPLE_QUOTES[currency] || EXAMPLE_QUOTES[DEFAULT_CURRENCY])
}

// Short enough to read at a glance on a card: ₹5.05L and ₹45k, or $7.5k and $1.2M.
export function compactMoney(amount, currency = DEFAULT_CURRENCY) {
	if (currency === "INR") {
		if (amount >= 100000) return `₹${Number((amount / 100000).toFixed(2))}L`
		if (amount >= 1000) return `₹${Math.round(amount / 1000)}k`
		return `₹${amount}`
	}

	const symbol = formatMoney(0, currency).replace(/[\d.,\s]/g, "")
	if (amount >= 1000000) return `${symbol}${Number((amount / 1000000).toFixed(2))}M`
	if (amount >= 1000) return `${symbol}${Number((amount / 1000).toFixed(1))}k`
	return `${symbol}${amount}`
}

// A sample amount, written in rupees, in the partner's currency.
export function sampleAmount(rupees, currency) {
	return currency === "USD" ? Math.round(rupees / INR_PER_USD) : rupees
}
