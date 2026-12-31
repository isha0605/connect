<script setup lang="ts">
// The form behind a record's Data tab, with no Save button. A menu saves when an option is picked, a
// text field when the partner leaves it, and that field then offers Undo beside its label.
import { Select, TextInput, Textarea, toast } from "frappe-ui"
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue"
import PacksSelect from "./PacksSelect.vue"
import { blockNonNumbers, fieldProblem, parseNumber, saveProblem } from "@app/utils/dataFields"
import { currencySymbol, formatAmount } from "@app/utils/money"

type Value = string | number | string[]
type Option = { label: string; value: string }

export interface DataField {
	key: string
	label: string
	kind?: "text" | "money" | "count" | "email" | "website" | "server" | "menu" | "packs" | "long"
	// For a menu or the packs list.
	options?: Option[]
	placeholder?: string
	// Shown when the field is left empty; an empty value isn't saved then.
	requiredMessage?: string
	// Sentences, so spelling is checked.
	prose?: boolean
	// Takes the whole row, so no row is left half empty.
	wide?: boolean
}

interface RecordDataProps {
	sections: { title: string; fields: DataField[] }[]
	values: Record<string, Value>
	currency: string
	// { field, previous }: the text field saved last.
	lastSaved?: { field: string; previous: Value; isFinal?: boolean } | null
	// Saves the fields in the patch; rejects when it can't.
	save: (patch: Record<string, Value>) => Promise<void>
	undo: () => Promise<void>
}

const props = defineProps<RecordDataProps>()

const drafts = reactive<Record<string, string>>({})
const errors = reactive<Record<string, string>>({})
const form = ref<HTMLElement | null>(null)

const fields = computed(() => Object.fromEntries(props.sections.flatMap((section) => section.fields).map((field) => [field.key, field])))

const isNumber = (key: string) => ["money", "count"].includes(fields.value[key]?.kind || "")

function shown(key: string, value: Value) {
	if (!value) return ""
	return fields.value[key]?.kind === "money" ? formatAmount(value, props.currency) : String(value)
}

function parsed(key: string): Value {
	const text = (drafts[key] || "").trim()
	return isNumber(key) ? parseNumber(text) : text
}

function refill(key: string) {
	drafts[key] = shown(key, props.values[key])
	errors[key] = ""
}

const inputOf = (key: string) => form.value?.querySelector<HTMLElement>(`#record-data-${key}`)

// Text typed while an earlier save was on its way: that save's answer mustn't replace it.
const isBeingTyped = (key: string, before: Value) =>
	document.activeElement === inputOf(key) && drafts[key] !== shown(key, before) && parsed(key) !== props.values[key]

// A save changes one field, so only the ones that changed are refilled: another may hold unsaved text.
watch(
	() => props.values,
	(values, previous) => {
		for (const key of Object.keys(values)) {
			if (previous && String(previous[key]) === String(values[key])) continue
			if (!previous || !isBeingTyped(key, previous[key])) refill(key)
		}
	},
	{ immediate: true },
)

// A field that goes away drops what was typed in it and not saved. One that comes back is refilled,
// to be written as its kind is: a hidden field has none.
watch(
	() => Object.keys(fields.value).join(),
	(current, previous) => {
		const before = previous.split(",")
		for (const key of before) if (!fields.value[key]) refill(key)
		for (const key of current.split(",")) if (!before.includes(key)) refill(key)
	},
)

// A failed Undo keeps its button, so it can be tried again.
const undoFailed = ref("")
const isSaved = (key: string) => props.lastSaved?.field === key && (!errors[key] || undoFailed.value === key) && parsed(key) === (props.values[key] || "")

// Leaving the tab saves the field that had focus, so a failure can arrive with no field to show it.
let isOpen = true
let pending = 0

// Reloading or closing the page doesn't blur the field, so what's typed in it would be lost.
function warnBeforeLeaving(event: BeforeUnloadEvent) {
	const isTyped = (key: string) => !["menu", "packs"].includes(fields.value[key].kind || "") && (drafts[key] || "") !== shown(key, props.values[key])
	if (pending || Object.keys(fields.value).some(isTyped)) event.preventDefault()
}

onMounted(() => window.addEventListener("beforeunload", warnBeforeLeaving))
onBeforeUnmount(() => {
	isOpen = false
	warnUnsaved()
	window.removeEventListener("beforeunload", warnBeforeLeaving)
})

// What can't be saved goes with the tab: a value that failed its check, or a choice still waiting for
// its reason.
function warnUnsaved() {
	for (const [key, { label, requiredMessage }] of Object.entries(fields.value)) {
		const draft = drafts[key] || ""
		// A reason on its way to the server isn't missing.
		const isMissing = Boolean(requiredMessage) && !draft && !props.values[key]
		const isRefused = Boolean(errors[key]) && draft !== shown(key, props.values[key]) && undoFailed.value !== key
		if (isMissing || isRefused) toast.error(`${label} wasn't saved. ${errors[key] || requiredMessage}`)
	}
}

