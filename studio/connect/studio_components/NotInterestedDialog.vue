<script setup>
// Say Not interested with one or more reasons and an optional note. The customer uses it on a
// quote and the partner on a brief; the page that opens it makes the call on `confirm`.
import { ref, watch } from "vue"
import { Button, Dialog, Textarea } from "frappe-ui"

const props = defineProps({
	// Whether the dialog is open (v-model).
	modelValue: { type: Boolean, default: false },
	title: { type: String, default: "Not interested?" },
	// Who is told and what happens, shown above the reasons.
	description: { type: String, default: "" },
	// The reasons to pick from, in the order the server lists them.
	reasons: { type: Array, default: () => [] },
	notePlaceholder: { type: String, default: "Add a note (optional)" },
	// The server's limit for the note.
	noteLimit: { type: Number, default: 300 },
	loading: { type: Boolean, default: false },
})
// `confirm` carries { reasons, note }; the page closes the dialog once its call succeeds.
const emit = defineEmits(["update:modelValue", "confirm"])

const picked = ref([])
const note = ref("")

watch(
	() => props.modelValue,
	(open) => {
		if (!open) return
		picked.value = []
		note.value = ""
	},
)

function toggle(reason) {
	picked.value = picked.value.includes(reason)
		? picked.value.filter((value) => value !== reason)
		: [...picked.value, reason]
}

function confirm() {
	if (!picked.value.length || props.loading) return
	emit("confirm", { reasons: [...picked.value], note: note.value.trim() })
}

const close = () => emit("update:modelValue", false)
</script>

<template>
	<Dialog :open="modelValue" :title="title" size="lg" @update:open="(open) => emit('update:modelValue', open)">
		<template #default>
			<div class="flex flex-col gap-6">
				<p v-if="description" class="text-p-base text-ink-gray-6">{{ description }}</p>
				<div class="flex flex-wrap gap-2" role="group" aria-label="Reasons">
					<Button
						v-for="reason in reasons"
						:key="reason"
						:label="reason"
						:variant="picked.includes(reason) ? 'solid' : 'subtle'"
						:aria-pressed="picked.includes(reason)"
						@click="toggle(reason)"
					>
						<template #prefix>
							<span :class="picked.includes(reason) ? 'lucide-check' : 'lucide-plus'" class="size-4" aria-hidden="true" />
						</template>
					</Button>
				</div>
				<Textarea v-model="note" :rows="3" :maxlength="noteLimit" :placeholder="notePlaceholder" :aria-label="notePlaceholder" />
			</div>
		</template>

		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" variant="subtle" @click="close" />
				<Button
					label="Not interested"
					variant="solid"
					theme="red"
					:disabled="!picked.length"
					:loading="loading"
					@click="confirm"
				/>
			</div>
		</template>
	</Dialog>
</template>
