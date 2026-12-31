<script setup>
// The Starter Packs on a deal, shown by name in the side panel and picked from a list grouped by
// app. Packs that replace each other are radios, the rest are checkboxes.
import { computed, ref, useId } from "vue"
import { Checkbox, Popover, Radio, RadioGroup } from "frappe-ui"
import { addPack, packsByApp } from "@app/utils/packBasket"

const props = defineProps({
	modelValue: { type: Array, default: () => [] },
	// [{ label, value }]
	options: { type: Array, default: () => [] },
	// Given in a form, where it looks like the other fields. Without it, a side panel value.
	label: { type: String, default: "" },
	// What an empty field reads.
	placeholder: { type: String, default: "Select packs" },
	error: { type: String, default: "" },
})
const emit = defineEmits(["update:modelValue"])
const id = useId()

const groups = computed(() => packsByApp(props.options))
const isPicked = (key) => props.modelValue.includes(key)
const pickedIn = (group) => group.packs.find((pack) => isPicked(pack.value))?.value || ""

const add = (key) => emit("update:modelValue", addPack(props.modelValue, key))
const remove = (key) => emit("update:modelValue", props.modelValue.filter((picked) => picked !== key))

// A radio can't be cleared by itself, but a deal may need no pack from this app.
function clearPicked(event, key) {
	if (!isPicked(key)) return
	event.stopImmediatePropagation()
	remove(key)
}

// In the catalog's order, as the deal's activity lists them.
const names = computed(() => props.options.filter((option) => isPicked(option.value)).map((option) => option.label))

// Each pack is a 20px line, so the field grows as packs are ticked. The offset takes that back, so
// a list open below the field stays still under the pointer. One open above it doesn't move.
const LINE_HEIGHT = 20
// A form field has the width for one line; the side panel takes one for each pack.
const shownLines = computed(() => (props.label && names.value.length ? [names.value.join(", ")] : names.value))
const lines = computed(() => Math.max(shownLines.value.length, 1))
const linesWhenOpened = ref(1)
const popover = ref(null)
const offset = computed(() => {
	const grownBy = (lines.value - linesWhenOpened.value) * LINE_HEIGHT
	const opensUp = popover.value?.contentEl?.dataset.side === "top"
	return opensUp ? 4 : 4 - grownBy
})

// Blank while a deal that has packs waits for their names.
const emptyText = computed(() => (props.modelValue.length ? "" : props.placeholder))
</script>

<template>
	<div class="min-w-0" :class="label && 'space-y-1.5'">
	<label v-if="label" :for="id" class="block text-sm leading-tighter text-ink-gray-5">{{ label }}</label>
	<Popover ref="popover" match-trigger-width :offset="offset" @open="linesWhenOpened = lines">
		<template #trigger="{ open }">
			<button
				:id="id"
				type="button"
				:aria-label="`${label || 'Packs'}: ${names.join(', ') || emptyText}`"
				class="flex min-h-7 w-full items-start gap-2 rounded-4 px-[9px] py-1 text-left text-base leading-5 text-ink-gray-7 transition-colors"
				:class="[
					label ? 'bg-surface-gray-2 hover:bg-surface-gray-3 focus-visible:focus-ring' : 'hover:bg-surface-gray-3 focus-visible:bg-surface-gray-3 focus-visible:outline-none',
					open && 'bg-surface-gray-3',
				]"
			>
				<span v-if="names.length" class="min-w-0 flex-1">
					<span v-for="(line, index) in shownLines" :key="line" class="block" :class="label && 'truncate'">
						{{ line }}{{ index < shownLines.length - 1 ? "," : "" }}
					</span>
				</span>
				<span v-else class="min-w-0 flex-1 text-ink-gray-4">{{ emptyText }}</span>
				<span class="lucide-chevron-down mt-0.5 size-4 shrink-0 text-ink-gray-4" aria-hidden="true" />
			</button>
		</template>

		<div class="p-1">
			<p v-if="!groups.length" class="px-1.5 py-1.5 text-base text-ink-gray-5">No packs found</p>
			<div v-for="group in groups" :key="group.app" role="group" :aria-label="group.app">
				<div class="flex h-7 items-center px-1.5 text-sm-medium text-ink-gray-4" aria-hidden="true">{{ group.app }}</div>
				<RadioGroup v-if="group.pickOne" padded :aria-label="group.app" :model-value="pickedIn(group)" @update:model-value="add">
					<Radio
						v-for="pack in group.packs"
						:key="pack.value"
						:value="pack.value"
						:label="pack.label"
						@click.capture="clearPicked($event, pack.value)"
					/>
				</RadioGroup>
				<template v-else>
					<Checkbox
						v-for="pack in group.packs"
						:key="pack.value"
						padded
						class="w-full"
						:label="pack.label"
						:model-value="isPicked(pack.value)"
						@update:model-value="(ticked) => (ticked ? add(pack.value) : remove(pack.value))"
					/>
				</template>
			</div>
		</div>
	</Popover>
	<p v-if="error" class="whitespace-pre-line text-p-sm text-ink-red-5" role="alert">{{ error }}</p>
	</div>
</template>
