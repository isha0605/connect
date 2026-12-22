<script setup>
// A list's quick filter: it shows the field's name until something is picked, then the value with
// an x that clears it. The options hold only real values, so there is no "Any" row.
import { computed, ref } from "vue"
import { Select } from "frappe-ui"

const props = defineProps({
	label: { type: String, required: true },
	// [{ label, value, icon }]
	options: { type: Array, default: () => [] },
	modelValue: { type: String, default: "" },
})
const emit = defineEmits(["update:modelValue"])

const select = ref(null)
const hasValue = computed(() => Boolean(props.modelValue))

function clear() {
	emit("update:modelValue", "")
	select.value?.focus()
}
</script>

<template>
	<div class="relative">
		<Select
			ref="select"
			class="w-full"
			side="bottom"
			:aria-label="label"
			:placeholder="label"
			:model-value="modelValue || null"
			:options="options"
			@update:model-value="emit('update:modelValue', $event || '')"
		>
			<!-- Holds the chevron's place, so the width stays the same when the x replaces it. -->
			<template v-if="hasValue" #suffix>
				<span class="ml-auto size-4 shrink-0" aria-hidden="true" />
			</template>
		</Select>
		<!-- Beside the trigger, not inside it: a button can't hold another button. -->
		<button
			v-if="hasValue"
			type="button"
			class="absolute right-1.5 top-1/2 grid size-5 -translate-y-1/2 place-items-center rounded-[5px] text-ink-gray-5 hover:text-ink-gray-8 focus-visible:ring-0 focus-visible:focus-ring"
			:aria-label="`Clear ${label}`"
			@click="clear"
		>
			<span class="lucide-x size-4" aria-hidden="true" />
		</button>
	</div>
</template>
