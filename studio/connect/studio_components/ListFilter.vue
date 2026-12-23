<script setup>
// A list's Filter button, as Frappe's shared Filter (CRM's list): with no filters it opens the
// field list; picking a field opens a popover of "Where field / operator / value" rows. It only
// builds the filters (v-model); the page applies them with utils/listFilters.
import { computed, nextTick, ref } from "vue"
import { Button, Combobox, DatePicker, Popover, Select, TextInput } from "frappe-ui"
import { OPERATORS, needsValue, newFilter } from "@app/utils/listFilters"

const props = defineProps({
	// [{ fieldname, label, type: "text" | "select" | "date", options }]
	fields: { type: Array, default: () => [] },
	modelValue: { type: Array, default: () => [] },
})
const emit = defineEmits(["update:modelValue"])

const TYPING_DELAY_MS = 300
let typingTimer = null
const popover = ref(null)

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
function addFilter(fieldname) {
	if (!fieldname) return
	update([...props.modelValue, newFilter(fieldOf(fieldname))])
	nextTick(() => popover.value?.open())
}

function setField(index, fieldname) {
	if (fieldname) replace(index, newFilter(fieldOf(fieldname)))
}

function setPart(index, part, value) {
	replace(index, { ...props.modelValue[index], [part]: value ?? "" })
}

// Typing filters the list once the person pauses, not on every key.
function setTypedValue(index, value) {
	clearTimeout(typingTimer)
	typingTimer = setTimeout(() => setPart(index, "value", value), TYPING_DELAY_MS)
}

function remove(index) {
	update(props.modelValue.filter((_, i) => i !== index))
}
</script>

<template>
	<Combobox
		v-if="!modelValue.length"
		align="end"
		placeholder="Search"
		:model-value="null"
		:options="fieldOptions"
		@update:model-value="addFilter"
	>
		<template #trigger>
			<Button class="[--menu-max-width:20rem]" label="Filter" icon-left="lucide-list-filter" />
		</template>
	</Combobox>

	<Popover v-else ref="popover" side="bottom" align="end">
		<template #trigger>
			<div class="flex items-center">
				<Button label="Filter" icon-left="lucide-list-filter" class="relative rounded-r-none focus-visible:z-10">
					<template #suffix>
						<span
							class="grid size-5 place-items-center rounded-[5px] bg-surface-base text-xs-medium text-ink-gray-8 shadow-sm"
						>
							{{ modelValue.length }}
						</span>
					</template>
				</Button>
				<Button
					class="relative rounded-l-none border-l focus-visible:z-10"
					icon="lucide-x"
					tooltip="Clear all filters"
					aria-label="Clear all filters"
					@click.stop="update([])"
				/>
			</div>
		</template>

		<div class="p-2 max-sm:w-[calc(100vw-1.25rem)] sm:min-w-[400px]">
			<!-- One grid for every row, so the columns line up; each row wraps on a phone. -->
			<div class="mb-3 grid gap-x-2 gap-y-4 sm:grid-cols-[repeat(5,auto)] sm:items-center sm:gap-y-3">
				<div v-for="(filter, index) in modelValue" :key="index" class="flex flex-wrap items-center gap-2 sm:contents">
					<span class="w-13 shrink-0 pl-2 text-end text-base text-ink-gray-5">
						{{ index === 0 ? "Where" : "And" }}
					</span>
					<div class="w-36 sm:w-auto sm:min-w-[140px]">
						<Combobox
							class="w-full"
							trigger="button"
							aria-label="Field"
							:model-value="filter.fieldname"
							:options="fieldOptions"
							@update:model-value="setField(index, $event)"
						/>
					</div>
					<div class="order-2 w-32 sm:order-none sm:w-auto">
						<Select
							class="w-full"
							aria-label="Operator"
							:model-value="filter.operator"
							:options="operatorsOf(filter)"
							@update:model-value="setPart(index, 'operator', $event)"
						/>
					</div>
					<div class="order-2 w-[180px] sm:order-none">
						<template v-if="needsValue(filter.operator)">
							<Select
								v-if="typeOf(filter) === 'select'"
								class="w-full"
								aria-label="Value"
								placeholder="Select"
								:model-value="filter.value"
								:options="fieldOf(filter.fieldname).options"
								@update:model-value="setPart(index, 'value', $event)"
							/>
							<DatePicker
								v-else-if="typeOf(filter) === 'date'"
								class="w-full"
								aria-label="Date"
								placeholder="Date"
								:model-value="filter.value"
								@update:model-value="setPart(index, 'value', $event)"
							/>
							<TextInput
								v-else
								aria-label="Value"
								placeholder="Value"
								:model-value="filter.value"
								@update:model-value="setTypedValue(index, $event)"
							/>
						</template>
					</div>
					<Button class="order-1 sm:order-none" variant="ghost" icon="lucide-x" aria-label="Remove filter" @click="remove(index)" />
				</div>
			</div>

			<div class="flex items-center justify-between gap-2">
				<Combobox placeholder="Search" :model-value="null" :options="fieldOptions" @update:model-value="addFilter">
					<template #trigger>
						<Button
							class="!text-ink-gray-5 [--menu-max-width:20rem]"
							variant="ghost"
							label="Add filter"
							icon-left="lucide-plus"
						/>
					</template>
				</Combobox>
				<Button class="!text-ink-gray-5" variant="ghost" label="Clear all filters" @click="update([])" />
			</div>
		</div>
	</Popover>
</template>
