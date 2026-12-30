<script setup lang="ts">
// The Attachments tab of a lead, customer or deal, after Frappe CRM's: the team's files on the
// record, newest first. A deal isn't saved anywhere yet, so its files live in this browser tab.
import { Button, Dialog, LoadingText, call, toast, useFileUpload } from "frappe-ui"
import { List, ListCell, ListRow, ListRows } from "frappe-ui/list"
import { computed, nextTick, ref, watch } from "vue"
import AttachDialog from "./AttachDialog.vue"
import ChatFilePreview from "./ChatFilePreview.vue"
import ConnectEmptyState from "./ConnectEmptyState.vue"
import { announceChange, fileIcon, fileUrl, recordFiles } from "@app/utils/recordAttachments"
import { getPreviewKind } from "@app/utils/messageFiles"
import { useMyContext } from "@app/utils/myContext"
import { timeAgo, toTime } from "@app/utils/partnerRecords"
import { downloadAttachment, formatFileSize } from "@app/utils/chatAttachments"

interface RecordAttachmentsProps {
	page: "lead" | "customer" | "deal"
	record: string
}

const props = defineProps<RecordAttachmentsProps>()

const API = "connect.api.record_attachments"
const isSample = computed(() => props.page === "deal")
const myContext = useMyContext()
const state = computed(() => recordFiles(props.page, props.record))
const rows = computed(() => state.value.files || [])

const attaching = ref(false)
const viewing = ref(null)
const removing = ref(null)
const removeBusy = ref(false)
const removeError = ref("")
const root = ref(null)

// The dialogs are opened from code, so focus is put back by hand when the last one closes: on the
// row or button that opened it, or on "Attach file" if that row is gone.
let opener = null
const anyOpen = computed(() => Boolean(attaching.value || viewing.value || removing.value))
watch(anyOpen, async (isOpen) => {
	if (isOpen) return (opener = document.activeElement)
	await nextTick()
	setTimeout(() => {
		const back = opener?.isConnected && opener !== document.body ? opener : root.value?.querySelector("button")
		back?.focus()
	}, 250)
})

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

async function sendFile(file, onProgress) {
	// Held before the upload: the list it lands in is the record it was sent to.
	const target = state.value
	if (isSample.value) return addSample({ name: file.name, size: file.size, url: URL.createObjectURL(file), is_image: file.type.startsWith("image/") })
	const files = await useFileUpload().upload(file, {
		upload_endpoint: `/api/method/${API}.add_attachment`,
		params: { page: props.page, name: props.record },
		onProgress: ({ percent }) => onProgress(percent),
	})
	saved(target, files, file.name)
}

async function sendLink(url) {
	const target = state.value
	if (isSample.value) {
		if (!/^https?:\/\/[^\s/]+\.\S+$/i.test(url)) {
			throw { messages: ["Enter a link that starts with http:// or https://."] }
		}
		// Named as the server names a saved link: the site and the last part of the address.
		const { host, pathname } = new URL(url)
		const last = pathname.split("/").filter(Boolean).pop()
		return addSample({ name: [host.replace(/^www\./, ""), last].filter(Boolean).join(" · "), link: url })
	}
	saved(target, await call(`${API}.add_link`, { page: props.page, name: props.record, url }), url)
}

function saved(target, files, name) {
	target.files = files
	announceChange(`attached ${name}`)
}

// A deal has nowhere to send a file yet.
function addSample(file) {
	const sample = { id: `sample-${crypto.randomUUID()}`, at: new Date().toISOString(), by_name: myContext.data?.full_name || "You", ...file }
	state.value.files.unshift(sample)
	announceChange(`attached ${file.name}`)
}

const hrefOf = (row) => row.link || (isSample.value ? row.url : fileUrl(props.page, props.record, row.id))

// Images, PDFs, video and audio open over the page; anything else downloads.
const canView = (name) => {
	const kind = getPreviewKind({ file_name: name })
	return Boolean(kind) && (kind !== "document" || /\.pdf$/i.test(name))
}

function open(row) {
	if (row.link) return window.open(row.link, "_blank", "noopener")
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
		if (isSample.value && removing.value.url) URL.revokeObjectURL(removing.value.url)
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
	<div ref="root" class="flex flex-1 flex-col">
		<!-- A deal's tab headings sit higher than a lead's and a customer's. -->
		<div class="mb-3 mt-3 flex items-center justify-between gap-3 sm:mb-4" :class="page === 'deal' ? 'sm:mt-5' : 'sm:mt-8'">
			<h2 class="flex h-8 items-center text-2xl-semibold text-ink-gray-8">Attachments</h2>
			<Button
				v-if="rows.length"
				variant="solid"
				icon-left="lucide-paperclip"
				label="Attach file"
				@click="attaching = true"
			/>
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
								<span v-else class="size-4 text-ink-gray-6" :class="item.link ? 'lucide-link' : fileIcon(item.name)" aria-hidden="true" />
							</span>
							<div class="flex min-w-0 flex-col items-start gap-1">
								<span class="max-w-full truncate text-left text-base text-ink-gray-8" :title="item.name">{{ item.name }}</span>
								<span class="max-w-full truncate text-sm text-ink-gray-5">
									<span class="max-sm:hidden">{{ item.link ? 'Link' : formatFileSize(item.size) }} · </span>{{ item.by_name }} · {{ timeAgo(toTime(item.at)) }}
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

		<LoadingText v-else />

		<AttachDialog v-if="attaching" v-model:open="attaching" :send-file="sendFile" :send-link="sendLink" />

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
