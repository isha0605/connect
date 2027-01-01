<script setup>
// The Starter Packs on a lead, customer or deal, shown in the side panel as the first pack's name
// and how many more, and picked from a list grouped by app. Packs that replace each other are
// radios, the rest are checkboxes.
import { computed } from "vue"
import { Checkbox, Popover, Radio, RadioGroup } from "frappe-ui"
import MoreValues from "./MoreValues.vue"
import { addPack, packsByApp } from "@app/utils/packBasket"

const props = defineProps({
	modelValue: { type: Array, default: () => [] },
	// [{ label, value }]
	options: { type: Array, default: () => [] },
	// A closed lead shows its packs without the list.
	readonly: { type: Boolean, default: false },
})
const emit = defineEmits(["update:modelValue"])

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

// In the catalog's order, as the activity lists them.
const names = computed(() => props.options.filter((option) => isPicked(option.value)).map((option) => option.label))
const more = computed(() => (names.value.length > 1 ? `+${names.value.length - 1}` : ""))

// Blank while a record that has packs waits for their names.
const emptyText = computed(() => (props.modelValue.length ? "" : "Select packs"))
</script>

<template>
	<div v-if="readonly" class="flex min-w-0 items-center gap-1 px-2">
		<span class="truncate">{{ names[0] || (modelValue.length ? "" : "—") }}</span>
		<MoreValues v-if="more" :more="more" :rest="names.slice(1).join('\n')" label="packs" />
	</div>
	<Popover v-else match-trigger-width>
		<template #trigger="{ open }">
			<button
				type="button"
				:aria-label="`Packs: ${names.join(', ') || emptyText}`"
				class="flex min-h-7 w-full min-w-0 items-center gap-2 rounded-4 px-[9px] text-left text-base text-ink-gray-7 transition-colors hover:bg-surface-gray-3 focus-visible:bg-surface-gray-3 focus-visible:outline-none"
				:class="open && 'bg-surface-gray-3'"
			>
				<span v-if="names.length" class="flex min-w-0 flex-1 gap-1.5">
					<span class="truncate">{{ names[0] }}</span>
					<span v-if="more" class="shrink-0 text-ink-gray-6">{{ more }}</span>
				</span>
				<span v-else class="min-w-0 flex-1 text-ink-gray-4">{{ emptyText }}</span>
				<!-- A pack's name, "+1" and the chevron don't fit the panel together. -->
				<span v-if="!more" class="lucide-chevron-down size-4 shrink-0 text-ink-gray-4" aria-hidden="true" />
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
</template>
