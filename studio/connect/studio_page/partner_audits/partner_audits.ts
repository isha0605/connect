// The partner's Audits: the audits Frappe ran for them and, inside each, the non-conformances (NCs)
// the auditor raised. The team answers an open NC and asks for audits here; Frappe's auditors review
// and schedule them in Desk. Only the partner's Owners and Admins can open it. openAudit is a page variable, so the editor can show an audit from
// the Data panel.

import { computed, onScopeDispose, ref, watch } from "vue"
import { useFileUpload } from "frappe-ui"
import { startTracking } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"

const AUDIT_STATUSES = ["Requested", "Scheduled", "In Progress", "Completed", "On Hold", "Cancelled"]
// Partner Audit allows one of these at a time, so Request for audit hides while one exists.
const OPEN_AUDIT_STATUSES = ["Requested", "Scheduled", "In Progress"]
const AUDIT_TYPES = ["Online", "In-Person", "Hybrid"]
const AUDIT_THEMES = { Requested: "gray", Scheduled: "blue", "In Progress": "amber", Completed: "green", "On Hold": "amber", Cancelled: "red" }
// Partner Non Conformance's statuses, with WIP in words.
const NC_LABELS = { Open: "Open", WIP: "In progress", "On Hold": "On hold", Closed: "Closed", Discarded: "Discarded" }
const NC_STATUSES = Object.values(NC_LABELS)
const ANSWERABLE = ["Open", "In progress"]
const API = "connect.api.partner_audits"
const REPORT_URL = `/api/method/${API}.download_audit_report`
const EVIDENCE_URL = `/api/method/${API}.download_answer_evidence`
const MAX_EVIDENCE_BYTES = 10 * 1024 * 1024

const GRAY = "var(--ink-gray-4)"
const BLUE = "var(--ink-blue-6)"
const GREEN = "var(--ink-green-6)"
const AMBER = "var(--ink-amber-5)"
const RED = "var(--ink-red-6)"
const THEME_DOTS = { gray: GRAY, blue: BLUE, green: GREEN, amber: AMBER, red: RED }
const NC_DOTS = { Open: BLUE, "In progress": BLUE, "On hold": AMBER, Closed: GREEN, Discarded: GRAY }
const STEP_DOTS = { raised: GRAY, answered: BLUE, closed: GREEN }

function toAudit(row) {
	return { ...row, non_conformances: row.non_conformances.map(toNonConformance) }
}

function toNonConformance(row) {
	return {
		name: row.name,
		department: row.department || "General",
		statement: row.statement,
		status: NC_LABELS[row.status] || row.status,
		due: row.expected_closure,
		finding: row.description,
		measures: row.closure_measures,
		raisedOn: row.audit_date,
		closedOn: row.closed_on,
		answers: row.answers || [],
	}
}

// Dates are YYYY-MM-DD, answers' times YYYY-MM-DD HH:MM:SS: read the day part as a local day, so no
// time zone moves it a day.
function toDate(value) {
	return new Date(`${String(value).slice(0, 10)}T00:00:00`)
}

const fullDate = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric" })
const shortDate = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric" })

function formatDate(value) {
	return value ? fullDate.format(toDate(value)) : "—"
}

// The year shows only when it isn't this year.
function formatStepDate(value) {
	const date = toDate(value)
	return (date.getFullYear() === new Date().getFullYear() ? shortDate : fullDate).format(date)
}

// The partner's own date, not UTC's, which is a day behind in the morning in India.
function today() {
	const now = new Date()
	return [now.getFullYear(), now.getMonth() + 1, now.getDate()].map((part) => String(part).padStart(2, "0")).join("-")
}

// Audits have no number of their own a partner would know, so the tier they were run for names them.
function auditTitle(audit) {
	return audit.partner_tier ? `${audit.partner_tier} audit` : "Audit"
}

// Migrated audits that ran without a recorded auditor show a dash, not "not assigned yet".
function auditorOf(audit) {
	if (audit.auditor) return audit.auditor
	return ["Requested", "Scheduled"].includes(audit.status) ? "Not assigned yet" : "—"
}

