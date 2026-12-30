<script setup>
// A list's Filter button, as Frappe's shared Filter (CRM's list): with no filters it opens the
// field list; picking a field opens a popover of "Where field / operator / value" rows. It only
// builds the filters (v-model); the page applies them with utils/listFilters.
import { computed, nextTick, ref } from "vue"
import { Button, Combobox, DatePicker, Popover, Select, TextInput } from "frappe-ui"
import { OPERATORS, isFilterSet, needsValue, newFilter } from "@app/utils/listFilters"

const props = defineProps({
	// [{ fieldname, label, type: "text" | "select" | "date", options }]
	fields: { type: Array, default: () => [] },
	modelValue: { type: Array, default: () => [] },
})
const emit = defineEmits(["update:modelValue"])

// A closing list hands focus back to its button; moving focus any sooner is undone.
const FOCUS_RETURN_MS = 50

// Opens a menu over its field, edge to edge: the field's 28px and the menu's 4px padding.
// frappe-ui's own placement lines up the selected option's text instead: an option's icon pushes the
// menu over the field beside it, and a late option cuts the list off at the top of the window.
const OVER_FIELD = -32

const root = ref(null)
const popover = ref(null)
// Each row's value control, and the row whose list of values is open.
const valueControls = []
const openValueList = ref(-1)

const setFilters = computed(() => props.modelValue.filter(isFilterSet))

const fieldOptions = computed(() => props.fields.map((field) => ({ label: field.label, value: field.fieldname })))
const fieldOf = (fieldname) => props.fields.find((field) => field.fieldname === fieldname)
const operatorsOf = (filter) => OPERATORS[fieldOf(filter.fieldname)?.type || "text"]
const typeOf = (filter) => fieldOf(filter.fieldname)?.type || "text"

function update(filters) {
	emit("update:modelValue", filters)
}

function replace(index, filter) {
	update(props.modelValue.map((current, i) => (i === index ? filter : current)))
}

// The first filter mounts the popover, which then opens on its row.
async function addFilter(fieldname) {
	if (!fieldname) return
	const index = props.modelValue.length
	update([...props.modelValue, newFilter(fieldOf(fieldname))])
	await nextTick()
	popover.value?.open()
	startValue(index)
}

function setField(index, fieldname) {
	if (!fieldname) return
	replace(index, newFilter(fieldOf(fieldname)))
	startValue(index)
}

// A picked field needs its value next. A phone's keyboard would cover the popover, so there the
// text box waits for a tap.
function startValue(index) {
	setTimeout(() => {
		const type = typeOf(props.modelValue[index] || {})
		if (type === "select") openValueList.value = index
		else if (window.matchMedia("(min-width: 640px)").matches) valueControls[index]?.focus()
		if (type === "date") valueControls[index]?.open()
	}, FOCUS_RETURN_MS)
}

function setPart(index, part, value) {
	replace(index, { ...props.modelValue[index], [part]: value ?? "" })
}

function remove(index) {
	update(props.modelValue.filter((_, i) => i !== index))
	keepFocus()
}

function clear() {
	update([])
	keepFocus()
}

// Filters left without a value go when the popover closes.
function dropUnset() {
	if (setFilters.value.length < props.modelValue.length) update(setFilters.value)
	keepFocus()
}

// The focused control can go with its filter; the Filter button takes the focus then.
function keepFocus() {
	setTimeout(() => {
		if (document.activeElement === document.body) root.value?.querySelector("button")?.focus()
	}, FOCUS_RETURN_MS)
}
</script>

