// One partner's conversation beside a project's partners (Pragati's ProjectThreadPanel): a view of
// the thread Messages shows, not a second inbox. For a partner who doesn't have the project yet,
// the requirements wait in the composer like an attachment and go out with the note; removing
// them leaves an ordinary message, for a question first. Every send waits a few seconds on the
// message itself, with Undo, before it goes. Files picked with the paperclip go out after it.
//
// The typed text stays out of Vue's reactivity: every ref change re-renders the whole Studio page,
// which lags typing. Only whether the box is empty is reactive.

import { computed, nextTick, ref } from "vue"
import { moneyFor } from "@app/utils/money"
import { signedInUser } from "@app/utils/myContext"
import { sendFiles, useDraftAttachments } from "@app/utils/chatAttachments"

const SEND_HOLD_MS = 5000
const EVENT_TYPES = ["System"]
const COMPOSER = '[data-component-id="tp-composer"]'

export function usePartnerThread({ call, toast, project, currency, viewerName, isHireRequestOpen, onSent }) {
	// The row the panel is for: { partner, name, logo, thread, quote, suggestion }. It stays after
	// the panel closes, so the panel slides shut with its conversation still in it.
	const partner = ref(null)
	const shown = ref(false)
	const messages = ref([])
	const names = ref({})
	// Each member's side, so a message from the partner's side carries its tag, as on Messages.
	const sides = ref({})
	let draftText = ""
	const hasText = ref(false)
	const attached = ref(true)
	const outbox = ref([])
	const unfolded = ref(false)
	const deletingMessage = ref(null)
	// Uploads need a thread, so a partner not written to yet gets one when a file is picked.
	const files = useDraftAttachments({ toast, threadFor: () => openThread(partner.value) })

	const isOpen = computed(() => shown.value && !!partner.value)
	const thread = computed(() => partner.value?.thread || null)
	const notSent = computed(
		() => !!partner.value && !partner.value.quote && !pendingFor(partner.value.partner).some((entry) => entry.kind === "brief"),
	)
	const withRequirements = computed(() => notSent.value && attached.value)
	const draftLine = computed(() => String(project.value?.description || "").trim().split("\n")[0])
	const pending = computed(() => (partner.value ? pendingFor(partner.value.partner) : []))
	const placeholder = computed(() => (withRequirements.value ? "Add a note (optional)" : "Type a message..."))
	const canSend = computed(
		() => !files.isUploading.value && (withRequirements.value || hasText.value || files.hasReady.value),
	)

	function pendingFor(name) {
		return outbox.value.filter((entry) => entry.partner === name)
	}

	function setDraft(text) {
		draftText = text
		hasText.value = !!text.trim()
	}

	// After the render the change causes, which puts the field back as it was.
	function fillComposer(text) {
		setDraft(text)
		nextTick(() => {
			const box = document.querySelector(COMPOSER)
			if (box) box.value = text
		})
	}

	// The partner's row as the list now has it: once sent, it has a quote and a thread.
	function follow(rows) {
		const open = partner.value
		const quote = open && rows.find((row) => row.partner === open.partner)
		if (quote && quote !== open.quote) partner.value = { ...open, quote, thread: quote.thread || open.thread }
	}

	function open(row) {
		files.discard()
		partner.value = row
		shown.value = true
		fillComposer("")
		attached.value = true
		unfolded.value = false
		messages.value = []
		names.value = {}
		sides.value = {}
		if (row.thread) load(row.thread)
	}

	function close() {
		shown.value = false
	}

	// Realtime skips the sender, so their own change shows by reading the thread again.
	function reload() {
		if (thread.value) load(thread.value)
	}

	function load(name) {
		call("connect.api.threads.get_thread_messages", { thread: name })
			.then((rows) => {
				if (thread.value !== name) return
				messages.value = (rows || []).slice().reverse()
				scrollToEnd()
			})
			.catch(() => toast.error("Couldn't load the conversation. Try again."))
		call("connect.api.threads.get_thread_member_profiles", { thread: name })
			.then((rows) => (names.value = Object.fromEntries((rows || []).map((row) => [row.name, row.full_name || row.name]))))
			.catch(() => {})
		call("connect.api.threads.get_thread_members", { thread: name })
			.then((rows) => (sides.value = Object.fromEntries((rows || []).map((row) => [row.user, row.side]))))
			.catch(() => {})
		call("connect.api.threads.mark_thread_read", { thread: name }).catch(() => {})
	}

	// A message in this thread, from anyone, while it is open.
	function onThreadMessage(payload) {
		if (payload?.thread && payload.thread === thread.value) load(thread.value)
	}

	// ---- Sending, held for Undo ----
	function send() {
		if (!partner.value || !canSend.value) return
		const entry = {
			id: `${Date.now()}-${Math.random()}`,
			partner: partner.value.partner,
			row: partner.value,
			kind: withRequirements.value ? "brief" : "text",
			body: draftText.trim(),
			files: files.take(),
		}
		entry.timer = setTimeout(() => commit(entry), SEND_HOLD_MS)
		outbox.value = [...outbox.value, entry]
		fillComposer("")
		scrollToEnd()
	}

	function undo(id) {
		const entry = outbox.value.find((item) => item.id === id)
		if (!entry) return
		clearTimeout(entry.timer)
		outbox.value = outbox.value.filter((item) => item.id !== id)
		if (entry.kind === "brief") attached.value = true
		files.restore(entry.files)
		if (entry.body && !hasText.value) fillComposer(entry.body)
	}

	function commit(entry) {
		outbox.value = outbox.value.filter((item) => item.id !== entry.id)
		const request = entry.kind === "brief" ? sendRequirements(entry) : sendText(entry)
		request
			.then((threadName) => sendFiles(call, threadName, entry.files).then(() => showThread(entry.partner, threadName)))
			.catch((error) => {
				toast.error(error?.messages?.[0] || "Couldn't send that. Try again.")
				if (partner.value?.partner === entry.partner && entry.body && !hasText.value) fillComposer(entry.body)
			})
	}

	function sendRequirements(entry) {
		return call("connect.api.projects.start_project_with_partner", {
			partner: entry.partner,
			project: project.value.name,
			note: entry.body,
		}).then((result) => {
			toast.success(`Requirements sent to ${entry.row.name}`)
			onSent()
			return result.thread
		})
	}

	function sendText(entry) {
		return openThread(entry.row).then((name) =>
			entry.body ? call("connect.api.messages.send_message", { thread: name, content: entry.body }).then(() => name) : name,
		)
	}

	// The partner's thread, opened if they haven't been written to yet.
	function openThread(row) {
		if (row.thread) return Promise.resolve(row.thread)
		return call("connect.api.contact.start_partner_thread", { partner: row.partner }).then((result) => {
			if (partner.value?.partner === row.partner) partner.value = { ...partner.value, thread: result.thread }
			return result.thread
		})
	}

	function showThread(name, threadName) {
		if (partner.value?.partner !== name) return
		partner.value = { ...partner.value, thread: threadName }
		load(threadName)
	}

	function onComposerKey(event) {
		if (event.key !== "Enter" || event.shiftKey || event.ctrlKey || event.metaKey || event.altKey) return
		event.preventDefault()
		send()
	}

	// ---- Deleting your own message ----
	function askDelete(row) {
		deletingMessage.value = row
	}

	function confirmDelete() {
		const row = deletingMessage.value
		deletingMessage.value = null
		if (!row) return
		call("connect.api.messages.delete_message", { message: row.name })
			.then(() => {
				toast.success("Message deleted")
				load(thread.value)
			})
			.catch((error) => toast.error(error?.messages?.[0] || "Couldn't delete the message. Try again."))
	}

	// ---- What the panel draws ----
	// Talk from before this project's requirements reached the partner is folded under one line,
	// so another project's quote can't read as this one's. With the project not sent to them yet,
	// all of it is earlier.
	const rows = computed(() => {
		const all = messages.value
		const found = all.findIndex(isThisProjectsBrief)
		const start = found === -1 ? all.length : found
		const earlier = all.slice(0, start)
		if (!earlier.length) return withDays(all)
		const fold = { key: "fold", type: "fold", label: "Earlier messages", action: unfolded.value ? "Hide" : "Show" }
		return [fold, ...(unfolded.value ? withDays(earlier) : []), { key: "rule", type: "rule" }, ...withDays(all.slice(start))]
	})

	function isThisProjectsBrief(message) {
		if (message.name === partner.value?.quote?.brief_message) return true
		return message.message_type === "Requirement" && parseCard(message)?.project === project.value?.name
	}

	// A centred day line wherever the day changes.
	function withDays(list) {
		let day = ""
		return list.flatMap((message) => {
			const thisDay = new Date(message.creation).toDateString()
			const line = thisDay !== day ? [{ key: `day-${message.name}`, type: "day", label: dayLabel(message.creation) }] : []
			day = thisDay
			return [...line, messageRow(message)]
		})
	}

	function messageRow(message) {
		const isYou = message.sender === signedInUser()
		const base = { key: message.name, name: message.name, time: timeLabel(message.creation) }
		if (EVENT_TYPES.includes(message.message_type)) {
			return { ...base, type: "event", label: `${message.customer_content || message.content} · ${base.time}` }
		}
		const card = parseCard(message)
		return {
			...base,
			type: "message",
			kind: message.message_type,
			isYou,
			author: isYou ? "You" : names.value[message.sender] || partner.value?.name || "",
			sideLabel: sides.value[message.sender] && sides.value[message.sender] !== "Customer" ? sides.value[message.sender] : "",
			avatarLabel: isYou ? viewerName() : partner.value?.name,
			body: message.message_type === "Text" ? message.content : "",
			card,
			description: card?.description || "",
			price: card?.amount ? moneyFor(card.amount, card.currency, currency()) : "",
			weeks: card?.weeks ? `about ${card.weeks} weeks` : "",
			hireLine: card?.amount ? `${moneyFor(card.amount, card.currency, currency())} · ${card.weeks} weeks` : "",
			isHireWaiting: message.message_type === "Hire Request" && isHireRequestOpen(partner.value?.partner),
			fileName: message.file_name || "",
			fileUrl: message.attachment || "",
			meetingLine: message.message_type === "Meeting" ? card?.title || "Scheduled a call" : "",
			canDelete: isYou && message.message_type === "Text",
			...(message.message_type === "Quote" ? quoteFields(message, card) : {}),
		}
	}

	// A quote reads as it does on Messages: its project, the file sent with it, where it stands,
	// and Hire while it is the partner's current quote and the project can still hire.
	function quoteFields(message, card) {
		const row = partner.value?.quote
		const isReplaced = messages.value.some(
			(other) => other.message_type === "Quote" && other.creation > message.creation && parseCard(other)?.quote === card?.quote,
		)
		const isCurrent = !isReplaced && (!card?.quote || card.quote === row?.name)
		return {
			quoteLabel: project.value?.project_name ? `Quote · ${project.value.project_name}` : "Quote",
			quoteStatus: isReplaced ? "Replaced by a newer quote" : (isCurrent && QUOTE_STATUS_LABELS[row?.status]) || "",
			isQuoteReplaced: isReplaced,
			canHire: isCurrent && HIREABLE_STATUSES.includes(row?.status) && project.value?.status !== "Hiring",
			hireLabel: `Hire ${partner.value?.name || "this partner"}`,
			file: message.attachment
				? { attachment: message.attachment, file_name: message.file_name, file_type: message.file_type, file_size: message.file_size }
				: null,
		}
	}

	function toggleFold() {
		unfolded.value = !unfolded.value
	}

	// Removing the requirements leaves an ordinary message; the toolbar attaches them again.
	function setAttached(value) {
		attached.value = value
	}

	function messageMenu(row) {
		return [{ label: "Delete message", icon: "lucide-trash-2", theme: "red", onClick: () => askDelete(row) }]
	}

	return {
		partner,
		isOpen,
		rows,
		pending,
		setDraft,
		attached,
		withRequirements,
		notSent,
		draftLine,
		placeholder,
		canSend,
		files: files.files,
		pickFiles: files.pick,
		removeFile: files.remove,
		deletingMessage,
		open,
		follow,
		close,
		reload,
		isCurrentBrief: (row) => row?.name === partner.value?.quote?.brief_message,
		send,
		undo,
		onComposerKey,
		toggleFold,
		setAttached,
		messageMenu,
		askDelete,
		confirmDelete,
		onThreadMessage,
	}
}

