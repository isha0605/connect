<script setup lang="ts">
// The Attachments tab of a lead, customer or deal, after Frappe CRM's: the team's files on the
// record, newest first. A deal isn't saved anywhere yet, so its files live in this browser tab.
import { Button, Dialog, LoadingText, call, toast, useFileUpload } from "frappe-ui"
import { List, ListCell, ListRow, ListRows } from "frappe-ui/list"
import { computed, nextTick, ref, watch } from "vue"
import AttachDialog from "./AttachDialog.vue"
import ConnectEmptyState from "./ConnectEmptyState.vue"
import FileName from "./FileName.vue"
import { announceChange, fileIcon, fileSource, fileUrl, recordFiles } from "@app/utils/recordAttachments"
import { openFile } from "@app/utils/fileViewer"
import { useMyContext } from "@app/utils/myContext"
import { timeAgo, toTime } from "@app/utils/partnerRecords"
import { formatFileSize, loadSizeLimit } from "@app/utils/chatAttachments"

interface RecordAttachmentsProps {
	page: "lead" | "customer" | "deal"
	record: string
}

const props = defineProps<RecordAttachmentsProps>()

const API = "connect.api.record_attachments"
const source = computed(() => fileSource(props.page, props.record))
const isSample = computed(() => source.value.page === "deal")
const myContext = useMyContext()
const state = computed(() => recordFiles(source.value.page, source.value.record))
const rows = computed(() => state.value.files || [])

const attaching = ref(false)
// Kept while the dialog closes, so its words don't change on the way out.
const removing = ref(null)
const isRemoveOpen = ref(false)
const removeBusy = ref(false)
const removeError = ref("")
const root = ref(null)

// The dialogs are opened from code, so a keyboard user's focus is put back by hand when one
// closes: on the button that opened it, or on "Attach file" if that row is gone. After a click it
// isn't, or the row would be left ringed.
let opener = null
const anyOpen = computed(() => attaching.value || isRemoveOpen.value)
watch(anyOpen, async (isOpen) => {
	if (isOpen) return (opener = document.activeElement?.matches(":focus-visible") ? document.activeElement : null)
	if (!opener) return
	await nextTick()
	setTimeout(() => {
		const back = opener.isConnected ? opener : root.value?.querySelector("button")
		back?.focus()
	}, 250)
})

async function load() {
	const target = state.value
	if (isSample.value || !source.value.record) return
	target.error = ""
	try {
		target.files = await call(`${API}.list_attachments`, { page: source.value.page, name: source.value.record })
	} catch (error) {
		target.error = target.files?.length ? "Couldn't refresh the files." : "Couldn't load the files."
	}
}
loadSizeLimit()
watch(() => [source.value.page, source.value.record], load, { immediate: true })
// The browser's Back button can move to another record with a dialog open; what was picked for
// one record must not be sent to the next.
watch(
	() => source.value.record,
	() => (attaching.value = isRemoveOpen.value = false),
)

async function sendFile(file, onProgress) {
	// Held before the upload: the list it lands in is the record it was sent to.
	const target = state.value
	if (isSample.value) return addSample({ name: file.name, size: file.size, url: URL.createObjectURL(file), is_image: file.type.startsWith("image/") })
	const files = await useFileUpload().upload(file, {
		upload_endpoint: `/api/method/${API}.add_attachment`,
		params: { page: source.value.page, name: source.value.record },
		onProgress: ({ percent }) => onProgress(percent),
	})
	saved(target, files, file.name)
}

async function sendLink(address, title) {
	const target = state.value
	if (isSample.value) {
		const url = withScheme(address)
		if (!/^https?:\/\/[^\s/]+\.\S+$/i.test(url)) {
			throw { messages: ["Enter a web address, like example.com."] }
		}
		// Named as the server names a saved link: the site and the last part of the address.
		const { host, pathname } = new URL(url)
		const last = pathname.split("/").filter(Boolean).pop()
		const site = [host.replace(/^www\./, ""), ["edit", "view"].includes(last) ? "" : last]
		return addSample({ name: title || site.filter(Boolean).join(" · "), link: url })
	}
	const params = { page: source.value.page, name: source.value.record, url: address, title }
	saved(target, await call(`${API}.add_link`, params), title || address)
}

// As the server reads an address typed without "https://".
const withScheme = (url) => (!/^[a-z][a-z0-9+.-]*:/i.test(url) && /^[^/@]+\.[^/@]+($|\/)/.test(url) ? `https://${url}` : url)

function saved(target, files, name) {
	target.files = files
	target.error = ""
	announceChange(`attached ${name}`)
}