<template>
	<div ref="root" class="flex items-center">
		<Combobox
			v-if="!modelValue.length"
			align="end"
			placeholder="Search"
			:model-value="null"
			:options="fieldOptions"
			@update:model-value="addFilter"
		>
			<template #trigger="{ open }">
				<Button
					class="[--menu-max-width:20rem]"
					label="Filter"
					icon-left="lucide-list-filter"
					aria-haspopup="listbox"
					:aria-expanded="open"
				/>
			</template>
		</Combobox>

		<Popover v-else ref="popover" side="bottom" align="end" :reference="root" @close="dropUnset">
			<template #trigger>
				<Button
					label="Filter"
					icon-left="lucide-list-filter"
					class="relative focus-visible:z-10"
					:class="{ 'rounded-r-none': setFilters.length }"
				>
					<template v-if="setFilters.length" #suffix>
						<span
							class="grid size-5 place-items-center rounded-[5px] bg-surface-base text-xs-medium text-ink-gray-8 shadow-sm"
						>
							{{ setFilters.length }}
						</span>
					</template>
				</Button>
			</template>

			<div class="p-2 max-sm:w-[calc(100vw-1.25rem)] sm:min-w-[400px]">
				<!-- One grid for every row, so the columns line up; each row wraps on a phone. -->
				<div class="mb-3 grid gap-x-2 gap-y-4 sm:grid-cols-[repeat(5,auto)] sm:items-center sm:gap-y-3">
					<div v-for="(filter, index) in modelValue" :key="index" class="flex flex-wrap items-center gap-2 sm:contents">
						<span class="w-13 shrink-0 pl-2 text-end text-base text-ink-gray-5">
							{{ index === 0 ? "Where" : "And" }}
						</span>
						<!-- Combobox gives its aria-label to the menu's search, so the group names the button. -->
						<div class="w-36 sm:w-auto sm:min-w-[140px]" role="group" aria-label="Field">
							<Combobox
								class="w-full"
								trigger="button"
								aria-label="Field"
								:model-value="filter.fieldname"
								:options="fieldOptions"
								@update:model-value="setField(index, $event)"
							/>
						</div>
						<div class="order-2 w-[152px] sm:order-none">
							<Select
								:offset="OVER_FIELD"
								class="w-full"
								aria-label="Operator"
								:model-value="filter.operator"
								:options="operatorsOf(filter)"
								@update:model-value="setPart(index, 'operator', $event)"
							/>
						</div>
						<div class="order-2 min-w-0 flex-1 sm:order-none sm:w-[200px]">
							<template v-if="needsValue(filter.operator)">
								<Select
									v-if="typeOf(filter) === 'select'"
									:offset="OVER_FIELD"
									:open="openValueList === index"
									class="w-full"
									aria-label="Value"
									placeholder="Select"
									:model-value="filter.value"
									:options="fieldOf(filter.fieldname).options"
									@update:open="openValueList = $event ? index : -1"
									@update:model-value="setPart(index, 'value', $event)"
								/>
								<DatePicker
									v-else-if="typeOf(filter) === 'date'"
									:ref="(control) => (valueControls[index] = control)"
									format="MMM D, YYYY"
									class="w-full"
									aria-label="Date"
									placeholder="Date"
									:model-value="filter.value"
									@update:model-value="setPart(index, 'value', $event)"
								/>
								<TextInput
									v-else
									:ref="(control) => (valueControls[index] = control)"
									aria-label="Value"
									placeholder="Value"
									:model-value="filter.value"
									@update:model-value="setPart(index, 'value', $event)"
								/>
							</template>
						</div>
						<Button class="order-1 sm:order-none" variant="ghost" icon="lucide-x" aria-label="Remove filter" @click="remove(index)" />
					</div>
				</div>

				<div class="flex items-center justify-between gap-2">
					<Combobox placeholder="Search" :model-value="null" :options="fieldOptions" @update:model-value="addFilter">
						<template #trigger="{ open }">
							<Button
								class="[--menu-max-width:20rem]"
								label="Add filter"
								icon-left="lucide-plus"
								aria-haspopup="listbox"
								:aria-expanded="open"
							/>
						</template>
					</Combobox>
					<!-- With one filter, its own x does the same. -->
					<Button v-if="modelValue.length > 1" variant="ghost" label="Clear all filters" @click="clear" />
				</div>
			</div>
		</Popover>

		<Button
			v-if="setFilters.length"
			class="relative rounded-l-none border-l focus-visible:z-10"
			icon="lucide-x"
			tooltip="Clear all filters"
			aria-label="Clear all filters"
			@click="clear"
		/>
	</div>
</template>
