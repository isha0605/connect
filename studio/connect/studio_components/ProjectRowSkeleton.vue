<script setup>
// Placeholder rows shaped like a Projects list row, shown until the first project list arrives.
import { Skeleton } from "frappe-ui"

defineProps({
	rows: { type: Number, default: 4 },
})
</script>

<template>
	<div class="project-row-skeleton" aria-busy="true" aria-label="Loading projects">
		<div v-for="row in rows" :key="row" class="row">
			<Skeleton class="icon" />
			<div class="lines">
				<Skeleton class="line title" />
				<Skeleton class="line meta" />
			</div>
			<Skeleton class="line date" />
		</div>
	</div>
</template>

<style scoped>
/* Same box as a loaded row (12px gutter, 20px vertical padding, 40px icon, divider) so the
   list doesn't jump when data arrives. */
.row {
	display: flex;
	gap: 12px;
	box-sizing: border-box;
	height: 81px;
	margin: 0 12px;
	padding: 20px 0;
	border-bottom: 1px solid var(--outline-gray-1);
}
.icon {
	width: 40px;
	height: 40px;
	flex-shrink: 0;
	border-radius: 10px;
}
.lines {
	display: flex;
	flex: 1;
	flex-direction: column;
}
.line {
	height: 10px;
	border-radius: 4px;
}
.title {
	width: 36%;
	height: 12px;
	margin-top: 5px;
}
.meta {
	width: 22%;
	margin-top: 12px;
}
.date {
	width: 40px;
	flex-shrink: 0;
	margin-top: 4px;
}
@media (max-width: 767px) {
	.row {
		margin: 0 4px;
	}
	.icon {
		width: 32px;
		height: 32px;
		border-radius: 8px;
	}
}
</style>
