// How a file sent in a chat opens when clicked, the same on every page that shows a chat:
// an image in the page's own viewer, a file the browser shows itself in a new tab, and
// anything else (a .pptx, .docx, .zip) as a download. A tab can't show those: it would only
// flash open and save the file under the server's on-disk name. HTML and SVG never open in a
// tab or the viewer: on Connect's own domain, an uploaded one could run script as the viewer.

export type FileOpening = "viewer" | "tab" | "download"

const IMAGE_TYPE = /^image\/(png|jpe?g|gif|webp)$/
const TAB_TYPE = /^(video\/|audio\/|text\/(plain|csv)$|application\/pdf$)/
const IMAGE_EXTENSION = /\.(png|jpe?g|gif|webp)$/i
const TAB_EXTENSION = /\.(pdf|mp4|webm|mov|mp3|wav|ogg|txt|csv)$/i

/** Decided by the stored MIME type, or by the name for an older message without one. */
export function getFileOpening(file: { file_type?: string; file_name?: string; attachment?: string }): FileOpening {
	const name = file.file_name || file.attachment || ""
	if (file.file_type ? IMAGE_TYPE.test(file.file_type) : IMAGE_EXTENSION.test(name)) return "viewer"
	if (file.file_type ? TAB_TYPE.test(file.file_type) : TAB_EXTENSION.test(name)) return "tab"
	return "download"
}

export function openInNewTab(url: string) {
	window.open(url, "_blank", "noopener")
}
