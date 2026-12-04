<script setup>
// The Saved button in the directory header: opens the saved partners page, with how many are saved.
// It is a router link, so it moves inside Connect without a reload and can open in a new tab.
import { Button } from "frappe-ui"

defineProps({
	// The customer's saved partner names.
	names: { type: Array, default: () => [] },
	route: { type: String, default: "/saved-partners" },
})
</script>

<template>
	<Button label="Saved" icon-left="lucide-bookmark" :route="route">
		<template v-if="names.length" #suffix>
			<span
				class="grid size-5 place-items-center rounded-[5px] bg-surface-base text-xs font-medium text-ink-gray-8 shadow-sm"
			>
				{{ names.length }}
			</span>
		</template>
	</Button>
</template>
