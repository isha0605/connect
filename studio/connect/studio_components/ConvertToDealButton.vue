<script setup>
// A lead's Convert to deal: the header button and its confirm dialog. As on Frappe CRM, a lead
// that was turned down can't be converted until it is reopened.
import { computed, ref, watch } from "vue"
import { Button, Dialog, ErrorMessage, Tooltip } from "frappe-ui"

const props = defineProps({
	// The lead's stage.
	stage: { type: String, default: "" },
	// Makes the deal. It resolves once the page has moved on, and rejects with why it couldn't.
	convert: { type: Function, required: true },
})

const open = ref(false)
const busy = ref(false)
const error = ref("")
const blocked = computed(() => ["Unqualified", "Junk"].includes(props.stage))
watch(open, () => (error.value = ""))

async function confirm() {
	busy.value = true
	error.value = ""
	try {
		await props.convert()
		open.value = false
	} catch (failure) {
		error.value = failure?.messages?.[0] || "Couldn't convert the lead. Try again."
	} finally {
		busy.value = false
	}
}
</script>

<template>
	<Tooltip :disabled="!blocked" text="Change the stage to convert it">
		<!-- A disabled button gets no pointer events, so the wrapper carries the tooltip and focus. -->
		<span class="blocked-wrap inline-flex rounded-4" :tabindex="blocked ? 0 : undefined">
			<Button variant="solid" aria-label="Convert to deal" :disabled="blocked" @click="open = true">
				<!-- Shorter on phones, so the lead's title keeps its room. -->
				<span class="sm:hidden">Convert</span>
				<span class="hidden sm:inline">Convert to deal</span>
			</Button>
		</span>
	</Tooltip>
	<Dialog v-model:open="open" title="Convert to deal?" size="sm">
		<template #default>
			<!-- A line for each sentence, so neither breaks mid-thought. -->
			<p class="text-pretty text-p-base text-ink-gray-7">
				Follow-ups, notes and files move to the deal.<br />You can’t undo this.
			</p>
			<ErrorMessage class="mt-3" :message="error" />
			<div class="mt-6 flex justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button variant="solid" label="Convert to deal" :loading="busy" @click="confirm" />
			</div>
		</template>
	</Dialog>
</template>

<style scoped>
.blocked-wrap:focus-visible {
	outline: var(--focus-outline-default);
}
</style>
