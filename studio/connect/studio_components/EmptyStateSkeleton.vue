<script setup>
// Placeholder shaped like ConnectEmptyState (circle, title, description, button), shown while a
// page that was empty last time loads, so the empty state appears without a layout jump.
import { Skeleton } from "frappe-ui"

defineProps({
	descriptionLines: { type: Number, default: 1 },
})
</script>

<template>
	<div
		class="flex w-full flex-1 flex-col items-center justify-center py-16"
		aria-busy="true"
		aria-label="Loading"
	>
		<Skeleton class="size-12 rounded-full" />
		<div class="mt-3 flex w-full flex-col items-center gap-2">
			<Skeleton class="h-3 w-40 rounded-1" />
			<Skeleton
				v-for="line in descriptionLines"
				:key="line"
				class="h-2.5 rounded-1"
				:class="line === descriptionLines ? 'w-36' : 'w-64'"
			/>
		</div>
		<Skeleton class="mt-5 h-7 w-24 rounded-4" />
	</div>
</template>
