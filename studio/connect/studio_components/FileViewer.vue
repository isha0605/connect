<script setup lang="ts">
// A file opened full screen, as Raven, Gameplan and frappe-ui's editor open images: dark in both
// themes, nothing but the file, its name and a way out. Arrows page through the other files.
import { Button } from "frappe-ui"
import { computed, onBeforeUnmount, onMounted, ref } from "vue"
import ChatFilePreview from "./ChatFilePreview.vue"
import { downloadAttachment } from "@app/utils/chatAttachments"

interface ViewedFile {
	name: string
	href: string
	meta?: string
}

const props = defineProps<{ files: ViewedFile[]; start: number }>()
const emit = defineEmits<{ close: [] }>()

const index = ref(props.start)
const file = computed(() => props.files[index.value])
const root = ref(null)
const step = (by) => (index.value = (index.value + by + props.files.length) % props.files.length)

function onKey(event) {
	if (event.key === "Escape") emit("close")
	// A player seeks and a zoomed PDF scrolls with the same keys.
	else if (event.target.closest?.("video, audio, [data-slot='scroll-area']")) return
	else if (props.files.length > 1 && event.key === "ArrowLeft") step(-1)
	else if (props.files.length > 1 && event.key === "ArrowRight") step(1)
}
const onNavigate = () => emit("close")

// The page behind can't be reached by Tab or a screen reader while the file is open.
const page = document.getElementById("app")
onMounted(() => {
	page?.setAttribute("inert", "")
	window.addEventListener("keydown", onKey)
	window.addEventListener("popstate", onNavigate)
	root.value.focus()
})
onBeforeUnmount(() => {
	page?.removeAttribute("inert")
	window.removeEventListener("keydown", onKey)
	window.removeEventListener("popstate", onNavigate)
})
</script>

<template>
	<div
		ref="root"
		role="dialog"
		aria-modal="true"
		:aria-label="file.name"
		tabindex="-1"
		data-theme="dark"
		class="fixed inset-0 z-50 flex flex-col bg-black outline-none"
	>
		<header class="flex items-center justify-between gap-4 px-4 py-3">
			<div class="flex min-w-0 flex-col gap-1">
				<span class="truncate text-base text-ink-gray-8">{{ file.name }}</span>
				<span v-if="file.meta || files.length > 1" class="truncate text-sm text-ink-gray-5">
					<!-- On a phone the count sits between the arrows, at the bottom. -->
					<span v-if="files.length > 1" class="max-sm:hidden">{{ index + 1 }} of {{ files.length }}{{ file.meta ? " · " : "" }}</span>{{ file.meta }}
				</span>
			</div>
			<div class="flex shrink-0 gap-2">
				<Button variant="ghost" icon="lucide-download" label="Download" @click="downloadAttachment(file.href, file.name)" />
				<Button variant="ghost" icon="lucide-x" label="Close" @click="emit('close')" />
			</div>
		</header>
		<div class="flex min-h-0 flex-1 items-center gap-2 pb-4 sm:px-2" @click.self="emit('close')">
			<Button v-if="files.length > 1" class="max-sm:!hidden" variant="ghost" icon="lucide-chevron-left" label="Previous file" @click="step(-1)" />
			<ChatFilePreview
				:key="file.href"
				class="h-full min-w-0 flex-1"
				:file="{ attachment: file.href, file_name: file.name }"
				@click.self="emit('close')"
			/>
			<Button v-if="files.length > 1" class="max-sm:!hidden" variant="ghost" icon="lucide-chevron-right" label="Next file" @click="step(1)" />
		</div>
		<footer v-if="files.length > 1" class="flex items-center justify-between px-4 pb-3 sm:hidden">
			<Button variant="ghost" icon="lucide-chevron-left" label="Previous file" @click="step(-1)" />
			<span class="text-sm text-ink-gray-5">{{ index + 1 }} of {{ files.length }}</span>
			<Button variant="ghost" icon="lucide-chevron-right" label="Next file" @click="step(1)" />
		</footer>
	</div>
</template>
