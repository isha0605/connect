<script setup lang="ts">
// The "+2" after a field's first value. The rest show on hover, keyboard focus or tap: a frappe-ui
// Tooltip never opens on a touch screen, so this is a Popover that looks like one.
import { Popover } from "frappe-ui"
import { computed, ref } from "vue"

interface MoreValuesProps {
	// "+2"
	more?: string
	// The values behind it, one per line.
	rest?: string
	// What the values are, for screen readers.
	label?: string
}

const props = defineProps<MoreValuesProps>()

const open = ref(false)
const accessibleName = computed(() => `${props.more} ${props.label}: ${(props.rest || "").split("\n").join(", ")}`)

// Leaves time to move the pointer from the "+2" onto the list, so it can be read or selected.
const CLOSE_DELAY_MS = 150
let closeTimer: ReturnType<typeof setTimeout> | undefined

function onEnter(event: PointerEvent) {
	if (event.pointerType !== "mouse") return
	clearTimeout(closeTimer)
	open.value = true
}

function onLeave(event: PointerEvent) {
	if (event.pointerType !== "mouse") return
	closeTimer = setTimeout(() => (open.value = false), CLOSE_DELAY_MS)
}

function onFocus(event: FocusEvent) {
	if ((event.target as HTMLElement).matches(":focus-visible")) open.value = true
}

// A mouse already opened it by hovering, so a click there leaves it open.
function onClick(event: MouseEvent) {
	const byMouse = (event as PointerEvent).pointerType === "mouse"
	open.value = byMouse || !open.value
}
</script>

<template>
	<Popover v-model:open="open" trigger="manual" side="top" align="center" :auto-focus="false" bare>
		<template #trigger>
			<button
				type="button"
				class="group/more flex h-7 shrink-0 items-center rounded-4 focus-visible:focus-ring"
				:aria-label="accessibleName"
				@pointerenter="onEnter"
				@pointerleave="onLeave"
				@focus="onFocus"
				@blur="open = false"
				@click="onClick"
			>
				<span class="rounded-2 px-1 text-base text-ink-gray-6 transition-colors group-hover/more:bg-surface-gray-3">
					{{ more }}
				</span>
			</button>
		</template>
		<div
			class="whitespace-pre-line rounded-4 bg-surface-gray-10 px-2 py-1 text-p-xs text-ink-base shadow-xl"
			@pointerenter="onEnter"
			@pointerleave="onLeave"
		>{{ rest }}</div>
	</Popover>
</template>
