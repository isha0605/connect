import { h } from "vue"
import { Avatar } from "frappe-ui"
import { toTime } from "@app/utils/partnerRecords"

// Filters a list's Filter button builds (studio_components/ListFilter.vue), applied by the page to
// the rows it already has. A field is { fieldname, label, type: "text" | "select" | "date", options };
// a filter is { fieldname, operator, value }.

const option = (value) => ({ label: value[0].toUpperCase() + value.slice(1), value })
const SET_OPERATORS = ["is set", "is not set"]

export const OPERATORS = {
	text: ["contains", "doesn't contain", "equals", "not equals", ...SET_OPERATORS].map(option),
	select: ["equals", "not equals", ...SET_OPERATORS].map(option),
	date: ["after", "before"].map(option),
}

export const needsValue = (operator) => !SET_OPERATORS.includes(operator)

export function newFilter(field) {
	return { fieldname: field.fieldname, operator: OPERATORS[field.type][0].value, value: "" }
}

// A filter still waiting for its value narrows nothing and isn't counted.
export const isFilterSet = ({ operator, value }) => !needsValue(operator) || Boolean(value?.trim())

// A colored dot as an option's icon, so a stage looks the same in every filter.
export const dotIcon = (color) => () =>
	h("span", { class: "inline-flex items-center justify-center", "aria-hidden": "true" }, [
		h("span", { class: "size-2 rounded-full", style: { background: color } }),
	])

// The dashed circle is as light as the lists', or its outline looks bigger than an avatar.
const unassignedIcon = () =>
	h("span", { class: "inline-flex items-center justify-center", "aria-hidden": "true" }, [
		h("span", { class: "lucide-circle-dashed size-4 text-ink-gray-5" }),
	])
const ownerIcon = ({ label, isPast }) => () =>
	h(Avatar, { label, size: "xs", style: isPast ? { filter: "grayscale(1)" } : undefined })
// A person's avatar as an owner option's icon, in greyscale once they left the team, as Gameplan
// shows a disabled user. Unassigned gets an empty dashed circle.
export const withOwnerIcon = (option) => ({
	...option,
	icon: option.value === "none" ? unassignedIcon : ownerIcon(option),
})

// values: the row's value for each fieldname.
export function matchesFilters(values, filters) {
	return filters
		.filter(isFilterSet)
		.every(({ fieldname, operator, value }) => TESTS[operator](values[fieldname], value))
}

const lower = (value) => String(value ?? "").trim().toLowerCase()
const DAY_MS = 24 * 60 * 60 * 1000
// A picked date ("2026-11-03") as the start of that day in the viewer's own timezone.
const dayStart = (date) => new Date(`${date}T00:00:00`).getTime()

const TESTS = {
	"is set": (value) => Boolean(value),
	"is not set": (value) => !value,
	contains: (value, wanted) => lower(value).includes(lower(wanted)),
	"doesn't contain": (value, wanted) => !lower(value).includes(lower(wanted)),
	equals: (value, wanted) => lower(value) === lower(wanted),
	"not equals": (value, wanted) => lower(value) !== lower(wanted),
	// a date value is a timestamp string, like a lead's last_message_at; a row without one never matches
	after: (value, wanted) => Boolean(value) && toTime(value) >= dayStart(wanted) + DAY_MS,
	before: (value, wanted) => Boolean(value) && toTime(value) < dayStart(wanted),
}
