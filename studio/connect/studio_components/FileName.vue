<script setup lang="ts">
// A file name cut in the middle when it doesn't fit, keeping its end: the version and extension.
import { computed } from "vue"

const props = defineProps<{ name: string }>()
const cut = computed(() => {
	const extension = props.name.lastIndexOf(".")
	const tail = Math.min(extension > 0 ? props.name.length - extension + 4 : 8, 10)
	let at = props.name.length > 24 ? props.name.length - tail : props.name.length
	// An end that starts with a space reads as a gap after the ellipsis.
	while (at > 0 && props.name[at] === " ") at--
	return at
})
</script>

<template>
	<span class="flex min-w-0 max-w-full text-left text-base text-ink-gray-8" :title="name">
		<span class="truncate whitespace-pre">{{ name.slice(0, cut) }}</span>
		<span class="shrink-0 whitespace-pre">{{ name.slice(cut) }}</span>
	</span>
</template>
