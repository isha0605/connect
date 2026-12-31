<script setup>
// Placeholder rows for a partner list, shown under its real header until the first records arrive.
// They are list rows themselves, so they follow the list's columns and row height.
import { Skeleton } from "frappe-ui"
import { ListCell, ListRow } from "frappe-ui/list"

defineProps({
	// The keys of the optional columns on show, in the table's order.
	columns: { type: Array, default: () => [] },
	// The keys of the right-aligned ones.
	endColumns: { type: Array, default: () => [] },
	// Whether the list ends in an Updated column, which has no key.
	hasUpdated: { type: Boolean, default: false },
	label: { type: String, default: "Loading" },
	rows: { type: Number, default: 6 },
})

const NAME_WIDTHS = ["w-36", "w-28", "w-32"]
const COLUMN_WIDTHS = ["w-20", "w-16", "w-12"]
</script>

<template>
	<div class="contents" role="rowgroup" aria-busy="true" :aria-label="label">
		<ListRow v-for="row in rows" :key="row">
			<ListCell>
				<Skeleton class="h-3 rounded-1" :class="NAME_WIDTHS[row % 3]" />
			</ListCell>
			<ListCell
				v-for="(column, index) in columns"
				:key="column"
				class="hidden md:flex"
				:class="{ 'justify-end': endColumns.includes(column) }"
			>
				<Skeleton class="h-3 rounded-1" :class="COLUMN_WIDTHS[(row + index) % 3]" />
			</ListCell>
			<ListCell v-if="hasUpdated" class="justify-end">
				<Skeleton class="h-3 w-12 rounded-1" />
			</ListCell>
		</ListRow>
	</div>
</template>
