<script setup lang="ts">
// Frappe CRM's "Attach" dialog (its FilesUploader, before it moved to the framework's), without
// the public/private controls: files here are always private.
import { Button, Dialog, ErrorMessage, FormControl, Progress, ScrollArea, getConfig, toast } from "frappe-ui"
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue"
import FileName from "./FileName.vue"
import { fileIcon } from "@app/utils/recordAttachments"
import { formatFileSize } from "@app/utils/chatAttachments"

interface AttachDialogProps {
	sendFile: (file: File, onProgress: (percent: number) => void) => Promise<void>
	sendLink: (url: string, title: string) => Promise<void>
}

const props = defineProps<AttachDialogProps>()
const open = defineModel<boolean>("open")

const mode = ref("files") // files | link | camera
const picked = ref([])
const busy = ref(false)
const isDragging = ref(false)
const input = ref(null)
const linkField = ref(null)
const link = ref("")
const linkError = ref("")
const linkName = ref("")
const video = ref(null)
const snapshot = ref("")
const facing = ref("environment")
let stream = null
// Counts camera starts, so one that was abandoned or replaced is dropped when it arrives.
let cameraRun = 0
// Closing mid-upload leaves the rest of the list unsent.
let closed = false

const hasCamera = Boolean(navigator.mediaDevices?.getUserMedia)
const sources = computed(() =>
	[
		{ label: "Device", icon: "lucide-monitor", run: () => input.value.click() },
		{ label: "Link", icon: "lucide-link", run: showLink },
		hasCamera && { label: "Camera", icon: "lucide-camera", run: startCamera },
	].filter(Boolean),
)
const canAttach = computed(() => (mode.value === "link" ? link.value.trim() : picked.value.some((item) => !item.blocked)))

// Why a picked file can never be attached, said before anything is sent.
function refusal(file) {
	if (!file.size) return "This file is empty."
	const limit = getConfig("maxFileSize")
	return limit && file.size > limit ? `Larger than the ${formatFileSize(limit)} limit.` : ""
}

async function showLink() {
	mode.value = "link"
	await nextTick()
	// After the clicked source button has gone, or focus falls back to the dialog's Close.
	setTimeout(() => linkField.value?.querySelector("input")?.focus(), 50)
}
watch(link, () => (linkError.value = ""))

function remove(item) {
	URL.revokeObjectURL(item.preview)
	picked.value = picked.value.filter((other) => other.id !== item.id)
}

function removeAll() {
	picked.value.forEach((item) => URL.revokeObjectURL(item.preview))
	picked.value = []
}

function add(files) {
	for (const file of files) {
		const preview = file.type.startsWith("image/") ? URL.createObjectURL(file) : ""
		const blocked = refusal(file)
		picked.value.push({ id: crypto.randomUUID(), file, preview, progress: null, error: blocked, blocked: Boolean(blocked) })
	}
}

function choose(event) {
	add(event.target.files)
	// Cleared so picking the same file again fires another change.
	event.target.value = ""
}

function drop(event) {
	isDragging.value = false
	if (mode.value === "files" && !busy.value) add(event.dataTransfer.files)
}

async function startCamera() {
	mode.value = "camera"
	snapshot.value = ""
	const run = ++cameraRun
	try {
		const opened = await navigator.mediaDevices.getUserMedia({ video: { facingMode: facing.value }, audio: false })
		if (run !== cameraRun) return opened.getTracks().forEach((track) => track.stop())
		stream = opened
		await nextTick()
		video.value.srcObject = stream
	} catch {
		if (run !== cameraRun) return
		back()
		toast.error("Couldn't open the camera.")
	}
}

function stopCamera() {
	cameraRun++
	stream?.getTracks().forEach((track) => track.stop())
	stream = null
}

// A file dropped beside the drop zone would otherwise open in the tab and leave the page.
const keepDrop = (event) => event.preventDefault()
window.addEventListener("dragover", keepDrop)
window.addEventListener("drop", keepDrop)
onBeforeUnmount(() => {
	closed = true
	stopCamera()
	picked.value.forEach((item) => URL.revokeObjectURL(item.preview))
	window.removeEventListener("dragover", keepDrop)
	window.removeEventListener("drop", keepDrop)
})

function switchCamera() {
	facing.value = facing.value === "environment" ? "user" : "environment"
	stopCamera()
	startCamera()
}

function capture() {
	// No frame yet: there is nothing to capture.
	if (!video.value.videoWidth) return
	const canvas = document.createElement("canvas")
	canvas.width = video.value.videoWidth
	canvas.height = video.value.videoHeight
	canvas.getContext("2d").drawImage(video.value, 0, 0)
	snapshot.value = canvas.toDataURL("image/png")
}

async function useSnapshot() {
	const blob = await (await fetch(snapshot.value)).blob()
	const stamp = new Date().toISOString().slice(0, 19).replace(/\D/g, "_")
	add([new File([blob], `capture_${stamp}.png`, { type: "image/png" })])
	back()
}

function back() {
	stopCamera()
	mode.value = "files"
	link.value = linkName.value = ""
	linkError.value = ""
}

