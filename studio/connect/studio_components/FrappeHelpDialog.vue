<script setup>
// Ask Frappe for help with a lead, deal or customer: who the request goes to, what kind of help,
// and an optional note. The page that opens it sends the request on `send`.
import { ref, watch } from "vue"
import { Avatar, Button, Dialog, Textarea } from "frappe-ui"

const props = defineProps({
	// Whether the dialog is open (v-model).
	modelValue: { type: Boolean, default: false },
	title: { type: String, default: "Get help" },
	// The record's Frappe owner's name; with none, the request goes to Frappe's sales team.
	ownerName: { type: String, default: "" },
	// What the partner can ask for, in order.
	types: { type: Array, default: () => [] },
	loading: { type: Boolean, default: false },
})
// `send` carries { type, note }; the page closes the dialog once the request is sent.
const emit = defineEmits(["update:modelValue", "send"])

const picked = ref("")
const note = ref("")
const typeError = ref("")

watch(
	() => props.modelValue,
	(open) => {
		if (!open) return
		picked.value = ""
		note.value = ""
		typeError.value = ""
	},
)

function pick(type) {
	picked.value = type
	typeError.value = ""
}

function send() {
	if (props.loading) return
	if (!picked.value) {
		typeError.value = "Pick what you need"
		return
	}
	emit("send", { type: picked.value, note: note.value.trim() })
}
</script>

<template>
	<Dialog :open="modelValue" :title="title" size="sm" @update:open="(open) => emit('update:modelValue', open)">
		<template #default>
			<div class="flex flex-col gap-1.5">
				<span class="text-sm text-ink-gray-6">Goes to</span>
				<div class="flex h-7 items-center gap-2 text-base text-ink-gray-8">
					<Avatar v-if="ownerName" :label="ownerName" size="sm" />
					<span v-else class="lucide-users size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
					<span class="truncate">{{ ownerName || "Frappe's sales team" }}</span>
				</div>
			</div>

			<div class="mt-5 flex flex-col gap-1.5">
				<span id="connect-help-type-label" class="text-sm text-ink-gray-6">What do you need?</span>
				<div class="flex flex-wrap gap-2" role="radiogroup" aria-labelledby="connect-help-type-label" aria-required="true">
					<Button
						v-for="type in types"
						:key="type"
						:variant="picked === type ? 'subtle' : 'outline'"
						size="sm"
						role="radio"
						:aria-checked="picked === type"
						:class="picked === type ? 'border border-transparent' : ''"
						@click="pick(type)"
					>
						{{ type }}
					</Button>
				</div>
				<!-- A fixed line for the error, so the centered dialog doesn't move when it appears. -->
				<div class="h-5">
					<p v-if="typeError" role="alert" class="text-p-sm text-ink-red-5">{{ typeError }}</p>
				</div>
			</div>

			<div class="mt-1">
				<Textarea v-model="note" label="Note (optional)" :rows="3" />
			</div>

			<Button class="mt-6 w-full" variant="solid" label="Send request" :loading="loading" @click="send" />
		</template>
	</Dialog>
</template>

