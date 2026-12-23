<script setup>
// A list's Columns button, as Frappe's shared column settings: a switch for each column, in the
// table's order. Search, groups, rename and reorder are left out: these lists have few columns.
import { Button, Popover, Switch } from "frappe-ui"

const props = defineProps({
	// [{ key, label }], in the table's order
	columns: { type: Array, default: () => [] },
	// The keys of the shown columns.
	modelValue: { type: Array, default: () => [] },
})
const emit = defineEmits(["update:modelValue"])

const isShown = (column) => props.modelValue.includes(column.key)

function toggle(column) {
	const keys = props.modelValue
	emit("update:modelValue", isShown(column) ? keys.filter((key) => key !== column.key) : [...keys, column.key])
}
</script>

<template>
	<Popover side="bottom" align="end">
		<template #trigger>
			<Button label="Columns" icon-left="lucide-columns-3" />
		</template>

		<div class="w-80 max-w-full p-1">
			<div
				v-for="column in columns"
				:key="column.key"
				class="flex min-h-8 items-center gap-2 px-2 text-base text-ink-gray-8"
			>
				<span class="min-w-0 flex-1 truncate leading-tighter">{{ column.label }}</span>
				<Switch
					:model-value="isShown(column)"
					:aria-label="`Show ${column.label}`"
					@update:model-value="toggle(column)"
				/>
			</div>
		</div>
	</Popover>
</template>
