// How a file sent in a chat opens when clicked, the same on every page that shows a chat:
// an image, video, audio or PDF in the page's own viewer, so the chat stays in the same window,
// and anything else (a .pptx, .docx, .csv, .zip) as a download. HTML and SVG never open in the
// viewer: on Connect's own domain, an uploaded one could run script as the viewer.

export type FileOpening = "viewer" | "download"
export type PreviewKind = "image" | "video" | "audio" | "document"

type ChatFile = { file_type?: string; file_name?: string; attachment?: string }

// Each kind by its MIME type, or by the name for an older message without one.
const PREVIEW_KINDS: { kind: PreviewKind; type: RegExp; extension: RegExp }[] = [
	{ kind: "image", type: /^image\/(png|jpe?g|gif|webp)$/, extension: /\.(png|jpe?g|gif|webp)$/i },
	{ kind: "video", type: /^video\/(mp4|webm|quicktime)$/, extension: /\.(mp4|webm|mov)$/i },
	{ kind: "audio", type: /^audio\//, extension: /\.(mp3|wav|ogg)$/i },
	{ kind: "document", type: /^(application\/pdf|text\/plain)$/, extension: /\.(pdf|txt)$/i },
]

/** What the viewer shows for a file (see ChatFilePreview.vue); null for a file it can't show. */
export function getPreviewKind(file: ChatFile): PreviewKind | null {
	const name = file.file_name || file.attachment || ""
	const match = PREVIEW_KINDS.find((row) => (file.file_type ? row.type.test(file.file_type) : row.extension.test(name)))
	return match ? match.kind : null
}

export function getFileOpening(file: ChatFile): FileOpening {
	return getPreviewKind(file) ? "viewer" : "download"
}
