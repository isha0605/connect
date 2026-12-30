<script setup lang="ts">
// The Data tab on a deal: a form with no Save button. A menu saves when an option is picked, a text
// field when the partner leaves it, and that field then offers Undo beside its label.
import { Select, TextInput, Textarea } from "frappe-ui"
import { computed, nextTick, reactive, ref, watch } from "vue"
import { amountProblem, blockNonNumbers, HOSTING_OPTIONS, NOT_ON_CLOUD, parseNumber } from "@app/utils/dealData"
import { currencySymbol, formatAmount } from "@app/utils/money"

type Value = string | number
type Values = Record<string, Value>

interface DealDataProps {
	// { currency, stage, hosting, hostField, stateOptions, values }, from useDealData.
	data: { currency: string; stage: string; hosting: string; hostField: string; stateOptions: { label: string; value: string }[]; values: Values }
	// { field, previous }: the text field saved last.
	lastSaved?: { field: string; previous: Value } | null
	// Saves the fields in the patch; rejects when it can't.
	save: (patch: Values) => Promise<void>
	undo: () => Promise<void>
}

interface Field {
	key: string
	label: string
	kind?: "text" | "money" | "count" | "email" | "website" | "hosting" | "state" | "long"
	// Takes the whole row, so no row is left half empty.
	wide?: boolean
}

const props = defineProps<DealDataProps>()

const drafts = reactive<Record<string, string>>({})
const errors = reactive<Record<string, string>>({})
// "Not on Frappe Cloud" is picked but has no reason yet, so nothing is saved.
const needsReason = ref(false)
const form = ref<HTMLElement | null>(null)

const hosting = computed(() => (needsReason.value ? NOT_ON_CLOUD : props.data.hosting))

const dealFields = computed<Field[]>(() => {
	const fields: Field[] = [
		{ key: "deal_value", label: "Deal value", kind: "money" },
		{ key: "users", label: "Expected users", kind: "count" },
		{ key: "hosting", label: "Proposed hosting", kind: "hosting" },
	]
	if (hosting.value === NOT_ON_CLOUD) return [...fields, { key: "not_on_cloud_reason", label: "Reason for not using Frappe Cloud" }]
	fields.push({ key: "hosting_cost", label: "Hosting cost per month", kind: "money" })
	// Both belong to the site or server, so they show once the hosting is picked.
	const email: Field = { key: "cloud_email", label: "Customer's Frappe Cloud email", kind: "email" }
	if (props.data.hostField === "site_url") fields.push({ key: "site_url", label: "Site URL" }, email)
	if (props.data.hostField === "server_name") fields.push({ key: "server_name", label: "Server name" }, email)
	return fields
})

const companyFields = computed<Field[]>(() => [
	{ key: "website", label: "Website", kind: "website", wide: true },
	{ key: "state", label: "State", kind: props.data.stateOptions.length ? "state" : "text" },
	{ key: "annual_revenue", label: "Company annual revenue", kind: "money" },
	{ key: "company_description", label: "Company description", kind: "long", wide: true },
])

const sections = computed(() => [
	{ title: "Deal", fields: dealFields.value },
	{ title: "Company", fields: companyFields.value },
])
const kinds = computed(() => Object.fromEntries(sections.value.flatMap(({ fields }) => fields).map(({ key, kind }) => [key, kind])))

const isNumber = (key: string) => ["money", "count"].includes(kinds.value[key] || "")

function shown(key: string, value: Value) {
	if (!value) return ""
	return kinds.value[key] === "money" ? formatAmount(value, props.data.currency) : String(value)
}

function parsed(key: string): Value {
	const text = (drafts[key] || "").trim()
	return isNumber(key) ? parseNumber(text) : text
}

