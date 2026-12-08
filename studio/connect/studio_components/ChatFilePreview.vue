<script setup lang="ts">
// The body of a chat's file viewer: an image, a video or audio player, or the PDF itself, so a
// file opens over the chat and not in a new tab. Studio's HTML block strips <iframe>, hence a component.
import { computed } from "vue"
import { getPreviewKind } from "@app/utils/messageFiles"

const props = defineProps({
	file: { type: Object, default: null },
})

const kind = computed(() => (props.file?.attachment ? getPreviewKind(props.file) : null))
</script>

<template>
	<!-- Studio puts the block's layout on this root, so the media inside keeps its own size. -->
	<div class="flex items-center justify-center">
		<img
			v-if="kind === 'image'"
			:src="file.attachment"
			:alt="file.file_name || ''"
			class="block h-auto max-h-full w-auto max-w-full rounded-lg object-contain"
		/>
		<video
			v-else-if="kind === 'video'"
			:src="file.attachment"
			controls
			autoplay
			playsinline
			class="block max-h-full max-w-full rounded-lg"
		/>
		<audio v-else-if="kind === 'audio'" :src="file.attachment" controls autoplay class="w-full max-w-md" />
		<iframe
			v-else-if="kind === 'document'"
			:src="file.attachment"
			:title="file.file_name || ''"
			class="block h-full w-full rounded-lg border-0 bg-white"
		/>
	</div>
</template>
