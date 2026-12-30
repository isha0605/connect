<script setup lang="ts">
// The contact on a lead or customer: who they are, then their email and phone. Follows Frappe
// CRM's contact card, without its editing: partners can't change these details here.
import { Avatar, Button, toast } from "frappe-ui"
import { computed } from "vue"
import { copyText } from "@app/utils/partnerRecords"

interface RecordContactProps {
	name?: string
	email?: string
	phone?: string
}

const props = defineProps<RecordContactProps>()

const lines = computed(() =>
	[
		{ key: "email", icon: "lucide-mail", value: props.email, copyLabel: "Copy email", copied: "Email copied" },
		{ key: "phone", icon: "lucide-phone", value: props.phone, copyLabel: "Copy phone number", copied: "Phone number copied" },
	].filter((line) => line.value),
)
</script>

<template>
	<div class="flex flex-col gap-2 text-base text-ink-gray-7">
		<div v-if="name" class="flex h-7 items-center gap-2 px-3">
			<Avatar class="shrink-0" :label="name" size="md" />
			<span class="min-w-0 truncate" :title="name">{{ name }}</span>
		</div>
		<div
			v-for="line in lines"
			:key="line.key"
			class="group/line flex h-7 items-center gap-2 pl-3 pr-2"
		>
			<span class="flex size-6 shrink-0 items-center justify-center" aria-hidden="true">
				<span class="size-4 text-ink-gray-5" :class="line.icon" />
			</span>
			<span class="min-w-0 flex-1 truncate" :title="line.value">{{ line.value }}</span>
			<Button
				class="shrink-0 opacity-0 focus-visible:opacity-100 group-hover/line:opacity-100 [@media(hover:none)]:opacity-100"
				variant="ghost"
				icon="lucide-copy"
				:label="line.copyLabel"
				:tooltip="line.copyLabel"
				@click="copyText(line.value, toast, line.copied)"
			/>
		</div>
	</div>
</template>
