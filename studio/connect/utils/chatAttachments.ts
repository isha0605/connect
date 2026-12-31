// Files picked in a chat composer: uploaded ahead of Send so each shows its progress and a
// remove button, and only part of a message once sent. Used by Messages' file icons and by a
// project's side chat.

import { computed, ref } from "vue"
import { call, setConfig, useFileUpload } from "frappe-ui"

const ACCEPT = ".pdf,.docx,.pptx,image/*"
const UPLOAD_ENDPOINT = "/api/method/connect.api.attachments.upload_chat_attachment"

// `threadFor` gives the thread to upload into; it may open one, so it runs after the pick.
export function useDraftAttachments({ toast, threadFor }) {
	const files = ref([])
	const isUploading = computed(() => files.value.some((file) => file.uploading))
	const hasReady = computed(() => files.value.some((file) => file.file_url))
	let nextId = 1
	loadSizeLimit()

	// Opened straight from the click: a browser drops a file dialog opened after a network call.
	function pick() {
		const input = document.createElement("input")
		input.type = "file"
		input.multiple = true
		input.accept = ACCEPT
		input.style.display = "none"
		input.addEventListener("change", () => {
			Array.from(input.files || []).forEach(upload)
			input.remove()
		})
		document.body.appendChild(input)
		input.click()
	}

	// Tracked by id: items read back out of the ref are proxies, never the object pushed in.
	function upload(file) {
		const id = nextId++
		files.value = [...files.value, { id, file_name: file.name, uploading: true, file_url: null }]
		threadFor()
			.then((thread) => useFileUpload().upload(file, { upload_endpoint: UPLOAD_ENDPOINT, params: { thread } }))
			.then((data) => {
				const current = files.value.find((item) => item.id === id)
				if (!current) return deleteUpload(data.file_url)
				Object.assign(current, {
					file_url: data.file_url,
					file_name: data.file_name,
					file_type: data.file_type,
					file_size: data.file_size,
					uploading: false,
				})
			})
			.catch((error) => {
				files.value = files.value.filter((item) => item.id !== id)
				toast.error(error?.messages?.[0] || error?.message || "Couldn't upload the file. Try again.")
			})
	}

	function remove(item) {
		files.value = files.value.filter((file) => file.id !== item.id)
		if (item.file_url) deleteUpload(item.file_url)
	}

	// The uploaded files, handed to a message: the composer empties.
	function take() {
		const ready = files.value.filter((file) => file.file_url)
		files.value = files.value.filter((file) => !file.file_url)
		return ready
	}

	// Back in the composer, after Undo.
	function restore(list) {
		files.value = [...list, ...files.value]
	}

	function discard() {
		files.value.forEach(remove)
	}

	return { files, isUploading, hasReady, pick, remove, take, restore, discard }
}

function deleteUpload(fileUrl) {
	call("connect.api.attachments.remove_chat_attachment", { file_url: fileUrl }).catch(() => {})
}

// Studio pages have no boot data, so frappe-ui's size check needs the limit fetched, or an
// oversized file fails as an opaque network error instead of a readable message.
export function loadSizeLimit() {
	call("frappe.core.api.file.get_max_file_size")
		.then((limit) => limit && setConfig("maxFileSize", limit))
		.catch(() => {})
}

// One message per file, in the order they were picked.
export function sendFiles(call, thread, files) {
	return files.reduce(
		(chain, file) =>
			chain.then(() =>
				call("connect.api.messages.send_message", {
					thread,
					content: "",
					file_url: file.file_url,
					file_name: file.file_name,
					file_type: file.file_type,
					file_size: file.file_size,
				}),
			),
		Promise.resolve(),
	)
}

// Full "lucide-" class names: Icon renders the name as a class, and the Studio build only ships CSS
// for lucide-* strings it finds verbatim in page JSON and scripts -- a bare or concatenated name renders blank.
export function attachmentIcon(item) {
	const type = (item && item.file_type) || ""
	if (type.includes("wordprocessingml") || type === "application/msword") return "lucide-file-text"
	if (type.includes("presentationml") || type === "application/vnd.ms-powerpoint") return "lucide-monitor"
	if (type === "application/pdf") return "lucide-file"
	if (type.startsWith("image/")) return "lucide-image"
	return "lucide-file"
}

export function attachmentIconBg(item) {
	const type = (item && item.file_type) || ""
	if (type.includes("wordprocessingml") || type === "application/msword") return "var(--surface-blue-2)"
	if (type.includes("presentationml") || type === "application/vnd.ms-powerpoint") return "var(--surface-amber-2)"
	if (type === "application/pdf") return "var(--surface-red-2)"
	if (type.startsWith("image/")) return "var(--surface-green-2)"
	return "var(--surface-gray-2)"
}

export function attachmentIconColor(item) {
	const type = (item && item.file_type) || ""
	if (type.includes("wordprocessingml") || type === "application/msword") return "var(--ink-blue-6)"
	if (type.includes("presentationml") || type === "application/vnd.ms-powerpoint") return "var(--ink-amber-7)"
	if (type === "application/pdf") return "var(--ink-red-6)"
	if (type.startsWith("image/")) return "var(--ink-green-6)"
	return "var(--ink-gray-6)"
}

// `digits` is for the Files side panel, which shows "2.62 KB"; message bubbles keep whole KB.
// A same-origin file, saved under its own name rather than opened.
export function downloadAttachment(url, fileName) {
	const link = document.createElement("a")
	link.href = url
	link.download = fileName || ""
	link.click()
}

export function formatFileSize(bytes, digits = 0) {
	if (!bytes && bytes !== 0) return ""
	if (bytes < 1024) return bytes + " B"
	if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(digits) + " KB"
	return (bytes / (1024 * 1024)).toFixed(digits || 1) + " MB"
}
