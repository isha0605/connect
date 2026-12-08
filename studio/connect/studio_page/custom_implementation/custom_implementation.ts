// A customer's project (Customer Project), Pragati's project page: the name and its requirements
// as pills, then the partners in tabs (Quotes, Waiting, Suggested), with one partner's conversation
// open beside them. New projects go to nobody: the customer contacts the suggested partners they
// pick. Once a partner accepts the hire, the page is the hired path instead.
// Opened as /custom-implementation?project=CP-….

import { computed, onScopeDispose, ref, watch } from "vue"
import { viewerCurrency } from "@app/utils/money"
import { startTracking } from "@app/utils/tracking"
import { tierSeal } from "@app/utils/tierSeal"
import { useMyContext } from "@app/utils/myContext"
import { missingAnswers } from "@app/utils/projectDialog"
import { useProjectPartnerList } from "@app/utils/projectPartnerList"
import { usePartnerThread } from "@app/utils/partnerThread"
import { useRequirementPills } from "@app/utils/projectRequirementPills"
import { useHiredPath } from "@app/utils/hiredPath"
import { attachmentIcon, attachmentIconBg, attachmentIconColor, downloadAttachment, formatFileSize } from "@app/utils/chatAttachments"

export default function setup(context) {
	const myContext = useMyContext()
	startTracking(context)
	const { route, router, call, toast } = context
	const currency = () => viewerCurrency(myContext.data)

	// Same test Studio's own isEditor() uses. The editor opens pages with no query string, so there
	// the page shows the newest project instead, and grows to its full height.
	const inEditor = window.location.pathname.startsWith("/studio/")
	// Below 640px a row puts the price under the city and the actions under the firm.
	const isNarrow = useMediaQuery("(max-width: 639px)")

	// ---- Loading ----
	let projectName = String(route.query.project || "")
	const project = ref(null)
	const loadError = ref(false)
	const quotes = ref([])
	const suggestions = ref([])
	const partnersLoaded = ref(false)
	const appCatalog = ref({ apps: [], logos: {} })

	function loadProject(name) {
		projectName = name
		return call("connect.api.projects.get_project", { name })
			.then((data) => (project.value = data))
			.catch(() => (loadError.value = true))
	}

	function loadPartners() {
		if (!projectName) return Promise.resolve()
		return Promise.all([
			call("connect.api.projects.list_quotes", { name: projectName }).then((rows) => (quotes.value = rows || [])),
			call("connect.api.projects.list_suggested_partners", { name: projectName }).then((rows) => (suggestions.value = rows || [])),
		]).catch(() => toast.error("Couldn't load the partners. Try again."))
	}

	function reload() {
		loadProject(projectName)
		loadPartners()
	}

	function openProject(name) {
		Promise.all([loadProject(name), loadPartners()]).finally(() => {
			partnersLoaded.value = true
			list.chooseFirstTab()
		})
	}

	if (projectName) openProject(projectName)
	else if (inEditor) {
		call("connect.api.projects.list_projects")
			.then((rows) => {
				const first = (rows || []).find((row) => row.kind === "project")
				if (first) openProject(first.project)
				else loadError.value = true
			})
			.catch(() => (loadError.value = true))
	} else loadError.value = true

	call("connect.api.partner.list_partner_filter_options")
		.then((found) => (appCatalog.value = { apps: found?.apps || [], logos: found?.app_logos || {} }))
		.catch(() => {})

	const isLoadingProject = computed(() => !loadError.value && (!project.value || !partnersLoaded.value))

	// ---- The partners, by tab ----
	const list = useProjectPartnerList({
		project,
		quotes,
		suggestions,
		currency,
		route,
		router,
		actions: { hire, notInterested, cancelHireRequest: askCancelHireRequest, hide, restore, contact },
	})

	// ---- One partner's conversation, beside the list ----
	const thread = usePartnerThread({
		call,
		toast,
		project,
		currency,
		viewerName: () => myContext.data?.full_name || myContext.data?.user || "You",
		isHireRequestOpen: (partner) => project.value?.status === "Hiring" && project.value?.hired?.partner === partner,
		onSent: reload,
	})

	// A project missing an answer (made before a question was asked) asks for it first; the
	// questions then go to the partner themselves.
	const questionsOpen = ref(false)
	const questionsPartner = ref(null)
	function contact(row) {
		const missing = Object.keys(missingAnswers(project.value || {}))
		if (!missing.length) return thread.open(row)
		questionsPartner.value = { name: row.partner, company_name: row.name }
		questionsOpen.value = true
	}

	function openConversation(row) {
		thread.open(row)
	}

	function browsePartners() {
		router.push("/partner-directory")
	}

	function goToProjects() {
		router.push({ path: "/projects", query: { view: "list" } })
	}

	function openProfile(row) {
		router.push(`/partner-profile/${encodeURIComponent(row.partner)}`)
	}

	// A partner the customer hasn't written to has no thread yet: open one, so Messages has it.
	function openInMessages() {
		const partner = thread.partner.value
		if (!partner) return
		const found = partner.thread
			? Promise.resolve(partner.thread)
			: call("connect.api.contact.start_partner_thread", { partner: partner.partner }).then((result) => result.thread)
		found
			.then((name) => router.push({ path: "/messaging", query: { thread: name } }))
			.catch((error) => toast.error(error?.messages?.[0] || "Couldn't open the conversation. Try again."))
	}

	watch(quotes, (rows) => thread.follow(rows))
	const activePartner = computed(() => (thread.isOpen.value ? thread.partner.value?.partner : null))
	const showsPanel = computed(() => thread.isOpen.value)

	// Once hired, Message opens the hired partner's conversation beside the path. It already holds
	// the requirements (`quote`), so the composer offers none.
	function openHiredChat() {
		const hired = project.value?.hired
		if (!hired) return
		thread.open({
			partner: hired.partner,
			name: hired.company_name,
			logo: hired.logo,
			thread: hired.thread,
			quote: { brief_message: hired.brief_message, status: "Hired" },
		})
	}

	// ---- Hide, restore, not interested ----
	function hide(row, hidden) {
		call("connect.api.projects.set_partner_hidden", { name: projectName, partner: row.partner, hidden: hidden ? 1 : 0 })
			.then(() => {
				loadPartners()
				if (hidden) toast(`${row.company_name} hidden`, { action: { label: "Undo", onClick: () => hide(row, false) } })
				else toast.success(`${row.company_name} is back in Suggested`)
			})
			.catch((error) => toast.error(error?.messages?.[0] || "Couldn't do that. Try again."))
	}

	function setQuoteStatus(row, status, answer = {}) {
		return call("connect.api.projects.set_quote_status", { quote: row.name, status, ...answer }).then((counts) => {
			if (project.value) project.value = { ...project.value, ...counts }
			return loadPartners()
		})
	}

	function restore(row) {
		setQuoteStatus(row, "Quoted")
			.then(() => toast.success(`${row.company_name} is back in Quotes`))
			.catch((error) => toast.error(error?.messages?.[0] || "Couldn't restore that quote. Try again."))
	}

	// The dialog is the confirmation, so there's no Undo: Restore in Closed brings a quote back.
	const declineOpen = ref(false)
	const declineRow = ref(null)
	const declining = ref(false)
	const declineTitle = computed(() => `Not interested in ${declineRow.value?.company_name || "this quote"}`)
	function notInterested(row) {
		declineRow.value = row
		declineOpen.value = true
	}

	function confirmNotInterested({ reasons, note }) {
		const row = declineRow.value
		if (!row || declining.value) return
		declining.value = true
		setQuoteStatus(row, "Not Interested", { reasons: JSON.stringify(reasons), note })
			.then(() => {
				declineOpen.value = false
				toast.success(`Sent to ${row.company_name}`)
				list.tab.value = "closed"
			})
			.catch((error) => toast.error(error?.messages?.[0] || "Couldn't update that quote. Try again."))
			.finally(() => (declining.value = false))
	}

	// ---- Hiring: the shared dialog agrees the terms, then the partner has 7 days to answer ----
	const hireOpen = ref(false)
	const hireRow = ref(null)
	function hire(row) {
		hireRow.value = row
		hireOpen.value = true
	}

	function onHired(data) {
		project.value = data
		loadPartners()
	}

	// The dialog is the confirmation, and the partner reads the reason in their thread.
	const cancelRequestOpen = ref(false)
	const cancelReason = ref("")
	const cancelling = ref(false)
	function askCancelHireRequest() {
		cancelReason.value = ""
		cancelRequestOpen.value = true
	}

	function cancelHireRequest() {
		const reason = cancelReason.value.trim()
		if (cancelling.value || !reason) return
		cancelling.value = true
		call("connect.api.projects.cancel_hire_request", { name: projectName, reason })
			.then((data) => {
				cancelRequestOpen.value = false
				project.value = data
				loadPartners()
				toast.success(`Hire request to ${data.company_name} withdrawn`)
			})
			.catch((error) => toast.error(error?.messages?.[0] || "Couldn't cancel the request. Try again."))
			.finally(() => (cancelling.value = false))
	}

	// How the last hire request ended, above the list: the firm's row has left Quotes by then.
	const DISMISSED_KEY = "connect:dismissed-hire-notice:"
	const dismissedNotice = ref(readDismissed())
	const hireNotice = computed(() => {
		if (project.value?.status !== "Shared") return null
		const declined = quotes.value
			.filter((row) => row.status === "Hire Declined" && row.name !== dismissedNotice.value)
			.sort((a, b) => new Date(b.responded_on || 0).getTime() - new Date(a.responded_on || 0).getTime())[0]
		if (!declined) return null
		const reason = declined.decline_reason ? `: “${declined.decline_reason}”` : ""
		return { quote: declined.name, title: `${declined.company_name} declined the hire`, detail: reason }
	})
	function dismissHireNotice() {
		dismissedNotice.value = hireNotice.value?.quote || ""
		try {
			window.localStorage.setItem(DISMISSED_KEY + projectName, dismissedNotice.value)
		} catch {
			// Storage blocked: the notice comes back on the next visit.
		}
	}

	function readDismissed() {
		try {
			return window.localStorage.getItem(DISMISSED_KEY + projectName) || ""
		} catch {
			return ""
		}
	}

	// ---- The header ----
	const projectTitle = computed(() => project.value?.project_name || "Project")
	const breadcrumbItems = computed(() => [
		// The list itself: plain /projects would open this project again when it is the only one.
		{ label: "Projects", route: { path: "/projects", query: { view: "list" } } },
		{ label: projectTitle.value },
	])

	// The title is the rename: click it and type, saved on leaving it. Enter saves, Esc puts the old
	// name back. The field keeps its own text while typing, so typing doesn't re-render the page.
	let renameRequest = 0
	function saveTitle(event) {
		const title = String(event?.target?.value || "").trim()
		const previous = project.value?.project_name || ""
		if (!title || title === previous) {
			if (event?.target) event.target.value = previous
			return
		}
		const request = ++renameRequest
		project.value = { ...project.value, project_name: title }
		call("connect.api.projects.rename_project", { name: projectName, project_name: title })
			.then((data) => {
				if (request !== renameRequest) return
				project.value = { ...project.value, project_name: data.project_name }
				toast.success("Project renamed")
			})
			.catch((error) => {
				if (request !== renameRequest) return
				project.value = { ...project.value, project_name: previous }
				toast.error(error?.messages?.[0] || "Couldn't rename the project. Try again.")
			})
	}

	function onTitleKey(event) {
		if (event.key === "Enter") {
			event.preventDefault()
			event.target.blur()
		}
		if (event.key === "Escape") {
			event.target.value = project.value?.project_name || ""
			event.target.blur()
		}
	}

	const pills = useRequirementPills({ project, appCatalog })

	// ---- The requirements, read back (and edited) ----
	const requirementsOpen = ref(false)
	const requirementsCard = ref(null)
	function viewRequirements() {
		requirementsCard.value = null
		requirementsOpen.value = true
	}

	// The current card opens the project itself, as Messages does, so the dialog has Edit;
	// an older card shows the version it carried.
	function viewCard(row) {
		if (thread.isCurrentBrief(row)) return viewRequirements()
		requirementsCard.value = row.card
		requirementsOpen.value = true
	}

	function onRequirementsUpdated(updated) {
		project.value = updated
		loadPartners()
		thread.reload()
	}

	// ---- Once hired ----
	const hiredPath = useHiredPath({ call, toast, router, project })

	// Every hire step and quote posts in a partner's thread, so a message there means the project moved.
	function onThreadMessage(payload) {
		thread.onThreadMessage(payload)
		const threads = new Set([project.value?.hired?.thread, ...quotes.value.map((row) => row.thread)])
		if (payload?.thread && threads.has(payload.thread)) reload()
	}
	context.socket?.on("connect_new_message", onThreadMessage)
	onScopeDispose(() => context.socket?.off("connect_new_message", onThreadMessage))

	return {
		myContext,
		inEditor,
		isNarrow,
		project,
		loadError,
		isLoadingProject,
		projectTitle,
		breadcrumbItems,
		saveTitle,
		onTitleKey,
		...pills,
		requirementsOpen,
		requirementsCard,
		viewRequirements,
		viewCard,
		onRequirementsUpdated,
		tabs: list.tabs,
		tab: list.tab,
		partnerRows: list.visibleRows,
		emptyState: list.emptyState,
		activePartner,
		openConversation,
		tierSeal,
		threadPartner: thread.partner,
		threadRows: thread.rows,
		threadPending: thread.pending,
		threadAttached: thread.attached,
		threadWithRequirements: thread.withRequirements,
		threadNotSent: thread.notSent,
		threadDraftLine: thread.draftLine,
		threadPlaceholder: thread.placeholder,
		threadCanSend: thread.canSend,
		deletingMessage: thread.deletingMessage,
		setThreadDraft: thread.setDraft,
		threadFiles: thread.files,
		pickThreadFiles: thread.pickFiles,
		removeThreadFile: thread.removeFile,
		attachmentIcon,
		attachmentIconBg,
		attachmentIconColor,
		formatFileSize,
		downloadAttachment,
		hireFromChat: () => hire(thread.partner.value?.quote),
		closeThread: thread.close,
		sendMessage: thread.send,
		undoSend: thread.undo,
		onComposerKey: thread.onComposerKey,
		toggleFold: thread.toggleFold,
		attachRequirements: () => thread.setAttached(true),
		detachRequirements: () => thread.setAttached(false),
		messageMenu: thread.messageMenu,
		openProfile,
		goToProjects,
		browsePartners,
		askDeleteMessage: thread.askDelete,
		confirmDeleteMessage: thread.confirmDelete,
		openInMessages,
		showsPanel,
		questionsOpen,
		questionsPartner,
		hireOpen,
		hireRow,
		onHired,
		declineOpen,
		declining,
		declineTitle,
		confirmNotInterested,
		cancelRequestOpen,
		cancelReason,
		cancelling,
		askCancelHireRequest,
		cancelHireRequest,
		hireNotice,
		dismissHireNotice,
		hired: hiredPath.hired,
		isHired: hiredPath.isHired,
		isLive: hiredPath.isLive,
		hiredName: hiredPath.hiredName,
		hiredSteps: hiredPath.steps,
		setUpHosting: hiredPath.setUpHosting,
		openHostingDocs: hiredPath.openHostingDocs,
		copyReferralCode: hiredPath.copyReferralCode,
		answeringLive: hiredPath.answeringLive,
		notLiveYet: hiredPath.notLiveYet,
		completing: hiredPath.completing,
		markComplete: hiredPath.markComplete,
		reviewAskOpen: hiredPath.reviewAskOpen,
		canReview: hiredPath.canReview,
		reviewAction: { label: "Write a review", onClick: hiredPath.reviewPartner },
		reviewPartner: hiredPath.reviewPartner,
		openHiredChat,
		reload,
	}
}

function useMediaQuery(query) {
	const media = window.matchMedia(query)
	const matches = ref(media.matches)
	const onChange = (event) => (matches.value = event.matches)
	media.addEventListener("change", onChange)
	onScopeDispose(() => media.removeEventListener("change", onChange))
	return matches
}
