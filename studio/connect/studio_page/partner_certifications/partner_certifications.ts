// The partner's Certifications: their team's Frappe School certificates, the link requests still
// waiting on the holder, and the two ways to add one. Link Certificate brings in a certificate
// someone already has (the holder approves by email). Apply for Certification asks Frappe for one
// of the partner's free certifications, once Frappe has approved the partnership; until then it
// sends the team member to the paid exam on Frappe School. The admin can remove a certificate,
// for example when its holder leaves.

import { computed, onScopeDispose, ref } from "vue"
import {
	COURSES, SAMPLE_CERTIFICATES, SCHOOL_URL, formatLongDate, openInNewTab, useCertificateLink,
} from "@app/utils/partnerCertificates"
import { startTracking } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"

const API = "connect.api.partner"
// The Certificate Application doctype stores the type by these labels.
const TYPE_LABELS = { erpnext: "ERPNext", frappe: "Framework" }
const APPLICATION_THEMES = { Applied: "amber", Approved: "blue", Certified: "green", Rejected: "red" }
const APPLICATION_HINTS = {
	Applied: "Waiting for Frappe to approve",
	Approved: "Approved. They can take the exam on Frappe School",
	Certified: "Certified. We emailed them to confirm it",
}
// What the editor shows when its user is on no partner's team, such as Administrator.
const SAMPLE_STATUS = {
	linked_certificates: SAMPLE_CERTIFICATES,
	pending_requests: [{ name: "sample-request", user_email: "jignesh@example.com", course_label: "ERPNext", creation: "2026-10-30" }],
	can_edit: true,
	applications: [
		{ name: "sample-application", member_email: "nikhil@example.com", certificate_type: "Framework", status: "Approved", creation: "2026-10-28" },
	],
	free_certifications: { is_registered: true, allowance: 2, used: 1, left: 1, can_apply: true },
	course_pages: {
		erpnext: `${SCHOOL_URL}/lms/courses/erpnext-training`,
		frappe: `${SCHOOL_URL}/lms/courses/frappe-developer-certification`,
	},
}

