<script setup>
// Say Not interested with one or more reasons and an optional note (Pragati's NotInterestedDialog).
// The customer uses it on a quote and the partner on a brief; the page that opens it makes the
// call on `confirm`.
import { ref, watch } from "vue"
import { Button, Dialog, FormLabel, Textarea } from "frappe-ui"

const props = defineProps({
	// Whether the dialog is open (v-model).
	modelValue: { type: Boolean, default: false },
	title: { type: String, default: "Not interested" },
	// The confirm button's label.
	confirmLabel: { type: String, default: "Not interested" },
	// Who is told and what happens, shown above the reasons.
	description: { type: String, default: "" },
	// The reasons to pick from, in the order the server lists them.
	reasons: { type: Array, default: () => [] },
	noteLabel: { type: String, default: "Note to them (optional)" },
	notePlaceholder: { type: String, default: "Anything else they should know" },
	// The server's limit for the note; 0 for none.
	noteLimit: { type: Number, default: 300 },
	loading: { type: Boolean, default: false },
	// A label over the reasons, marked required.
	reasonsLabel: { type: String, default: "" },
	// A red confirm with an outline Cancel, for a decline that can't be taken back.
	isDestructive: { type: Boolean, default: false },
})
// `confirm` carries { reasons, note }; the page closes the dialog once its call succeeds.
const emit = defineEmits(["update:modelValue", "confirm"])

const picked = ref([])
const note = ref("")
const reasonError = ref("")

watch(
	() => props.modelValue,
	(open) => {
		if (!open) return
		picked.value = []
		note.value = ""
		reasonError.value = ""
	},
)

function toggle(reason) {
	picked.value = picked.value.includes(reason)
		? picked.value.filter((value) => value !== reason)
		: [...picked.value, reason]
	reasonError.value = ""
}

// The server needs at least one reason: the other side is told why.
function confirm() {
	if (props.loading) return
	if (!picked.value.length) {
		reasonError.value = "Pick a reason"
		return
	}
	emit("confirm", { reasons: [...picked.value], note: note.value.trim() })
}

const close = () => emit("update:modelValue", false)
</script>

<template>
	<Dialog :open="modelValue" :title="title" size="md" @update:open="(open) => emit('update:modelValue', open)">
		<template #default>
			<p v-if="description" class="mb-4 text-p-base text-ink-gray-6">{{ description }}</p>
			<!-- Chips: outline to pick, subtle once picked, a plus turning into a check. -->
			<FormLabel v-if="reasonsLabel" :label="reasonsLabel" required class="mb-1.5" />
			<div class="flex flex-wrap gap-2" role="group" :aria-label="reasonsLabel || 'Reasons'" aria-required="true">
				<Button
					v-for="reason in reasons"
					:key="reason"
					:variant="picked.includes(reason) ? 'subtle' : 'outline'"
					size="sm"
					:aria-pressed="picked.includes(reason)"
					:class="picked.includes(reason) ? 'border border-transparent' : ''"
					@click="toggle(reason)"
				>
					<template #prefix>
						<span :class="picked.includes(reason) ? 'lucide-check' : 'lucide-plus'" class="size-3.5" aria-hidden="true" />
					</template>
					{{ reason }}
				</Button>
			</div>
			<!-- A fixed line for the error, so the centered dialog doesn't move when it appears. -->
			<div class="mt-2 h-5">
				<!-- The red a field's own error uses, as in the quote dialog; frappe-ui's ErrorMessage uses another. -->
				<p v-if="reasonError" role="alert" class="whitespace-pre-line text-p-sm text-ink-red-5">{{ reasonError }}</p>
			</div>

			<!-- One line that grows with what's typed, up to five, then scrolls. The count sits on the
			     label's line once there's something to count, so it never pushes the buttons down. -->
			<div class="mt-2">
				<div class="mb-1.5 flex h-4 items-center justify-between gap-2">
					<label for="connect-not-interested-note" class="text-sm leading-tighter text-ink-gray-6">{{ noteLabel }}</label>
					<span v-if="note && noteLimit" class="text-xs tabular-nums text-ink-gray-5">{{ note.length }}/{{ noteLimit }}</span>
				</div>
				<Textarea
					id="connect-not-interested-note"
					v-model="note"
					class="connect-note"
					:rows="1"
					:maxlength="noteLimit || undefined"
					:placeholder="notePlaceholder"
				/>
			</div>

			<div class="mt-6 flex justify-end gap-2">
				<Button :variant="isDestructive ? 'outline' : 'subtle'" label="Cancel" @click="close" />
				<Button
					variant="solid"
					:theme="isDestructive ? 'red' : 'gray'"
					:label="confirmLabel"
					:loading="loading"
					@click="confirm"
				/>
			</div>
		</template>
	</Dialog>
</template>

<!-- Not scoped: frappe-ui's Textarea puts the class on the <textarea> it renders. -->
<style>
textarea.connect-note {
	field-sizing: content;
	min-height: 0;
	max-height: calc(5lh + 1rem);
	resize: none;
}
</style>
