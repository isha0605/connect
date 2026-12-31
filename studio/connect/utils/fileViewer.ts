import { createApp, h } from "vue"
import { toast } from "frappe-ui"
import FileViewer from "../studio_components/FileViewer.vue"
import { downloadAttachment } from "@app/utils/chatAttachments"
import { getPreviewKind } from "@app/utils/messageFiles"

// Images, PDFs, video and audio open over the page; anything else downloads.
const isViewable = (name) => {
	const kind = getPreviewKind({ file_name: name })
	return Boolean(kind) && (kind !== "document" || /\.pdf$/i.test(name))
}

/** Opens one of `files` ({ name, href, link?, meta? }): a link in a new tab, a file the browser
 * can show in the viewer with the others it can, anything else as a download. */
export function openFile(file, files = [file]) {
	if (file.link) return window.open(file.link, "_blank", "noopener")
	if (!file.href) return toast.info("This is a sample file.")
	if (!isViewable(file.name)) return downloadAttachment(file.href, file.name)

	const viewable = files.filter((other) => !other.link && other.href && isViewable(other.name))
	const opener = document.activeElement
	// Focus goes back only to someone using the keyboard; after a click it would ring the row.
	const isKeyboard = opener?.matches(":focus-visible")
	const host = document.body.appendChild(document.createElement("div"))
	const close = () => {
		app.unmount()
		host.remove()
		if (isKeyboard) opener.focus()
	}
	const app = createApp({
		render: () =>
			h(FileViewer, { files: viewable, start: viewable.findIndex((other) => other.href === file.href), onClose: close }),
	})
	app.mount(host)
}
