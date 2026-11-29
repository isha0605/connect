<script setup>
// An empty marker a page places after a list: when the visitor scrolls it near the bottom of the
// screen, it calls `load`, so the next rows arrive before the visitor reaches the end.
import { onBeforeUnmount, onMounted, ref, watch } from "vue"

const props = defineProps({
	load: { type: Function, required: true },
	// True while rows are loading or when the list has no more rows.
	disabled: { type: Boolean, default: false },
})

// Starts loading this far before the marker scrolls into view.
const LOAD_AHEAD = "400px"

const marker = ref(null)
let observer = null

onMounted(() => {
	observer = new IntersectionObserver(
		([entry]) => {
			if (entry.isIntersecting && !props.disabled) props.load()
		},
		{ rootMargin: `0px 0px ${LOAD_AHEAD} 0px` },
	)
	observer.observe(marker.value)
})

// After a load the new rows push the marker down, so the last reading is stale. Observing again
// once the rows are drawn reports where the marker is now, and a short page keeps loading.
watch(
	() => props.disabled,
	(disabled) => {
		if (disabled) return
		observer.unobserve(marker.value)
		observer.observe(marker.value)
	},
	{ flush: "post" },
)

onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
	<div ref="marker" class="load-more-sentinel" aria-hidden="true" />
</template>

<style scoped>
.load-more-sentinel {
	width: 100%;
	height: 1px;
}
</style>
