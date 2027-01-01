<script setup lang="ts">
// A file's name in an Activity line: opens it while it's still attached.
import { computed } from "vue"
import { fileSource, fileUrl, recordFiles } from "@app/utils/recordAttachments"
import { openFile } from "@app/utils/fileViewer"

const props = defineProps<{
	page: "lead" | "customer" | "deal"
	record: string
	file?: { id: string; name: string; link?: string; url?: string }
}>()

const source = computed(() => fileSource(props.page, props.record))

// The server only sends files that still exist; a deal's sample files are known here.
const isAttached = computed(
	() => source.value.page !== "deal" || (recordFiles(source.value.page, source.value.record).files || []).some((row) => row.id === props.file?.id),
)
const open = () =>
	openFile({
		...props.file,
		href: source.value.page === "deal" ? props.file.url : fileUrl(source.value.page, source.value.record, props.file.id),
	})
</script>

<template>
	<template v-if="file">
		<!-- A link, not a button, so a long name wraps with the sentence. -->
		<a v-if="isAttached" href="#" class="text-p-base text-ink-gray-8 [overflow-wrap:anywhere] hover:underline" @click.prevent="open">{{ file.name }}</a>
		<span v-else class="text-p-base [overflow-wrap:anywhere]">{{ file.name }}</span>
	</template>
</template>
