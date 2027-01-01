import { reactive } from "vue"
import { leadForDeal } from "@app/utils/partnerDeals"

// Where a record's files are kept: a converted deal's are still on its lead, until the server
// moves them.
export function fileSource(page, record) {
	const lead = page === "deal" ? leadForDeal(record) : ""
	return lead ? { page: "lead", record: lead } : { page, record }
}

// Kept outside the component, which unmounts on every tab change, so the list and a deal's sample
// files are still there on the way back.
const records = new Map()

const sampleFiles = () =>
	[
		["Scope of work.pdf", 245760, "Priya Shah", 2],
		["Item master.xlsx", 88064, "Rahul Mehta", 72],
	].map(([name, size, by_name, hoursAgo]) => ({
		id: `sample-${name}`,
		name,
		size,
		by_name,
		at: new Date(Date.now() - hoursAgo * 3600000).toISOString(),
	}))

export function recordFiles(page, record) {
	const key = `${page}:${record}`
	if (!records.has(key)) {
		// `files` stays null until the first answer, so the empty state doesn't flash.
		records.set(key, reactive({ files: page === "deal" ? sampleFiles() : null, error: "" }))
	}
	return records.get(key)
}

// Told to the record's page, whose Activity tab lists the change. `file` is passed by a deal,
// whose Activity is kept in the page and not read back from the server.
export const FILES_CHANGED = "connect:files-changed"
export const announceChange = (text, file) => window.dispatchEvent(new CustomEvent(FILES_CHANGED, { detail: { text, file } }))

export const fileUrl = (page, name, file) =>
	`/api/method/connect.api.record_attachments.open_attachment?${new URLSearchParams({ page, name, file })}`

const ICONS = {
	"lucide-image": ["png", "jpg", "jpeg", "gif", "webp", "svg"],
	"lucide-file-spreadsheet": ["xls", "xlsx", "csv", "ods"],
	"lucide-file-video": ["mp4", "mov", "mkv", "avi", "webm"],
	"lucide-file-audio": ["mp3", "wav", "ogg", "flac", "m4a"],
	"lucide-file-archive": ["zip", "tar", "gz", "rar"],
}

export function fileIcon(name) {
	const extension = name.split(".").pop().toLowerCase()
	return Object.keys(ICONS).find((icon) => ICONS[icon].includes(extension)) || "lucide-file-text"
}