// A deal has nowhere to send a file yet.
function addSample(file) {
	const sample = { id: `sample-${crypto.randomUUID()}`, at: new Date().toISOString(), by_name: myContext.data?.full_name || "You", ...file }
	state.value.files.unshift(sample)
	announceChange(`attached ${file.name}`, sample)
}

const hrefOf = (row) => row.link || (isSample.value ? row.url : fileUrl(source.value.page, source.value.record, row.id))

const thumbnailOf = (row) => (isSample.value ? row.url : `${hrefOf(row)}&thumbnail=1`)

function open(row) {
	const toFile = (file) => ({ ...file, href: hrefOf(file), meta: `${file.by_name} · ${timeAgo(toTime(file.at))}` })
	const files = rows.value.map(toFile)
	openFile(files.find((file) => file.id === row.id), files)
}

function askToRemove(row) {
	removeError.value = ""
	removing.value = row
	isRemoveOpen.value = true
}

async function remove() {
	const target = state.value
	const { id, name } = removing.value
	removeBusy.value = true
	try {
		target.files = isSample.value
			? target.files.filter((row) => row.id !== id)
			: await call(`${API}.remove_attachment`, { page: source.value.page, name: source.value.record, file: id })
		if (isSample.value && removing.value.url) URL.revokeObjectURL(removing.value.url)
		isRemoveOpen.value = false
		target.error = ""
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
		<div v-if="rows.length || state.error" class="mb-3 mt-3 flex items-center justify-between gap-3 sm:mb-4 sm:mt-5">
			<h2 class="flex h-8 items-center text-lg-semibold text-ink-gray-8">Attachments</h2>
			<Button
				v-if="rows.length"
				icon-left="lucide-paperclip"
				label="Attach file"
				@click="attaching = true"
			/>
		</div>

		<div v-if="state.error" class="mb-2 flex items-center justify-between gap-3 rounded-6 border border-outline-gray-2 py-2 pl-3 pr-2">
			<p class="text-base text-ink-gray-7">{{ state.error }}</p>
			<Button label="Try again" @click="load" />
		</div>

		<List v-if="rows.length" :columns="['minmax(0,1fr)', '2rem']" :row-height="72" class="-mx-3 [--list-row-padding-x:0.75rem]">
			<ListRows :items="rows" row-key="id" v-slot="{ item }">
				<ListRow class="group sm:rounded-6 sm:hover:bg-surface-gray-1">
					<!-- Covers the row, so all of it opens the file while Delete stays its own button. -->
					<button
						type="button"
						class="absolute inset-0 cursor-pointer rounded-6 focus-visible:focus-ring focus-visible:-outline-offset-2"
						:aria-label="`Open ${item.name}`"
						@click="open(item)"
					/>
					<ListCell>
						<div class="flex min-w-0 flex-1 items-center gap-3">
							<span
								class="flex size-10 shrink-0 items-center justify-center overflow-hidden rounded-4"
								:class="item.is_image ? 'border border-outline-gray-2' : 'bg-surface-gray-2'"
							>
								<img v-if="item.is_image" :src="thumbnailOf(item)" alt="" loading="lazy" class="size-full rounded-4 object-cover" />
								<span v-else class="size-4 text-ink-gray-6" :class="item.link ? 'lucide-link' : fileIcon(item.name)" aria-hidden="true" />
							</span>
							<div class="flex min-w-0 flex-col items-start gap-1">
								<FileName :name="item.name" />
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
							class="relative focus-visible:!opacity-100 group-focus-within:!opacity-100 group-hover:!opacity-100 [@media(hover:hover)]:opacity-0"
							icon="lucide-trash-2"
							:label="`Delete ${item.name}`"
							tooltip="Delete"
							@click="askToRemove(item)"
						/>
					</ListCell>
				</ListRow>
			</ListRows>
		</List>

		<ConnectEmptyState
			v-else-if="state.files && !state.error"
			icon="lucide-paperclip"
			message="No attachments yet"
			action-label="Attach file"
			@action="attaching = true"
		/>

		<LoadingText v-else-if="!state.error" />

		<AttachDialog v-if="attaching" v-model:open="attaching" :send-file="sendFile" :send-link="sendLink" />

		<Dialog v-model:open="isRemoveOpen" :title="removing?.link ? 'Delete this link?' : 'Delete this file?'" size="sm">
			<template #default>
				<p class="break-words text-p-base text-ink-gray-7">
					This deletes {{ removing?.name }} for your whole team. You can't get it back.
				</p>
				<p v-if="removeError" class="mt-2 text-p-sm text-ink-red-7">{{ removeError }}</p>
			</template>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button label="Cancel" @click="isRemoveOpen = false" />
					<Button variant="solid" theme="red" label="Delete" :loading="removeBusy" @click="remove" />
				</div>
			</template>
		</Dialog>
	</div>
</template>
