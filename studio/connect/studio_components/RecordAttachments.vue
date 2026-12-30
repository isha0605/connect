<script setup lang="ts">
// The Attachments tab of a lead, customer or deal, after Frappe CRM's: the team's files on the
// record, newest first. A deal isn't saved anywhere yet, so its files live in this browser tab.
import { FileUploadDialog, registerUploadSource } from "@framework/ui/FileUpload"
import { Button, Dialog, call, toast, useFileUpload } from "frappe-ui"
import { List, ListCell, ListRow, ListRows } from "frappe-ui/list"
import { computed, ref, watch } from "vue"
import ChatFilePreview from "./ChatFilePreview.vue"
import ConnectEmptyState from "./ConnectEmptyState.vue"
import { announceChange, fileIcon, fileUrl, recordFiles } from "@app/utils/recordAttachments"
import { getPreviewKind } from "@app/utils/messageFiles"
import { timeAgo, toTime } from "@app/utils/partnerRecords"
import { downloadAttachment, formatFileSize } from "@app/utils/chatAttachments"

interface RecordAttachmentsProps {
	page: "lead" | "customer" | "deal"
	record: string
}

const props = defineProps<RecordAttachmentsProps>()

// Only files can be attached here, so the dialog offers no links.
registerUploadSource({ key: "link", label: "Link", icon: "lucide-link", isAvailable: () => false })

const API = "connect.api.record_attachments"
const isSample = computed(() => props.page === "deal")
const state = computed(() => recordFiles(props.page, props.record))
const rows = computed(() => state.value.files || [])

const attaching = ref(false)
const viewing = ref(null)
const removing = ref(null)
const removeBusy = ref(false)
const removeError = ref("")

async function load() {
	const target = state.value
	if (isSample.value || !props.record) return
	target.error = ""
	try {
		target.files = await call(`${API}.list_attachments`, { page: props.page, name: props.record })
	} catch (error) {
		target.error = error?.messages?.[0] || "Couldn't load the files."
	}
}
watch(() => [props.page, props.record], load, { immediate: true })

// The dialog's uploader, sending each file through the record's own access check.
async function send(file, args, { signal, onProgress }) {
	const target = state.value
	if (isSample.value) return addSample(target, file)
	if (!args.isPrivate) throw new Error("Files here are always private.")
	const saved = await useFileUpload().upload(file, {
		upload_endpoint: `/api/method/${API}.add_attachment`,
		params: { page: props.page, name: props.record },
		signal,
		onProgress: ({ loaded, total }) => onProgress(loaded, total),
	})
	// Files attached together answer in any order, each listing only what was saved by then.
	const listed = new Set(saved.map((row) => row.id))
	const others = (target.files || []).filter((row) => !listed.has(row.id))
	target.files = [...saved, ...others].sort((a, b) => toTime(b.at) - toTime(a.at))
	announceChange(`attached ${file.name}`)
	return { file_url: fileUrl(props.page, props.record, saved[0].id) }
}

function addSample(target, file) {
	const url = URL.createObjectURL(file)
	target.files.unshift({
		id: `sample-${crypto.randomUUID()}`,
		name: file.name,
		size: file.size,
		at: new Date().toISOString(),
		by_name: "You",
		is_image: file.type.startsWith("image/"),
		url,
	})
	announceChange(`attached ${file.name}`)
	return { file_url: url }
}

const hrefOf = (row) => (isSample.value ? row.url : fileUrl(props.page, props.record, row.id))

// Images, PDFs, video and audio open over the page; anything else downloads.
const canView = (name) => {
	const kind = getPreviewKind({ file_name: name })
	return Boolean(kind) && (kind !== "document" || /\.pdf$/i.test(name))
}

function open(row) {
	if (!hrefOf(row)) return toast.info("This is a sample file.")
	if (canView(row.name)) viewing.value = row
	else download(row)
}

const download = (row) => downloadAttachment(hrefOf(row), row.name)

function askToRemove(row) {
	removeError.value = ""
	removing.value = row
}

async function remove() {
	const target = state.value
	const { id, name } = removing.value
	removeBusy.value = true
	try {
		target.files = isSample.value
			? target.files.filter((row) => row.id !== id)
			: await call(`${API}.remove_attachment`, { page: props.page, name: props.record, file: id })
		removing.value = null
		announceChange(`deleted ${name}`)
		toast.success(`Deleted ${name}`)
	} catch (error) {
		removeError.value = error?.messages?.[0] || "Couldn't delete the file."
	} finally {
		removeBusy.value = false
	}
}
</script>

