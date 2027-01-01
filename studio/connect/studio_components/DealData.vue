<script setup lang="ts">
// The Data tab on a deal: what it proposes and what the partner knows about the company.
import { computed, ref } from "vue"
import RecordData from "./RecordData.vue"
import { companyFields } from "@app/utils/dataFields"
import { useHostingFields } from "@app/utils/hostingFields"

type Value = string | number
type Values = Record<string, Value>

interface DealDataProps {
	// { currency, stage, hosting, hostField, stateOptions, values }, from useDealData.
	data: { currency: string; stage: string; hosting: string; hostField: string; stateOptions: { label: string; value: string }[]; values: Values }
	// { field, previous }: the text field saved last.
	lastSaved?: { field: string; previous: Value; isFinal?: boolean } | null
	// Saves the fields in the patch; rejects when it can't.
	save: (patch: Values) => Promise<void>
	undo: () => Promise<void>
}

const props = defineProps<DealDataProps>()

const form = ref<InstanceType<typeof RecordData> | null>(null)
const { values, hostingFields, saveWithReason } = useHostingFields({ data: () => props.data, save: (patch: Values) => props.save(patch), form })

const sections = computed(() => [
	{
		title: "Deal",
		fields: [
			{ key: "deal_value", label: "Deal value", kind: "money" as const },
			{ key: "users", label: "Expected users", kind: "count" as const },
			...hostingFields("Proposed hosting"),
		],
	},
	{ title: "Company", fields: companyFields(props.data.stateOptions) },
])
</script>

<template>
	<RecordData
		ref="form"
		:sections="sections"
		:values="values"
		:currency="data.currency"
		:last-saved="lastSaved"
		:save="saveWithReason"
		:undo="undo"
	/>
</template>