// With no field left to show it, the failure goes in a toast with what was typed, to type again. No
// retry from here: by then the page may be on another record or hold a newer value.
function report(label: string, message: string, typed: Value = "") {
	const text = Array.isArray(typed) ? "" : String(typed)
	const kept = text ? ` You entered “${text.length > 80 ? `${text.slice(0, 80)}…` : text}”.` : ""
	toast.error(`${label}: ${message}${kept}`, { duration: 20000 })
}

async function savePatch(key: string, value: Value) {
	const { label } = fields.value[key]
	pending += 1
	try {
		await props.save({ [key]: value })
		errors[key] = ""
		return true
	} catch (error) {
		errors[key] = saveProblem(error)
		if (!isOpen) report(label, errors[key], value)
		return false
	} finally {
		pending -= 1
	}
}

async function saveText(key: string) {
	const value = parsed(key)
	undoFailed.value = ""
	errors[key] = fieldProblem(fields.value[key], drafts[key], props.currency)
	if (errors[key]) return
	// Only tidies what was saved, not text typed since.
	if ((await savePatch(key, value)) && parsed(key) === value) drafts[key] = shown(key, value)
}

async function undoField(key: string) {
	const { label } = fields.value[key]
	try {
		await props.undo()
		undoFailed.value = ""
		errors[key] = ""
		inputOf(key)?.focus()
	} catch (error) {
		undoFailed.value = key
		errors[key] = saveProblem(error, "Couldn't undo.")
		if (!isOpen) report(label, errors[key])
	}
}

function pickMenu(key: string, value: string) {
	// Picking the saved value again clears what a failed save left under the menu.
	if (value === (props.values[key] || null)) errors[key] = ""
	else savePatch(key, value)
}

defineExpose({ focusField: (key: string) => inputOf(key)?.focus() })
</script>

<template>
	<div ref="form" class="divide-y divide-outline-gray-1 pb-4">
		<section v-for="section in sections" :key="section.title" class="py-6 first:pt-3 last:pb-0 sm:first:pt-5" :aria-label="section.title">
			<h2 class="mb-3 flex h-8 items-center text-lg-semibold text-ink-gray-8 sm:mb-4">{{ section.title }}</h2>
			<div class="grid grid-cols-1 items-start gap-4 sm:grid-cols-2">
				<div v-for="field in section.fields" :key="field.key" class="relative min-w-0 break-words" :class="field.wide && 'sm:col-span-2'">
					<Select
						v-if="field.kind === 'menu'"
						:id="`record-data-${field.key}`"
						class="w-full"
						:label="field.label"
						:placeholder="field.placeholder"
						:options="field.options"
						:model-value="values[field.key] || null"
						:error="errors[field.key]"
						@update:model-value="(value) => pickMenu(field.key, String(value))"
					/>
					<PacksSelect
						v-else-if="field.kind === 'packs'"
						:label="field.label"
						:placeholder="field.placeholder"
						:options="field.options"
						:model-value="values[field.key]"
						:error="errors[field.key]"
						@update:model-value="(value) => savePatch(field.key, value)"
					/>
					<Textarea
						v-else-if="field.kind === 'long'"
						:id="`record-data-${field.key}`"
						v-model="drafts[field.key]"
						:label="field.label"
						:rows="4"
						:error="errors[field.key]"
						@blur="saveText(field.key)"
					/>
					<TextInput
						v-else
						:id="`record-data-${field.key}`"
						v-model="drafts[field.key]"
						:label="field.label"
						:type="field.kind === 'email' ? 'email' : 'text'"
						:inputmode="field.kind === 'money' ? 'decimal' : field.kind === 'count' ? 'numeric' : undefined"
						:required="Boolean(field.requiredMessage)"
						:spellcheck="Boolean(field.prose)"
						:error="errors[field.key]"
						@beforeinput="(event) => isNumber(field.key) && blockNonNumbers(event)"
						@blur="saveText(field.key)"
						@keydown.enter="saveText(field.key)"
					>
						<template v-if="field.kind === 'money'" #prefix>
							<span class="text-base text-ink-gray-5">{{ currencySymbol(currency) }}</span>
						</template>
					</TextInput>
					<!-- Beside the label, not in it: a label's text is also the field's name for screen readers. -->
					<div class="absolute right-0 top-0 flex gap-2 text-sm leading-tighter text-ink-gray-6">
						<span role="status">{{ isSaved(field.key) ? "Saved" : "" }}</span>
						<button
							v-if="isSaved(field.key) && !lastSaved?.isFinal"
							type="button"
							class="relative rounded-1 text-ink-gray-8 underline underline-offset-2 before:absolute before:-inset-2 focus-visible:focus-ring"
							:aria-label="`Undo the change to ${field.label}`"
							@click="undoField(field.key)"
						>
							Undo
						</button>
					</div>
				</div>
			</div>
		</section>
	</div>
</template>
