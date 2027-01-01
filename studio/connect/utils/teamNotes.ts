import { computed, ref } from "vue"
import { dialog, toast } from "frappe-ui"
import { clockOrDate, copyText, toTime } from "@app/utils/partnerRecords"

// The Notes tab of a lead, customer or deal: the team's own, as Frappe CRM's note cards, pinned
// ones first. `store` saves each change; it has add, update(id), pin(id) and remove(id).
export function useTeamNotes({ data, store }) {
	const noteOpen = ref(false)
	const noteEditing = ref("")
	const noteTitle = ref("")
	const noteDraft = ref("")
	const savingNote = ref(false)

	// Says so when a change couldn't be saved, and leaves its dialog open.
	async function save(change, done) {
		if (savingNote.value) return false
		savingNote.value = true
		try {
			await change()
			toast.success(done)
			return true
		} catch (error) {
			toast.error(error?.messages?.[0] || "Couldn't save the note.")
			return false
		} finally {
			savingNote.value = false
		}
	}

	const notes = computed(() =>
		[...(data.value?.notes || [])]
			.sort((a, b) => Number(b.pinned) - Number(a.pinned) || toTime(b.at) - toTime(a.at))
			.map((note) => ({
				...note,
				byName: note.by_name,
				time: clockOrDate(toTime(note.at)),
				pinnedText: "Pinned",
				menu: menuOf(note),
			})),
	)

	function menuOf(note) {
		return [
			{ label: "Edit", icon: "lucide-pencil", onClick: () => openNoteCard(note) },
			{
				label: note.pinned ? "Unpin" : "Pin to top",
				icon: note.pinned ? "lucide-pin-off" : "lucide-pin",
				onClick: () => save(() => store.pin(note.id, !note.pinned), note.pinned ? "Note unpinned" : "Note pinned"),
			},
			{ label: "Copy link", icon: "lucide-link", onClick: () => copyText(noteLink(note), toast, "Link copied") },
			{ label: "Delete", icon: "lucide-trash-2", theme: "red", onClick: () => deleteNote(note) },
		]
	}

	const noteLink = (note) => `${window.location.origin}${window.location.pathname}?note=${note.id}`

	function openNote() {
		openNoteCard({ id: "", title: "", text: "" })
	}

	function openNoteCard(note) {
		noteEditing.value = note.id
		noteTitle.value = note.title
		noteDraft.value = note.text
		noteOpen.value = true
	}

	// A copied note link opens that note.
	function openLinkedNote(id) {
		const note = data.value?.notes.find((row) => row.id === id)
		if (note) openNoteCard(note)
	}

	async function saveNote() {
		const values = { title: noteTitle.value.trim(), content: noteDraft.value.trim() }
		if (!values.title) return
		const id = noteEditing.value
		const saved = id
			? await save(() => store.update(id, values), "Note saved")
			: await save(() => store.add(values), "Note added")
		if (saved) noteOpen.value = false
	}

	function deleteNote(note) {
		dialog.confirm({
			title: "Delete note?",
			message: `"${note.title}" will be deleted for your whole team.`,
			confirmLabel: "Delete",
			theme: "red",
			size: "sm",
			onConfirm: async ({ close }) => {
				if (await save(() => store.remove(note.id), "Note deleted")) close()
			},
		})
	}

	return {
		noteOpen,
		noteEditing,
		noteTitle,
		noteDraft,
		savingNote,
		notes,
		openNote,
		openNoteCard,
		openLinkedNote,
		saveNote,
		closeNote: () => (noteOpen.value = false),
	}
}