export default function setup(context) {
	startTracking(context)
	const { call, toast, socket } = context

	const status = ref(null)
	const loadError = ref(false)
	const loading = ref(false)

	const inEditor = window.location.pathname.startsWith("/studio/")
	function load() {
		loading.value = true
		return call(`${API}.get_certificate_link_status`)
			.then((data) => {
				status.value = data
				loadError.value = false
			})
			.catch(() => {
				if (inEditor) status.value = SAMPLE_STATUS
				else loadError.value = true
			})
			.finally(() => {
				loading.value = false
			})
	}
	load()

	// The holder approving from their email updates this list without a refresh.
	const onCertificatesUpdated = () => load()
	socket?.on("partner_application_certificates_updated", onCertificatesUpdated)
	onScopeDispose(() => socket?.off("partner_application_certificates_updated", onCertificatesUpdated))

	// ---- The list ----
	const courseFilter = ref("")
	const certificates = computed(() =>
		(status.value?.linked_certificates || [])
			.filter((row) => !courseFilter.value || row.course_label === courseFilter.value)
			.map((row) => ({ ...row, issued: formatLongDate(row.issue_date) })),
	)
	const pendingRequests = computed(() =>
		(status.value?.pending_requests || []).map((row) => ({ ...row, sent: `Sent ${formatLongDate(row.creation)}` })),
	)
	const resending = ref("")

	function resend(request) {
		resending.value = request.name
		call(`${API}.resend_certificate_link_request`, { request_name: request.name })
			.then(() => toast.success(`Sent again to ${request.user_email}`))
			.catch((error) => toast.error(error?.messages?.[0] || "Couldn't send it again. Try again."))
			.finally(() => {
				resending.value = ""
			})
	}

	// ---- Remove: the admin unlinks a certificate, after confirming ----
	const removeOpen = ref(false)
	const removing = ref(false)
	const toRemove = ref(null)

	function askRemove(row) {
		toRemove.value = row
		removeOpen.value = true
	}

	function confirmRemove() {
		if (removing.value || !toRemove.value) return
		removing.value = true
		call(`${API}.remove_certificate`, { certificate: toRemove.value.name })
			.then(() => {
				removeOpen.value = false
				toast.success("Certificate removed")
				return load()
			})
			.catch((error) => toast.error(error?.messages?.[0] || "Couldn't remove the certificate. Try again."))
			.finally(() => {
				removing.value = false
			})
	}

	// ---- Apply for Certification: a free one from Frappe, or the paid exam on Frappe School ----
	// Hidden for now: free certifications in Connect are planned for later. The server side stays;
	// true shows the Apply for Certification button and the Free certifications list again.
	const isApplyingOpen = false
	const applyOpen = ref(false)
	const applyCourse = ref("erpnext")
	const applyEmail = ref("")
	const applyError = ref("")
	const applying = ref(false)
	const free = computed(() => status.value?.free_certifications || {})
	const canApplyFree = computed(() => !!free.value.can_apply)
	const freeText = computed(() => {
		const f = free.value
		if (!f.is_registered) {
			return `Frappe gives ${f.allowance} free certifications once it approves your partnership. Until then, your team member can take the paid exam on Frappe School.`
		}
		if (!f.left) return `You've used all ${f.allowance} of your free certifications. Your team member can take the paid exam on Frappe School.`
		return `${f.left} of ${f.allowance} free certifications left. Frappe approves the application and gives them free access to the exam.`
	})

	function openApply() {
		applyCourse.value = "erpnext"
		applyEmail.value = ""
		applyError.value = ""
		applyOpen.value = true
	}

	function submitApply() {
		if (!canApplyFree.value) {
			openInNewTab(status.value?.course_pages?.[applyCourse.value])
			applyOpen.value = false
			return
		}
		const email = String(applyEmail.value || "").trim()
		if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
			applyError.value = "Enter the email they use on Frappe School."
			return
		}
		applying.value = true
		applyError.value = ""
		call(`${API}.apply_for_certificate`, { member_email: email, certificate_type: TYPE_LABELS[applyCourse.value] })
			.then(() => {
				applyOpen.value = false
				toast.success("Applied. We'll email you once Frappe reviews it.")
				return load()
			})
			.catch((error) => {
				applyError.value = error?.messages?.[0] || "Couldn't apply. Try again."
			})
			.finally(() => {
				applying.value = false
			})
	}

	// ---- Free certification applications ----
	const applications = computed(() =>
		(status.value?.applications || []).map((row) => ({
			...row,
			theme: APPLICATION_THEMES[row.status] || "gray",
			meta: `${row.certificate_type} · ${row.status === "Rejected" ? `Not approved: ${row.rejection_reason}` : APPLICATION_HINTS[row.status]}`,
			canCancel: row.status === "Applied",
		})),
	)
	const cancelling = ref("")
	const checking = ref(false)

	function cancelApplication(row) {
		cancelling.value = row.name
		call(`${API}.cancel_certificate_application`, { application: row.name })
			.then(() => {
				toast.success("Application cancelled")
				return load()
			})
			.catch((error) => toast.error(error?.messages?.[0] || "Couldn't cancel it. Try again."))
			.finally(() => {
				cancelling.value = ""
			})
	}

	// The daily check runs anyway; this asks Frappe School now.
	function checkApplications() {
		checking.value = true
		call(`${API}.check_certificate_applications`)
			.then((result) => {
				const count = result?.certified?.length || 0
				toast.success(count ? `${count} certified. We emailed them to confirm.` : "No new certificates on Frappe School yet.")
				return load()
			})
			.catch((error) => toast.error(error?.messages?.[0] || "Couldn't reach Frappe School. Try again."))
			.finally(() => {
				checking.value = false
			})
	}

	return {
		myContext: useMyContext(),
		status,
		loadError,
		loading,
		load,
		courseFilter,
		showAllCourses: () => (courseFilter.value = ""),
		courseFilterOptions: [{ label: "All courses", value: "" }, ...COURSES.map((course) => ({ label: course.label, value: course.label }))],
		certificates,
		hasCertificates: computed(() => (status.value?.linked_certificates || []).length > 0),
		// No certificates and no pending links: the page shows only the empty state.
		isListBlank: computed(() => !!status.value && !(status.value.linked_certificates || []).length && !pendingRequests.value.length),
		pendingRequests,
		resending,
		resend,
		openCertificate: (row) => openInNewTab(row.certificate_url),
		canEdit: computed(() => !!status.value?.can_edit),
		removeOpen,
		removing,
		askRemove,
		confirmRemove,
		removeText: computed(() =>
			toRemove.value
				? `${toRemove.value.partner_member_name}'s ${toRemove.value.course_label} certificate will no longer count for your partnership.`
				: "",
		),
		openSchool: () => openInNewTab(SCHOOL_URL),
		...useCertificateLink({ call, toast, onSent: load }),
		isApplyingOpen,
		applyOpen,
		applyCourse,
		applyEmail,
		applyError,
		applying,
		canApplyFree,
		freeText,
		openApply,
		submitApply,
		applications,
		hasApprovedApplications: computed(() => applications.value.some((row) => row.status === "Approved")),
		cancelling,
		cancelApplication,
		checking,
		checkApplications,
	}
}
