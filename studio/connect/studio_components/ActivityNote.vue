<script setup lang="ts">
// What someone wrote with a change, such as why a deal was lost, under its line in the Activity.
// Two lines show at first; "Show more" appears only when there is more to read.
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue"

const props = defineProps<{ text?: string }>()

const paragraph = ref<HTMLElement | null>(null)
const isOpen = ref(false)
const isLong = ref(false)

// Open text has nothing hidden to measure, so the last answer stands until it is closed.
function measure() {
	const element = paragraph.value
	if (element && !isOpen.value) isLong.value = element.scrollHeight > element.clientHeight + 1
}

let observer: ResizeObserver | null = null
onMounted(() => {
	observer = new ResizeObserver(measure)
	if (paragraph.value) observer.observe(paragraph.value)
})
onBeforeUnmount(() => observer?.disconnect())
watch([() => props.text, isOpen], () => nextTick(measure))
</script>

<template>
	<div class="mt-1 max-w-xl text-p-sm text-ink-gray-5">
		<p ref="paragraph" class="whitespace-pre-wrap [overflow-wrap:anywhere]" :class="{ 'line-clamp-2': !isOpen }">{{ text }}</p>
		<button
			v-if="isLong"
			type="button"
			class="mt-1 rounded-2 text-ink-gray-8 hover:underline focus-visible:focus-ring"
			:aria-expanded="isOpen"
			@click="isOpen = !isOpen"
		>
			{{ isOpen ? "Show less" : "Show more" }}
		</button>
	</div>
</template>
