<script setup lang="ts">
// Confirm a deal's value, hosting and expected close as it moves to a stage that needs them, and ask
// for the hosting's reason and cost, which can stay empty. It opens every time, filled in with what's
// saved, so the partner can check them.
import { Button, DatePicker, Dialog, Select, Textarea, TextInput } from "frappe-ui"
import { computed, reactive, ref, watch } from "vue"
import { amountProblem, blockNonNumbers, parseNumber } from "@app/utils/dataFields"
import { HOSTING_OPTIONS, HOSTING_REASONS, NOT_ON_CLOUD, OTHER_REASON } from "@app/utils/dealData"
import { currencySymbol, formatAmount } from "@app/utils/money"
import { dealStageColor } from "@app/utils/partnerDeals"

interface StageMoveDialogProps {
	// Whether the dialog is open (v-model).
	modelValue?: boolean
	// The stage the deal is in, and the one it moves to.
	currentStage?: string
	stage?: string
	dealValue?: string | number
	hosting?: string
	hostingReason?: string
	hostingReasonNote?: string
	hostingCost?: string | number
	currency?: string
	notOnCloudReason?: string
	expectedClose?: string
	loading?: boolean
}

const props = defineProps<StageMoveDialogProps>()
// `confirm` carries { dealValue, hosting, hostingReason, hostingReasonNote, hostingCost, notOnCloudReason,
// expectedClose }; the page closes the dialog once it is saved. `closed` fires when it has gone, for the page to put focus back.
const emit = defineEmits(["update:modelValue", "confirm", "closed"])

const form = reactive({ dealValue: "", hosting: "", hostingReason: "", hostingReasonNote: "", hostingCost: "", notOnCloudReason: "", expectedClose: "" })
const errors = reactive({ dealValue: "", hosting: "", hostingCost: "", notOnCloudReason: "", expectedClose: "" })

// Kept from when the dialog opened: saving changes the deal's stage while the dialog is still closing.
const fromStage = ref("")
const stages = computed(() => [fromStage.value, props.stage || ""])

const isNotOnCloud = computed(() => form.hosting === NOT_ON_CLOUD)
const isOtherReason = computed(() => !isNotOnCloud.value && form.hostingReason === OTHER_REASON)

watch(
	() => props.modelValue,
	(open) => {
		if (!open) return
		fromStage.value = props.currentStage || ""
		Object.assign(form, {
			dealValue: props.dealValue ? formatAmount(props.dealValue, props.currency) : "",
			hosting: props.hosting || "",
			hostingReason: props.hostingReason || "",
			hostingReasonNote: props.hostingReasonNote || "",
			hostingCost: props.hostingCost ? formatAmount(props.hostingCost, props.currency) : "",
			notOnCloudReason: props.notOnCloudReason || "",
			expectedClose: props.expectedClose || "",
		})
		Object.assign(errors, { dealValue: "", hosting: "", hostingCost: "", notOnCloudReason: "", expectedClose: "" })
	},
	{ immediate: true },
)
watch(() => form.dealValue, () => (errors.dealValue = ""))
watch(() => form.hosting, () => Object.assign(errors, { hosting: "", notOnCloudReason: "" }))
watch(() => form.hostingCost, () => (errors.hostingCost = ""))
watch(() => form.notOnCloudReason, () => (errors.notOnCloudReason = ""))
watch(() => form.expectedClose, () => (errors.expectedClose = ""))

// A reason given for one hosting doesn't carry over to another.
function pickHosting(value: string) {
	if (value === form.hosting) return
	form.hosting = value
	form.hostingReason = ""
	form.hostingReasonNote = ""
}