const COUNT = /^(\d+|\d{1,3}(,\d{2,3})*,\d{3})$/
// "example.com", with or without "https://" and a path. It checks the format, not that the site exists.
const WEB_ADDRESS = /^(https?:\/\/)?([\p{L}\p{N}-]+\.)+\p{L}[\p{L}\p{N}-]+(:\d+)?([/?#]\S*)?$/iu

// A save changes one field, so only the ones that changed are refilled: another may hold unsaved text.
watch(
	() => props.data.values,
	(values, previous) => {
		for (const [key, value] of Object.entries(values)) {
			if (previous && previous[key] === value) continue
			drafts[key] = shown(key, value)
			errors[key] = ""
		}
	},
	{ immediate: true },
)

// Moving the stage confirms the hosting, so a "Not on Frappe Cloud" still waiting for its reason goes.
watch([() => props.data.hosting, () => props.data.stage], () => (needsReason.value = false))

const isSaved = (key: string) => props.lastSaved?.field === key && !errors[key] && parsed(key) === (props.data.values[key] || "")

function problemWith(key: string, value: Value) {
	if (key === "not_on_cloud_reason" && !value) return "Add a reason to save this change"
	if (kinds.value[key] === "money") return amountProblem(drafts[key] || "", props.data.currency)
	if (kinds.value[key] === "count") return !(drafts[key] || "").trim() || COUNT.test(drafts[key].trim()) ? "" : "Enter a whole number, such as 40"
	if (kinds.value[key] === "website" && value && !WEB_ADDRESS.test(String(value))) return "Enter a full web address, such as example.com"
	if (kinds.value[key] === "email" && value && !/^\S+@\S+\.\S+$/.test(String(value))) return "Enter a full email address, such as name@example.com"
	return ""
}

async function savePatch(key: string, patch: Values) {
	try {
		await props.save(patch)
		errors[key] = ""
		return true
	} catch {
		errors[key] = "Couldn't save. Check your connection and try again."
		return false
	}
}

async function saveText(key: string) {
	const value = parsed(key)
	errors[key] = problemWith(key, value)
	if (errors[key]) return
	const isReasonForMove = key === "not_on_cloud_reason" && needsReason.value
	const saved = await savePatch(key, isReasonForMove ? { hosting: NOT_ON_CLOUD, hosting_cost: "", not_on_cloud_reason: value } : { [key]: value })
	if (!saved) return
	if (isReasonForMove) needsReason.value = false
	drafts[key] = shown(key, value)
}

const inputOf = (key: string) => form.value?.querySelector<HTMLElement>(`#deal-data-${key}`)

async function pickHosting(value: string) {
	if (value === hosting.value) return
	errors.hosting = ""
	if (value === NOT_ON_CLOUD) {
		drafts.not_on_cloud_reason = ""
		errors.not_on_cloud_reason = ""
		needsReason.value = true
		// After the menu has put focus back on itself.
		await nextTick()
		setTimeout(() => inputOf("not_on_cloud_reason")?.focus())
		return
	}
	needsReason.value = false
	await savePatch("hosting", { hosting: value, not_on_cloud_reason: "" })
}

async function undoField(key: string) {
	try {
		await props.undo()
		inputOf(key)?.focus()
	} catch {
		errors[key] = "Couldn't undo. Check your connection and try again."
	}
}

const pickMenu = (key: string, value: string) => (key === "hosting" ? pickHosting(value) : savePatch(key, { [key]: value }))
const menuValue = (key: string) => (key === "hosting" ? hosting.value : props.data.values[key]) || null
const menuOptions = (key: string) => (key === "hosting" ? HOSTING_OPTIONS : props.data.stateOptions)
</script>

<template>
	<div ref="form" class="divide-y divide-outline-gray-1 pb-4">
		<section v-for="section in sections" :key="section.title" class="py-6 first:pt-3 last:pb-0 sm:first:pt-5" :aria-label="section.title">
			<h2 class="mb-3 flex h-8 items-center text-lg-semibold text-ink-gray-8 sm:mb-4">{{ section.title }}</h2>
			<div class="grid grid-cols-1 items-start gap-4 sm:grid-cols-2">
				<div v-for="field in section.fields" :key="field.key" class="relative min-w-0" :class="field.wide && 'sm:col-span-2'">
					<Select
						v-if="field.kind === 'hosting' || field.kind === 'state'"
						:id="`deal-data-${field.key}`"
						class="w-full"
						:label="field.label"
						:placeholder="field.kind === 'hosting' ? 'Select hosting' : 'Select a state'"
						:options="menuOptions(field.key)"
						:model-value="menuValue(field.key)"
						:error="errors[field.key]"
						@update:model-value="(value) => pickMenu(field.key, String(value))"
					/>
					<Textarea
						v-else-if="field.kind === 'long'"
						:id="`deal-data-${field.key}`"
						v-model="drafts[field.key]"
						:label="field.label"
						:rows="4"
						:error="errors[field.key]"
						@blur="saveText(field.key)"
					/>
					<TextInput
						v-else
						:id="`deal-data-${field.key}`"
						v-model="drafts[field.key]"
						:label="field.label"
						:type="field.kind === 'email' ? 'email' : 'text'"
						:inputmode="isNumber(field.key) ? 'numeric' : undefined"
						:required="field.key === 'not_on_cloud_reason'"
						:spellcheck="field.key === 'not_on_cloud_reason'"
						:error="errors[field.key]"
						@beforeinput="(event) => isNumber(field.key) && blockNonNumbers(event)"
						@blur="saveText(field.key)"
						@keydown.enter="saveText(field.key)"
					>
						<template v-if="field.kind === 'money'" #prefix>
							<span class="text-base text-ink-gray-5">{{ currencySymbol(data.currency) }}</span>
						</template>
					</TextInput>
					<!-- Beside the label, not in it: a label's text is also the field's name for screen readers. -->
					<div class="absolute right-0 top-0 flex gap-2 text-sm leading-tighter text-ink-gray-6">
						<span role="status">{{ isSaved(field.key) ? "Saved" : "" }}</span>
						<button
							v-if="isSaved(field.key)"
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
