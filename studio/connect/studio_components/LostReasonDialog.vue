<script setup>
// Ask why a record is closed without a win: one reason, and a note. "Other" says nothing by
// itself, so it needs the note.
import { ref, watch } from "vue"
import { Button, Dialog, Radio, RadioGroup, Textarea } from "frappe-ui"

const props = defineProps({
	// Whether the dialog is open (v-model).
	modelValue: { type: Boolean, default: false },
	// The question, such as "Why was this deal lost?".
	title: { type: String, default: "" },
	// [{ label, value }], in order.
	reasons: { type: Array, default: () => [] },
	confirmLabel: { type: String, default: "Mark as lost" },
	// Off where the record stores no note: the reason is then all it asks.
	hasNote: { type: Boolean, default: true },
	loading: { type: Boolean, default: false },
})
// `confirm` carries { reason, note }; the page closes the dialog once it is saved. `closed` fires
// when it has gone, for the page to put focus back.
const emit = defineEmits(["update:modelValue", "confirm", "closed"])

const NEEDS_NOTE = "Other"

const reason = ref("")
const note = ref("")
const reasonError = ref("")
const noteError = ref("")

watch(
	() => props.modelValue,
	(open) => {
		if (!open) return
		reason.value = ""
		note.value = ""
		reasonError.value = ""
		noteError.value = ""
	},
)

watch(reason, () => {
	reasonError.value = ""
	noteError.value = ""
})
watch(note, () => (noteError.value = ""))

function confirm() {
	if (props.loading) return
	const text = note.value.trim()
	if (!reason.value) reasonError.value = "Pick a reason"
	else if (props.hasNote && reason.value === NEEDS_NOTE && !text) noteError.value = "Add a note"
	else emit("confirm", { reason: reason.value, note: text })
}
</script>

<template>
	<Dialog
		:open="modelValue"
		:title="title"
		size="md"
		@update:open="(open) => emit('update:modelValue', open)"
		@after-leave="emit('closed')"
	>
		<template #default>
			<!-- The rows' own 6px sides go into the dialog's padding, so the circles line up with the title. -->
			<RadioGroup v-model="reason" padded required class="lost-reasons -mx-1.5" :aria-label="title">
				<Radio v-for="option in reasons" :key="option.value" :label="option.label" :value="option.value" />
			</RadioGroup>
			<!-- A fixed line for each error, so the centered dialog doesn't move when one appears. -->
			<div class="h-5">
				<p v-if="reasonError" role="alert" class="text-p-sm text-ink-red-5">{{ reasonError }}</p>
			</div>

			<template v-if="hasNote">
				<Textarea
					v-model="note"
					label="Note"
					:required="reason === NEEDS_NOTE"
					:aria-invalid="Boolean(noteError)"
					:aria-describedby="noteError ? 'connect-lost-note-error' : undefined"
					:rows="3"
				/>
				<div class="h-5">
					<p v-if="noteError" id="connect-lost-note-error" role="alert" class="text-p-sm text-ink-red-5">{{ noteError }}</p>
				</div>
			</template>

			<Button class="mt-1 w-full" variant="solid" :label="confirmLabel" :loading="loading" @click="confirm" />
		</template>
	</Dialog>
</template>

<style scoped>
/* frappe-ui's Radio turns its own focus ring off. */
.lost-reasons :deep([role="radio"]:focus-visible) {
	outline: var(--focus-outline-default);
}
</style>