<template>
	<div class="flex flex-1 flex-col">
		<div class="mb-3 mt-3 flex items-center justify-between gap-3 sm:mb-4 sm:mt-8">
			<h2 class="flex h-8 items-center text-2xl-semibold text-ink-gray-8">Attachments</h2>
			<Button v-if="rows.length" variant="solid" icon-left="lucide-paperclip" label="Attach file" @click="attaching = true" />
		</div>

		<div v-if="state.error" class="flex flex-col items-start gap-2">
			<p class="text-p-base text-ink-red-7">{{ state.error }}</p>
			<Button label="Try again" @click="load" />
		</div>

		<List v-else-if="rows.length" :columns="['minmax(0,1fr)', '2rem']" :row-height="60">
			<ListRows :items="rows" row-key="id" v-slot="{ item }">
				<ListRow class="cursor-pointer" @click="open(item)">
					<ListCell>
						<div class="flex min-w-0 flex-1 items-center gap-3">
							<span class="flex size-10 shrink-0 items-center justify-center overflow-hidden rounded-4 border border-outline-gray-2">
								<img v-if="item.is_image" :src="hrefOf(item)" alt="" loading="lazy" class="size-full rounded-4 object-cover" />
								<span v-else class="size-4 text-ink-gray-6" :class="fileIcon(item.name)" aria-hidden="true" />
							</span>
							<div class="flex min-w-0 flex-col items-start gap-1">
								<span class="max-w-full truncate text-left text-base text-ink-gray-8" :title="item.name">{{ item.name }}</span>
								<span class="max-w-full truncate text-sm text-ink-gray-5">
									{{ formatFileSize(item.size) }} · {{ item.by_name }} · {{ timeAgo(toTime(item.at)) }}
								</span>
							</div>
						</div>
					</ListCell>
					<ListCell class="justify-end">
						<Button
							variant="ghost"
							theme="red"
							icon="lucide-trash-2"
							:label="`Delete ${item.name}`"
							tooltip="Delete"
							@click.stop="askToRemove(item)"
						/>
					</ListCell>
				</ListRow>
			</ListRows>
		</List>

		<ConnectEmptyState
			v-else-if="state.files"
			icon="lucide-paperclip"
			message="No attachments yet"
			action-label="Attach file"
			@action="attaching = true"
		/>

		<FileUploadDialog v-if="attaching" v-model:open="attaching" title="Attach files" multiple progress-mode="inline" :transport="send" />

		<Dialog :open="Boolean(viewing)" :title="viewing?.name" size="4xl" @update:open="!$event && (viewing = null)">
			<template #default>
				<!-- Black in both themes, as the chat's viewer is: the PDF pages and controls expect it. -->
				<div class="h-[calc(100vh-17rem)] overflow-hidden rounded-5 bg-black">
					<ChatFilePreview v-if="viewing" class="h-full" :file="{ attachment: hrefOf(viewing), file_name: viewing.name }" />
				</div>
			</template>
			<template #actions>
				<div class="flex justify-end">
					<Button label="Download" icon-left="lucide-download" @click="download(viewing)" />
				</div>
			</template>
		</Dialog>

		<Dialog :open="Boolean(removing)" title="Delete this file?" size="sm" @update:open="!$event && (removing = null)">
			<template #default>
				<p class="break-words text-p-base text-ink-gray-7">
					This deletes {{ removing?.name }} for your whole team. You can't get it back.
				</p>
				<p v-if="removeError" class="mt-2 text-p-sm text-ink-red-7">{{ removeError }}</p>
			</template>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button variant="outline" label="Cancel" @click="removing = null" />
					<Button variant="solid" theme="red" label="Delete" :loading="removeBusy" @click="remove" />
				</div>
			</template>
		</Dialog>
	</div>
</template>

<style>
/* The dialog has no option to leave these out: files here are always private, and the server
   doesn't compress images. */
[role="dialog"] button:is([aria-label="Private"], [aria-label="Optimize image"], [aria-label="Optimization on"]),
[role="dialog"] button[aria-haspopup="menu"]:has(.lucide-lock, .lucide-globe) {
	display: none;
}
</style>
