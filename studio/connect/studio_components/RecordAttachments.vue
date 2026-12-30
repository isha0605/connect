<script setup lang="ts">
// The Attachments tab of a lead, customer or deal, after Frappe CRM's: the team's files on the
// record, newest first. A deal isn't saved anywhere yet, so its files live in this browser tab.
import { Button, Dialog, call, toast, useFileUpload } from "frappe-ui"
import { List, ListCell, ListRow, ListRows } from "frappe-ui/list"
import { computed, ref, watch } from "vue"
import ConnectEmptyState from "./ConnectEmptyState.vue"
import { fileIcon, fileUrl, recordFiles } from "@app/utils/recordAttachments"
import { timeAgo, toTime } from "@app/utils/partnerRecords"
import { formatFileSize } from "@app/utils/chatAttachments"

interface RecordAttachmentsProps {
	page: "lead" | "customer" | "deal"
	record: string
}

const props = defineProps<RecordAttachmentsProps>()

const API = "connect.api.record_attachments"
const isSample = computed(() => props.page === "deal")
const state = computed(() => recordFiles(props.page, props.record))
const rows = computed(() => [...state.value.pending, ...(state.value.files || [])])

const fileInput = ref(null)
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

function pick(event) {
	for (const file of event.target.files) upload(state.value, file)
	// Cleared so picking the same file again fires another change.
	event.target.value = ""
}

// `target` is kept: the upload may finish after the reader has moved to another record.
async function upload(target, file, entry = null) {
	if (isSample.value) return addSample(target, file)
	if (!entry) {
		target.pending.unshift({ id: `upload-${crypto.randomUUID()}`, name: file.name, file })
		entry = target.pending[0]
	}
	entry.error = ""
	const uploader = useFileUpload()
	const stop = watch(uploader.progress, (progress) => (entry.progress = progress))
	try {
		const saved = await uploader.upload(file, {
			upload_endpoint: `/api/method/${API}.add_attachment`,
			params: { page: props.page, name: props.record },
		})
		// Files attached together answer in any order, each listing only what was saved by then.
		const listed = new Set(saved.map((row) => row.id))
		const others = (target.files || []).filter((row) => !listed.has(row.id))
		target.files = [...saved, ...others].sort((a, b) => toTime(b.at) - toTime(a.at))
		dismiss(target, entry)
	} catch (error) {
		entry.error = error?.messages?.[0] || error?.message || "Couldn't attach the file."
	} finally {
		stop()
	}
}

function dismiss(target, entry) {
	target.pending = target.pending.filter((row) => row.id !== entry.id)
}

function addSample(target, file) {
	target.files.unshift({
		id: `sample-${crypto.randomUUID()}`,
		name: file.name,
		size: file.size,
		at: new Date().toISOString(),
		by_name: "You",
		is_image: file.type.startsWith("image/"),
		url: URL.createObjectURL(file),
	})
}

const hrefOf = (row) => (isSample.value ? row.url : fileUrl(props.page, props.record, row.id))

function openSample(row) {
	if (!row.url) toast.info("This is a sample file.")
}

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
		<input ref="fileInput" type="file" multiple class="hidden" @change="pick" />
		<div class="mb-3 mt-3 flex items-center justify-between gap-3 sm:mb-4 sm:mt-8">
			<h2 class="flex h-8 items-center text-2xl-semibold text-ink-gray-8">Attachments</h2>
			<Button v-if="rows.length" variant="solid" icon-left="lucide-paperclip" label="Attach file" @click="fileInput.click()" />
		</div>

		<div v-if="state.error" class="flex flex-col items-start gap-2">
			<p class="text-p-base text-ink-red-7">{{ state.error }}</p>
			<Button label="Try again" @click="load" />
		</div>

		<List v-else-if="rows.length" :columns="['minmax(0,1fr)', '3.5rem']" :row-height="60">
			<ListRows :items="rows" row-key="id" v-slot="{ item }">
				<ListRow class="group/file">
					<ListCell>
						<div class="flex min-w-0 flex-1 items-center gap-3">
							<span class="flex size-10 shrink-0 items-center justify-center overflow-hidden rounded border border-outline-gray-2">
								<img v-if="item.is_image && !item.file" :src="hrefOf(item)" alt="" loading="lazy" class="size-full object-cover" />
								<span v-else class="size-4 text-ink-gray-6" :class="fileIcon(item.name)" aria-hidden="true" />
							</span>
							<div class="flex min-w-0 flex-col gap-1">
								<span v-if="item.file" class="truncate text-base text-ink-gray-8" :title="item.name">{{ item.name }}</span>
								<a
									v-else-if="hrefOf(item)"
									class="truncate text-base text-ink-gray-8"
									:href="hrefOf(item)"
									:title="item.name"
									target="_blank"
									rel="noopener"
								>{{ item.name }}</a>
								<button v-else type="button" class="truncate text-left text-base text-ink-gray-8" :title="item.name" @click="openSample(item)">
									{{ item.name }}
								</button>
								<span v-if="item.error" class="truncate text-sm text-ink-red-7" :title="item.error">{{ item.error }}</span>
								<span v-else-if="item.file" class="text-sm text-ink-gray-5">Attaching… {{ item.progress || 0 }}%</span>
								<span v-else class="truncate text-sm text-ink-gray-5">
									{{ formatFileSize(item.size) }} · {{ item.by_name }} · {{ timeAgo(toTime(item.at)) }}
								</span>
							</div>
						</div>
					</ListCell>
					<ListCell class="justify-end">
						<template v-if="item.error">
							<Button variant="ghost" icon="lucide-rotate-ccw" label="Try again" tooltip="Try again" @click="upload(state, item.file, item)" />
							<Button variant="ghost" icon="lucide-x" label="Remove" tooltip="Remove" @click="dismiss(state, item)" />
						</template>
						<Button
							v-else-if="!item.file"
							class="opacity-0 focus-visible:opacity-100 group-hover/file:opacity-100 [@media(hover:none)]:opacity-100"
							variant="ghost"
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
			v-else-if="state.files"
			icon="lucide-paperclip"
			message="No attachments yet"
			action-label="Attach file"
			@action="fileInput.click()"
		/>

		<Dialog :open="Boolean(removing)" title="Delete this file?" size="sm" @update:open="!$event && (removing = null)">
			<template #default>
				<p class="break-words text-p-base text-ink-gray-7">
					{{ removing?.name }} is deleted for your whole team. You can't get it back.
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