function auditDay(audit) {
	return audit.audit_date || audit.proposed_audit_date || audit.requested_on
}

// What happened to a non-conformance, from the dates its record keeps.
function historyOf(row, auditor) {
	const steps = []
	if (row.raisedOn) steps.push({ kind: "raised", on: row.raisedOn, label: `${auditor} raised this` })
	for (const answer of row.answers) {
		steps.push({
			kind: "answered",
			key: answer.name,
			on: answer.answered_on,
			label: `${answer.answered_by || "Your team"} answered`,
			note: answer.note,
			evidence: answer.evidence_name,
			answer: answer.name,
		})
	}
	if (row.status === "Closed" && row.closedOn) steps.push({ kind: "closed", on: row.closedOn, label: "Closed" })
	return steps
}

function errorText(error, fallback) {
	return error?.messages?.[0] || fallback
}

function options(values, allLabel) {
	return [{ label: allLabel, value: "All" }, ...values.map((value) => ({ label: value, value }))]
}

export default function setup(context) {
	startTracking(context)
	const { toast, router, route, openAudit } = context

	const audits = ref([])
	const isLoading = ref(true)
	const loadError = ref("")

	function loadAudits() {
		return context
			.call(`${API}.list_my_audits`)
			.then((rows) => {
				audits.value = rows.map(toAudit)
				loadError.value = ""
			})
			.catch((error) => {
				// A team member without Owner or Admin access opening /partner-audits by its address.
				loadError.value =
					error?.exc_type === "PermissionError"
						? errorText(error, "Only your firm's owners and admins can see audits.")
						: "Couldn't load your audits. Refresh the page to try again."
			})
			.finally(() => (isLoading.value = false))
	}
	loadAudits()

	// ---- Which audit is open: the ?audit= query, mirrored into the openAudit page variable ----
	if (route.query.audit) openAudit.value = String(route.query.audit)
	watch(() => route.query.audit, (audit) => {
		openAudit.value = audit ? String(audit) : ""
	})

	function showAudit(name) {
		openNc.value = ""
		router.push({ query: { audit: name } })
	}

	// ---- The list ----
	const dateFilter = ref("")
	const statusFilter = ref("All")
	const rows = computed(() =>
		audits.value
			.filter((audit) => statusFilter.value === "All" || audit.status === statusFilter.value)
			.filter((audit) => !dateFilter.value || [audit.audit_date, audit.proposed_audit_date].includes(dateFilter.value))
			.map((audit) => ({
				name: audit.name,
				title: auditTitle(audit),
				date: formatDate(auditDay(audit)),
				auditor: auditorOf(audit),
				mode: audit.mode_of_audit || "—",
				status: audit.status,
				dot: THEME_DOTS[AUDIT_THEMES[audit.status]] || GRAY,
			})),
	)
	const isListFiltered = computed(() => !!dateFilter.value || statusFilter.value !== "All")
	// The line under the table while audits load or when they fail to load.
	const listMessage = computed(() => (isLoading.value ? "Loading audits…" : loadError.value))
	// The empty state: no audits at all, or none that match the filters.
	const listEmpty = computed(() => {
		if (isLoading.value || loadError.value || rows.value.length) return null
		if (isListFiltered.value) {
			return {
				icon: "lucide-filter",
				title: "No matching audits",
				description: "No audits match these filters. Try other filters.",
				actionLabel: "Reset filters",
				action: resetListFilters,
			}
		}
		return {
			icon: "lucide-clipboard-check",
			title: "No audits yet",
			description: "Audits set your maturity level",
			actionLabel: canRequest.value ? "Request audit" : "",
			action: openRequest,
		}
	})

	// No audits and no filters: the page shows only the empty state.
	const isListBlank = computed(() => !!listEmpty.value && !isListFiltered.value)

	function resetListFilters() {
		dateFilter.value = ""
		statusFilter.value = "All"
	}

	// ---- One audit and its non-conformances ----
	const audit = computed(() => audits.value.find((row) => row.name === openAudit.value) || null)
	const ncStatusFilter = ref("All")
	const departmentFilter = ref("All")
	const isNcFiltered = computed(() => ncStatusFilter.value !== "All" || departmentFilter.value !== "All")

	function resetNcFilters() {
		ncStatusFilter.value = "All"
		departmentFilter.value = "All"
	}
	watch(openAudit, resetNcFilters)

	const auditDetails = computed(() => {
		const row = audit.value
		if (!row) return null
		return {
			title: auditTitle(row),
			date: formatDate(auditDay(row)),
			theme: AUDIT_THEMES[row.status] || "gray",
			auditor: auditorOf(row),
			initial: (row.auditor || "").charAt(0),
			tier: row.partner_tier || "—",
		}
	})

	const ncRows = computed(() =>
		(audit.value?.non_conformances || [])
			.filter((row) => ncStatusFilter.value === "All" || row.status === ncStatusFilter.value)
			.filter((row) => departmentFilter.value === "All" || row.department === departmentFilter.value)
			.map((row) => {
				const isClosed = ["Closed", "Discarded"].includes(row.status)
				return {
					name: row.name,
					statement: row.statement,
					status: row.status,
					dot: NC_DOTS[row.status] || GRAY,
					due: isClosed ? "—" : formatDate(row.due),
					dueColor: !isClosed && row.due && row.due < today() ? RED : "var(--ink-gray-7)",
					active: row.name === openNc.value,
				}
			}),
	)

	// ---- The open non-conformance, in the side panel ----
	const openNc = ref("")
	const selectedNc = computed(() => (audit.value?.non_conformances || []).find((row) => row.name === openNc.value) || null)
	const panel = computed(() => {
		const row = selectedNc.value
		if (!row) return null
		const auditor = audit.value.auditor || "The auditor"
		const steps = historyOf(row, auditor)
		const canAnswer = ANSWERABLE.includes(row.status)
		const isAwaitingReview = row.status === "In progress" && steps.at(-1)?.kind === "answered"
		return {
			statement: row.statement,
			reference: `${row.name} · ${row.department}`,
			finding: row.finding || "",
			measures: row.measures || "Not added yet.",
			canAnswer,
			reviewingText: isAwaitingReview ? `${auditor} reviews your answer next.` : "",
			steps: steps.map((entry, index) => ({
				key: entry.key || entry.kind,
				label: entry.label,
				date: formatStepDate(entry.on),
				note: entry.note || "",
				evidence: entry.evidence || "",
				answer: entry.answer || "",
				dot: STEP_DOTS[entry.kind] || GRAY,
				// The line runs on to the next step, or to the answer box below the last one.
				hasLine: index < steps.length - 1 || canAnswer,
			})),
		}
	})

	function closePanel() {
		openNc.value = ""
	}

	function onPanelKey(event) {
		if (event.key === "Escape") closePanel()
	}
	watch(openNc, (name) => {
		if (name) window.addEventListener("keydown", onPanelKey)
		else window.removeEventListener("keydown", onPanelKey)
	})
	onScopeDispose(() => window.removeEventListener("keydown", onPanelKey))

	function openReport() {
		window.open(`${REPORT_URL}?audit=${encodeURIComponent(audit.value.name)}`, "_blank")
	}

	function openEvidence(answer) {
		window.open(`${EVIDENCE_URL}?answer=${encodeURIComponent(answer)}`, "_blank")
	}

	// ---- Answering the open non-conformance ----
	const answerText = ref("")
	const answerEvidence = ref("")
	const evidenceUrl = ref("")
	const answerError = ref("")
	const isUploading = ref(false)
	const isSubmitting = ref(false)

	function clearAnswer() {
		answerText.value = ""
		answerEvidence.value = ""
		evidenceUrl.value = ""
		answerError.value = ""
	}
	watch(openNc, clearAnswer)

	// The file is uploaded private and unattached; answering attaches it to the non-conformance.
	function attachEvidence() {
		const input = document.createElement("input")
		input.type = "file"
		input.onchange = () => {
			const file = input.files?.[0]
			if (file) uploadEvidence(file)
		}
		input.click()
	}

	function uploadEvidence(file) {
		if (file.size > MAX_EVIDENCE_BYTES) {
			answerError.value = "Attach a file under 10 MB."
			return
		}
		answerError.value = ""
		isUploading.value = true
		useFileUpload()
			.upload(file, { private: true })
			.then((uploaded) => {
				answerEvidence.value = file.name
				evidenceUrl.value = uploaded.file_url
			})
			.catch((error) => (answerError.value = errorText(error, "Couldn't upload the file. Try again.")))
			.finally(() => (isUploading.value = false))
	}

	function removeEvidence() {
		answerEvidence.value = ""
		evidenceUrl.value = ""
	}

	function submitAnswer() {
		const note = answerText.value.trim()
		if (!note) {
			answerError.value = "Write what you changed."
			return
		}
		isSubmitting.value = true
		context
			.call(`${API}.answer_non_conformance`, { non_conformance: openNc.value, note, evidence: evidenceUrl.value || null })
			.then(() => loadAudits())
			.then(() => {
				clearAnswer()
				toast.success("Answer sent. Your auditor reviews it next.")
			})
			.catch((error) => (answerError.value = errorText(error, "Couldn't send your answer. Try again.")))
			.finally(() => (isSubmitting.value = false))
	}

	// ---- Request for Audit ----
	const requestOpen = ref(false)
	const requestForm = ref({ date: "", type: "Online" })
	const requestError = ref("")
	const isRequesting = ref(false)
	const canRequest = computed(
		() => !isLoading.value && !loadError.value && !audits.value.some((row) => OPEN_AUDIT_STATUSES.includes(row.status)),
	)

	function openRequest() {
		requestForm.value = { date: "", type: "Online" }
		requestError.value = ""
		requestOpen.value = true
	}

	function sendRequest() {
		const { date, type } = requestForm.value
		if (!date || date <= today()) {
			requestError.value = "Pick a date after today."
			return
		}
		isRequesting.value = true
		context
			.call(`${API}.request_audit`, { proposed_audit_date: date, mode_of_audit: type })
			.then(() => loadAudits())
			.then(() => {
				requestOpen.value = false
				toast.success("Audit requested. Frappe confirms the date by email.")
			})
			.catch((error) => (requestError.value = errorText(error, "Couldn't send your request. Try again.")))
			.finally(() => (isRequesting.value = false))
	}

	return {
		myContext: useMyContext(),
		rows,
		dateFilter,
		statusFilter,
		statusOptions: options(AUDIT_STATUSES, "All statuses"),
		isListFiltered,
		isLoading,
		listMessage,
		listEmpty,
		isListBlank,
		resetListFilters,
		showAudit,
		audit,
		auditDetails,
		ncRows,
		ncStatusFilter,
		departmentFilter,
		isNcFiltered,
		resetNcFilters,
		ncStatusOptions: options(NC_STATUSES, "All statuses"),
		departmentOptions: computed(() =>
			options([...new Set((audit.value?.non_conformances || []).map((row) => row.department))].sort(), "All departments"),
		),
		hasNcs: computed(() => !!audit.value?.non_conformances.length),
		noNcEmpty: computed(() =>
			audit.value?.status === "Completed"
				? { title: "No non-conformances", description: "No non-conformances were raised in this audit." }
				: { title: "No non-conformances yet", description: "Non-conformances show here once the audit is done." },
		),
		breadcrumbItems: computed(() => {
			const items = [{ label: "Audits", route: "/partner-audits" }]
			if (audit.value) items.push({ label: auditTitle(audit.value), route: `/partner-audits?audit=${audit.value.name}` })
			return items
		}),
		openReport,
		openEvidence,
		selectNc: (name) => (openNc.value = name),
		panel,
		closePanel,
		answerText,
		answerEvidence,
		answerError,
		isUploading,
		isSubmitting,
		attachEvidence,
		removeEvidence,
		submitAnswer,
		requestOpen,
		requestForm,
		requestError,
		isRequesting,
		canRequest,
		typeOptions: AUDIT_TYPES.map((type) => ({ label: type, value: type })),
		openRequest,
		sendRequest,
	}
}