function confirm() {
	if (props.loading) return
	const notOnCloudReason = isNotOnCloud.value ? form.notOnCloudReason.trim() : ""
	const dealValue = parseNumber(form.dealValue)
	errors.dealValue = amountProblem(form.dealValue, props.currency) || (dealValue ? "" : "Enter the deal value")
	errors.hosting = form.hosting ? "" : "Select hosting"
	errors.hostingCost = isNotOnCloud.value ? "" : amountProblem(form.hostingCost, props.currency)
	errors.notOnCloudReason = isNotOnCloud.value && !notOnCloudReason ? "Add a reason" : ""
	errors.expectedClose = form.expectedClose ? "" : "Pick a date"
	if (Object.values(errors).some(Boolean)) return
	emit("confirm", {
		dealValue,
		hosting: form.hosting,
		hostingReason: isNotOnCloud.value ? "" : form.hostingReason,
		hostingReasonNote: isOtherReason.value ? form.hostingReasonNote.trim() : "",
		// Kept, out of sight, for when the hosting goes back to Frappe Cloud.
		hostingCost: isNotOnCloud.value ? props.hostingCost || "" : parseNumber(form.hostingCost),
		notOnCloudReason,
		expectedClose: form.expectedClose,
	})
}
</script>

<template>
	<Dialog
		:open="modelValue"
		title="Update stage"
		size="md"
		@update:open="(open) => emit('update:modelValue', open)"
		@after-leave="emit('closed')"
	>
		<template #default>
			<div class="space-y-4">
				<!-- Pulled up under the title, into the header's bottom margin. -->
				<p class="-mt-4 pb-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-base">
					<template v-for="(name, index) in stages" :key="index">
						<template v-if="index">
							<span class="lucide-arrow-right size-4 text-ink-gray-5" aria-hidden="true" />
							<span class="sr-only">to</span>
						</template>
						<span class="flex items-center gap-2" :class="index ? 'text-ink-gray-8' : 'text-ink-gray-6'">
							<span class="size-2 rounded-full" :style="{ background: dealStageColor(name) }" aria-hidden="true" />
							{{ name }}
						</span>
					</template>
				</p>
				<TextInput v-model="form.dealValue" label="Deal value" required inputmode="decimal" :spellcheck="false" @beforeinput="blockNonNumbers" :error="errors.dealValue">
					<template #prefix>
						<span class="text-base text-ink-gray-5">{{ currencySymbol(currency) }}</span>
					</template>
				</TextInput>
				<DatePicker
					class="w-full"
					label="Expected close"
					required
					placeholder="Pick a date"
					format="MMM D, YYYY"
					:model-value="form.expectedClose"
					:error="errors.expectedClose"
					@update:model-value="(value) => (form.expectedClose = value || '')"
				/>
				<Select
					class="w-full"
					label="Proposed hosting"
					required
					placeholder="Select hosting"
					:options="HOSTING_OPTIONS"
					:model-value="form.hosting || null"
					:error="errors.hosting"
					@update:model-value="pickHosting"
				/>
				<TextInput v-if="isNotOnCloud" v-model="form.notOnCloudReason" label="Reason for not using Frappe Cloud" required :error="errors.notOnCloudReason" />
				<template v-if="!isNotOnCloud">
					<TextInput v-model="form.hostingCost" label="Hosting cost per month" inputmode="decimal" :spellcheck="false" @beforeinput="blockNonNumbers" :error="errors.hostingCost">
						<template #prefix>
							<span class="text-base text-ink-gray-5">{{ currencySymbol(currency) }}</span>
						</template>
					</TextInput>
					<Select
						class="w-full"
						label="Reason for hosting choice"
						placeholder="Select a reason"
						:options="HOSTING_REASONS"
						:model-value="form.hostingReason || null"
						@update:model-value="(value) => (form.hostingReason = String(value))"
					/>
					<Textarea v-if="isOtherReason" v-model="form.hostingReasonNote" label="Describe the reason" :rows="3" />
				</template>
				<Button class="w-full" variant="solid" label="Save" :loading="loading" @click="confirm" />
			</div>
		</template>
	</Dialog>
</template>
