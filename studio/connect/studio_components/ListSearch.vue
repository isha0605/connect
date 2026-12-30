<script setup>
// A list's search field. The browser draws its own blue x in a search field, so this hides that
// one and shows the same x as the quick filters beside it.
import { ref } from "vue"
import { TextInput } from "frappe-ui"

defineProps({
	modelValue: { type: String, default: "" },
	placeholder: { type: String, default: "Search" },
})
const emit = defineEmits(["update:modelValue"])

const input = ref(null)

function clear() {
	emit("update:modelValue", "")
	input.value?.focus()
}
</script>

<template>
	<div class="relative">
		<TextInput
			ref="input"
			class="connect-list-search w-full"
			type="search"
			:placeholder="placeholder"
			:aria-label="placeholder"
			:model-value="modelValue"
			@update:model-value="emit('update:modelValue', $event || '')"
		>
			<template #prefix>
				<span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" />
			</template>
			<!-- Keeps the text clear of the x. -->
			<template v-if="modelValue" #suffix>
				<span class="size-4" aria-hidden="true" />
			</template>
		</TextInput>
		<button
			v-if="modelValue"
			type="button"
			class="absolute right-1.5 top-1/2 grid size-5 -translate-y-1/2 place-items-center rounded-[5px] text-ink-gray-5 hover:text-ink-gray-8 focus-visible:ring-0 focus-visible:focus-ring"
			aria-label="Clear search"
			@click="clear"
		>
			<span class="lucide-x size-4" aria-hidden="true" />
		</button>
	</div>
</template>

<style>
.connect-list-search input::-webkit-search-cancel-button,
input.connect-list-search::-webkit-search-cancel-button {
	display: none;
}
</style>
