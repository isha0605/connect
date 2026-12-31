<script setup lang="ts">
// The Data tab on a lead: what the partner learns about the project and company before quoting.
import { computed } from "vue"
import RecordData from "./RecordData.vue"
import { companyFields } from "@app/utils/dataFields"

type Value = string | number

interface LeadDataProps {
	// { currency, stateOptions, values }, from useRecordData.
	data: { currency: string; stateOptions: { label: string; value: string }[]; values: Record<string, Value> }
	// { field, previous }: the text field saved last.
	lastSaved?: { field: string; previous: Value; isFinal?: boolean } | null
	// Saves the fields in the patch; rejects when it can't.
	save: (patch: Record<string, Value>) => Promise<void>
	undo: () => Promise<void>
}

const props = defineProps<LeadDataProps>()

const sections = computed(() => [
	{ title: "Project", fields: [{ key: "users", label: "Expected users", kind: "count" as const }] },
	{ title: "Company", fields: companyFields(props.data.stateOptions) },
])
</script>

<template>
	<RecordData :sections="sections" :values="data.values" :currency="data.currency" :last-saved="lastSaved" :save="save" :undo="undo" />
</template>