const QUOTE_STATUS_LABELS = { "Hire Requested": "Hire requested", Hired: "Hired", "Not Interested": "Not taken forward" }
const HIREABLE_STATUSES = ["Quoted", "Interested"]

function parseCard(message) {
	if (!["Requirement", "Quote", "Hire Request", "Meeting"].includes(message.message_type)) return null
	try {
		return JSON.parse(message.content)
	} catch {
		return null
	}
}

// "2:09 pm" today, "Dec 2" before.
function timeLabel(at) {
	const date = new Date(at)
	if (date.toDateString() === new Date().toDateString()) {
		return date.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" }).toLowerCase()
	}
	return date.toLocaleDateString("en-US", { month: "short", day: "numeric" })
}

// "Today", "Yesterday", the weekday within a week, then the date.
function dayLabel(at) {
	const date = new Date(at)
	const days = Math.round((new Date(new Date().toDateString()).getTime() - new Date(date.toDateString()).getTime()) / 864e5)
	if (days === 0) return "Today"
	if (days === 1) return "Yesterday"
	if (days < 7) return date.toLocaleDateString("en-US", { weekday: "long" })
	return date.toLocaleDateString("en-US", { month: "short", day: "numeric" })
}

function scrollToEnd() {
	nextTick(() => {
		const feed = document.querySelector('[data-component-id="tp-feed"]')
		if (feed) feed.scrollTop = feed.scrollHeight
	})
}
