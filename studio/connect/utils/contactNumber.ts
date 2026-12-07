// A contact number with a dialling-code picker, as the sign-up and "Become a partner" forms ask for
// it. The number is sent as "<dialling code>-<number>", e.g. "+91-9876543210"; the server
// (connect.api.auth.validated_phone) checks the same digit limits.

import { computed, ref } from "vue"

export type Country = { name: string; isd?: string; code?: string }

const CONTACT_DIGITS = { min: 7, max: 20 }

export function contactError(number: string, contact: string) {
	if (!String(number || "").trim()) return "Contact number is required."
	const digits = contact.replace(/\D/g, "").length
	return digits < CONTACT_DIGITS.min || digits > CONTACT_DIGITS.max
		? `Contact number must be ${CONTACT_DIGITS.min}-${CONTACT_DIGITS.max} digits.`
		: ""
}

export function joinContact(country: Country | undefined, number: string) {
	const trimmed = String(number || "").trim()
	return country?.isd && trimmed ? `${country.isd}-${trimmed}` : trimmed
}

// `countries` reads the page's list of countries with dialling codes. Until the person picks a
// code, it follows `country`, the country picked elsewhere on the form.
export function useContactNumber(countries: () => Country[], country: () => string) {
	const number = ref("")
	const isdCountry = ref("")
	const isdSearch = ref("")

	const isd = computed(() => countries().find((c) => c.name === (isdCountry.value || country())) || null)

	const isdOptions = computed(() => {
		const query = String(isdSearch.value || "").toLowerCase()
		return countries().filter(
			(c) =>
				!query ||
				c.name.toLowerCase().includes(query) ||
				String(c.isd || "").includes(query) ||
				String(c.code || "").toLowerCase().includes(query),
		)
	})

	function pickIsd(name: string) {
		isdCountry.value = name
		isdSearch.value = ""
	}

	const contact = () => joinContact(isd.value || undefined, number.value)
	const error = () => contactError(number.value, contact())

	return { number, isdSearch, isd, isdOptions, pickIsd, contact, error }
}
