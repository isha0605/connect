<script setup lang="ts">
// The Data tab on a customer: the deal's fields as they stand now, the Starter Packs the partner
// delivered and the company.
import { computed, ref } from "vue"
import RecordData from "./RecordData.vue"
import { companyFields } from "@app/utils/dataFields"
import { useHostingFields } from "@app/utils/hostingFields"

type Value = string | number | string[]

interface CustomerDataProps {
	// { currency, stateOptions, packOptions, values }, from useCustomerData.
	data: { currency: string; stateOptions: { label: string; value: string }[]; packOptions: { label: string; value: string }[]; values: Record<string, Value> }
	// { field, previous }: the text field saved last.
	lastSaved?: { field: string; previous: Value; isFinal?: boolean } | null
	// Saves the fields in the patch; rejects when it can't.
	save: (patch: Record<string, Value>) => Promise<void>
	undo: () => Promise<void>
}

const props = defineProps<CustomerDataProps>()

const form = ref<InstanceType<typeof RecordData> | null>(null)
const { values, hostingFields, saveWithReason } = useHostingFields({ data: () => props.data, save: (patch: Record<string, Value>) => props.save(patch), form })

const sections = computed(() => [
	{
		title: "Implementation",
		fields: [
			{ key: "deal_value", label: "Deal value", kind: "money" as const },
			{ key: "users", label: "Users", kind: "count" as const },
			...hostingFields("Hosting"),
			{ key: "starter_packs", label: "Starter Packs delivered", kind: "packs" as const, options: props.data.packOptions, placeholder: "None", wide: true },
		],
	},
	{ title: "Company", fields: companyFields(props.data.stateOptions) },
])
</script>

<template>
	<RecordData ref="form" :sections="sections" :values="values" :currency="data.currency" :last-saved="lastSaved" :save="saveWithReason" :undo="undo" />
</template>
