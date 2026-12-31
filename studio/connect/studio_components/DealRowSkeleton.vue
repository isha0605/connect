<script setup>
// Placeholder rows for the Deals list, shown under its real header until the first deals arrive.
// They are list rows themselves, so they follow the list's columns and row height.
import { Skeleton } from "frappe-ui"
import { ListCell, ListRow } from "frappe-ui/list"

defineProps({
	// The optional columns on show, in the table's order.
	columns: { type: Array, default: () => [] },
	rows: { type: Number, default: 6 },
})

const COMPANY_WIDTHS = ["w-36", "w-28", "w-32"]
const COLUMN_WIDTHS = ["w-24", "w-20", "w-16"]
</script>

<template>
	<div class="contents" role="rowgroup" aria-busy="true" aria-label="Loading deals">
		<ListRow v-for="row in rows" :key="row">
			<ListCell>
				<Skeleton class="h-3 rounded-1" :class="COMPANY_WIDTHS[row % 3]" />
			</ListCell>
			<ListCell v-for="(column, index) in columns" :key="column" class="hidden md:flex" :class="column === 'value' && 'justify-end pr-6'">
				<Skeleton class="h-3 rounded-1" :class="COLUMN_WIDTHS[(row + index) % 3]" />
			</ListCell>
			<ListCell class="justify-end">
				<Skeleton class="h-3 w-12 rounded-1" />
			</ListCell>
		</ListRow>
	</div>
</template>
