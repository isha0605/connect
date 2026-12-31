<script setup lang="ts">
// The text a long field held before it was changed or cleared, under its line in the Activity, so
// it can be copied back.
import { Button, toast } from "frappe-ui"
import { copyText } from "@app/utils/partnerRecords"

defineProps<{ text?: string }>()
</script>

<template>
	<div class="mt-2 flex items-start justify-between gap-3 rounded-4 bg-surface-gray-1 py-1.5 pl-3 pr-1.5">
		<p class="min-w-0 whitespace-pre-wrap py-1 text-p-base text-ink-gray-7 [overflow-wrap:anywhere]">{{ text }}</p>
		<Button
			class="shrink-0"
			variant="ghost"
			icon="lucide-copy"
			label="Copy previous text"
			tooltip="Copy previous text"
			@click="copyText(text, toast, 'Previous text copied')"
		/>
	</div>
</template>
