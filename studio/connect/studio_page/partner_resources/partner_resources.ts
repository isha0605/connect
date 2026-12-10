// The partner's Resources: folders of files Frappe shares with partners (pitch decks, brochures and
// so on), and links to help and learning. ?folder= opens one folder. Each file is private: its link
// downloads only for someone on a partner's team (see connect.permissions).

import { computed, ref, watch } from "vue"
import { startTracking } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"

const API = "connect.api.partner_resources"

const FILE_TYPES = {
	PDF: { icon: "lucide-file-text", color: "var(--ink-red-6)" },
	Slides: { icon: "lucide-presentation", color: "var(--ink-orange-6)" },
	Image: { icon: "lucide-image", color: "var(--ink-violet-6)" },
	ZIP: { icon: "lucide-file-archive", color: "var(--ink-gray-6)" },
	Link: { icon: "lucide-link", color: "var(--ink-blue-6)" },
	Other: { icon: "lucide-file", color: "var(--ink-gray-6)" },
}

const HELP_LINKS = [
	{ label: "Documentation", note: "Frappe Framework, ERPNext and other apps", href: "https://docs.frappe.io", icon: "lucide-book-open" },
	{ label: "Partner guide", note: "Tiers, leads and how to grow", href: "https://docs.frappe.io/partner-guide/guide-for-new-partners", icon: "lucide-compass" },
	{ label: "Sales Bootcamp", note: "5 hours of recorded sales training", href: "https://school.frappe.io/lms/courses/frappe-sales-bootcamp", icon: "lucide-graduation-cap" },
	{ label: "Community forum", note: "Answered by Frappe users", href: "https://discuss.frappe.io", icon: "lucide-messages-square" },
	{ label: "Raise a support ticket", note: "For a bug in a Frappe product", href: "https://support.frappe.io", icon: "lucide-life-buoy" },
]

// Binary units, as the file sizes Frappe stores are bytes.
function formatSize(bytes) {
	if (!bytes) return ""
	const units = ["B", "KB", "MB", "GB"]
	const power = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1)
	const size = bytes / 1024 ** power
	return `${power < 2 ? Math.round(size) : size.toFixed(1)} ${units[power]}`
}

// A link shows the site it opens, so a partner knows where they are going.
function toFile(row) {
	const type = FILE_TYPES[row.file_type] || FILE_TYPES.Other
	const details = row.link ? new URL(row.link).hostname : formatSize(row.file_size_bytes)
	return {
		name: row.name,
		title: row.title,
		downloadLabel: `${row.link ? "Open" : "Download"} ${row.title}`,
		href: row.link || row.file_url,
		icon: type.icon,
		color: type.color,
		meta: [row.file_type, details].filter(Boolean).join(" · "),
	}
}

function errorText(error, fallback) {
	if (error?.exc_type === "DoesNotExistError") return "This folder doesn't exist."
	if (error?.exc_type === "PermissionError") return "Only a partner's team can see resources."
	return fallback
}

export default function setup(context) {
	startTracking(context)
	const { router, route } = context

	// ---- The folders ----
	const folders = ref([])
	const isLoadingFolders = ref(true)
	const foldersError = ref("")

	context
		.call(`${API}.list_resource_folders`)
		.then((rows) => (folders.value = rows))
		.catch((error) => (foldersError.value = errorText(error, "Couldn't load the files. Refresh the page to try again.")))
		.finally(() => (isLoadingFolders.value = false))

	const foldersEmpty = computed(() => !isLoadingFolders.value && !foldersError.value && !folders.value.length)
	const folderMessage = computed(() => {
		if (isLoadingFolders.value) return "Loading files…"
		if (foldersError.value) return foldersError.value
		return ""
	})

	// ---- One folder: the ?folder= query ----
	const openFolder = computed(() => String(route.query.folder || ""))
	const folder = ref(null)
	const isLoadingFiles = ref(false)
	const filesError = ref("")

	watch(
		openFolder,
		(name) => {
			folder.value = null
			filesError.value = ""
			if (!name) return

			isLoadingFiles.value = true
			context
				.call(`${API}.list_folder_resources`, { folder: name })
				.then((row) => {
					if (name === openFolder.value) folder.value = row
				})
				.catch((error) => (filesError.value = errorText(error, "Couldn't load this folder. Refresh the page to try again.")))
				.finally(() => (isLoadingFiles.value = false))
		},
		{ immediate: true },
	)

	const files = computed(() => (folder.value?.files || []).map(toFile))
	const filesEmpty = computed(() => !isLoadingFiles.value && !filesError.value && !!folder.value && !files.value.length)
	const filesMessage = computed(() => {
		if (isLoadingFiles.value) return "Loading files…"
		if (filesError.value) return filesError.value
		return ""
	})

	return {
		myContext: useMyContext(),
		breadcrumbItems: computed(() => {
			const items = [{ label: "Resources", route: "/resources" }]
			if (openFolder.value) items.push({ label: folder.value?.name || openFolder.value })
			return items
		}),
		folderCards: computed(() =>
			folders.value.map((row) => ({
				name: row.name,
				to: { query: { folder: row.name } },
				count: `${row.file_count} ${row.file_count === 1 ? "file" : "files"}`,
			})),
		),
		folderMessage,
		foldersEmpty,
		helpLinks: HELP_LINKS,
		openFolder,
		files,
		filesMessage,
		filesEmpty,
		hasFilesError: computed(() => !!filesError.value),
		showAllFolders: () => router.push({ query: {} }),
	}
}