// One at a time; a file that fails stays in the list with its reason, to try again.
async function attach() {
	if (busy.value || !canAttach.value) return
	busy.value = true
	if (mode.value === "link") {
		linkError.value = ""
		try {
			await props.sendLink(link.value.trim(), linkName.value.trim())
			open.value = false
		} catch (error) {
			linkError.value = error?.messages?.[0] || "Couldn't attach the link."
		}
	} else {
		for (const item of picked.value.filter((item) => !item.blocked)) {
			if (closed) break
			item.error = ""
			item.progress = 0
			try {
				await props.sendFile(item.file, (percent) => (item.progress = percent))
				remove(item)
			} catch (error) {
				item.progress = null
				item.error = error?.messages?.[0] || error?.message || "Couldn't attach the file."
				if (closed) toast.error(`${item.file.name}: ${item.error}`)
			}
		}
		if (!picked.value.length) open.value = false
	}
	busy.value = false
}
</script>

<template>
	<Dialog v-model:open="open" title="Attach" size="xl" :dismissible="!busy">
		<template #default>
			<input ref="input" type="file" multiple class="hidden" @change="choose" />
			<div
				@dragover.prevent="isDragging = true"
				@dragleave.prevent="isDragging = false"
				@drop.prevent="drop"
			>
				<div v-if="mode === 'link'" ref="linkField" class="space-y-4">
					<FormControl v-model="link" label="Link" placeholder="https://example.com" @keydown.enter="attach" />
					<FormControl v-model="linkName" label="Name (optional)" @keydown.enter="attach" />
					<ErrorMessage v-if="linkError" class="mt-2" :message="linkError" />
				</div>
				<div v-else-if="mode === 'camera'">
					<img v-if="snapshot" :src="snapshot" alt="Captured photo" class="w-full rounded-4" />
					<video v-show="!snapshot" ref="video" class="w-full rounded-4" autoplay muted playsinline />
				</div>
				<div
					v-else-if="!picked.length"
					class="flex min-h-64 flex-col items-center justify-center gap-4 rounded-6 border border-dashed border-outline-gray-2 text-ink-gray-5"
				>
					<p v-if="isDragging" class="text-base">Drop files here</p>
					<template v-else>
						<p class="text-base">Drag and drop files here, or upload from</p>
						<div class="flex justify-center gap-4 text-center text-base">
							<!-- The word under an icon works too; the button's click bubbles up to here. -->
							<div v-for="source in sources" :key="source.label" class="cursor-pointer" @click="source.run">
								<Button size="md" :icon="source.icon" :label="source.label" />
								<div class="mt-1" aria-hidden="true">{{ source.label }}</div>
							</div>
						</div>
					</template>
				</div>
				<ScrollArea v-else viewport-class="max-h-[50vh] [&>div]:!block">
				<div class="flex flex-col divide-y divide-outline-gray-1">
					<div v-for="item in picked" :key="item.id" class="flex items-center justify-between gap-2 py-3">
						<div class="flex min-w-0 items-center gap-4">
							<span
								class="flex size-11 shrink-0 items-center justify-center overflow-hidden rounded-4"
								:class="item.preview ? 'border border-outline-gray-2' : 'bg-surface-gray-2'"
							>
								<img v-if="item.preview" :src="item.preview" alt="" class="size-full rounded-4 object-cover" />
								<span v-else class="size-4 text-ink-gray-6" :class="fileIcon(item.file.name)" aria-hidden="true" />
							</span>
							<div class="flex min-w-0 flex-col gap-1">
								<FileName :name="item.file.name" />
								<span class="text-sm text-ink-gray-5">{{ formatFileSize(item.file.size) }}</span>
								<ErrorMessage v-if="item.error" :message="item.error" />
							</div>
						</div>
						<Progress v-if="item.progress !== null" class="w-24 shrink-0" size="sm" :value="item.progress" />
						<Button
							v-else-if="!busy"
							variant="ghost"
							theme="red"
							icon="lucide-trash-2"
							:label="`Remove ${item.file.name}`"
							@click="remove(item)"
						/>
					</div>
				</div>
				</ScrollArea>
			</div>
		</template>
		<!-- With nothing picked there is nothing to do but pick, so no buttons. -->
		<template v-if="mode !== 'files' || picked.length" #actions>
			<div class="flex justify-between gap-2">
				<div class="flex gap-2">
					<Button v-if="mode !== 'files'" icon-left="lucide-arrow-left" label="Back to file upload" @click="back" />
					<template v-else>
						<Button icon-left="lucide-plus" label="Add more" :disabled="busy" @click="input.click()" />
						<Button v-if="picked.length > 1" variant="ghost" label="Remove all" :disabled="busy" @click="removeAll" />
					</template>
					<Button v-if="mode === 'camera' && !snapshot" label="Switch camera" @click="switchCamera" />
					<Button v-if="mode === 'camera' && snapshot" label="Retake" @click="snapshot = ''" />
				</div>
				<Button v-if="mode === 'camera' && !snapshot" variant="solid" label="Capture" @click="capture" />
				<Button v-else-if="mode === 'camera'" variant="solid" label="Use photo" @click="useSnapshot" /> <!-- design-lint-ignore -->
				<Button v-else variant="solid" label="Attach" :loading="busy" :disabled="!canAttach" @click="attach" /> <!-- design-lint-ignore -->
			</div>
		</template>
	</Dialog>
</template>
