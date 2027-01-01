<script setup>
// Connect's one empty state, after Pragati's prototype: a glyph in a quiet circle, a title, at
// most one short line, and up to two buttons. Studio pages reach it through the EmptyState
// Studio component; Vue components import it directly.
import { Button, Icon } from "frappe-ui"

defineProps({
	// A lucide class, or an icon component.
	icon: { type: [String, Object], default: "" },
	message: { type: String, required: true },
	description: { type: String, default: "" },
	actionLabel: { type: String, default: "" },
	// A route opens a page; without one the button emits "action" (e.g. to open a dialog).
	actionRoute: { type: String, default: "" },
	// A second button, left of the first.
	secondaryLabel: { type: String, default: "" },
})
defineEmits(["action", "secondary"])
</script>

<template>
	<div class="flex w-full flex-1 flex-col items-center justify-center py-16 text-center">
		<div v-if="icon" class="rounded-full bg-surface-gray-2 p-3 text-ink-gray-5">
			<Icon :icon="icon" class="block size-6" aria-hidden="true" />
		</div>
		<div class="mt-3 flex flex-col items-center gap-1">
			<p class="text-base text-ink-gray-7">{{ message }}</p>
			<p v-if="description" class="max-w-xs text-p-sm text-ink-gray-5">{{ description }}</p>
		</div>
		<div v-if="actionLabel" class="mt-4 flex flex-wrap items-center justify-center gap-2">
			<Button v-if="secondaryLabel" variant="subtle" :label="secondaryLabel" @click="$emit('secondary')" />
			<Button variant="subtle" :label="actionLabel" :route="actionRoute || undefined" @click="$emit('action')" />
		</div>
	</div>
</template>
