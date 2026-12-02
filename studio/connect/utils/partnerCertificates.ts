// The partner's linked Frappe School certificates, shared by the Overview and Certifications
// pages: how a certificate's dates read and the Link certificate dialog. Pages spread
// useCertificateLink() into their setup() return and render the dialog bound to it.

import { ref } from "vue"

const API = "connect.api.partner"
export const SCHOOL_URL = "https://school.frappe.io"
export const COURSES = [
	{ label: "ERPNext", value: "erpnext" },
	{ label: "Framework", value: "frappe" },
]

// What the Studio editor shows when its user is on no partner's team, such as Administrator.
export const SAMPLE_CERTIFICATES = [
	{ name: "sample-1", partner_member_name: "Ashish Shah", partner_member_email: "ashish@example.com", issue_date: "2022-11-04",
		course_label: "Framework", certificate_url: SCHOOL_URL },
	{ name: "sample-2", partner_member_name: "Reeta Naryal", partner_member_email: "reeta@example.com", issue_date: "2023-11-06",
		course_label: "ERPNext", certificate_url: SCHOOL_URL },
]

const longDate = new Intl.DateTimeFormat("en-US", { year: "numeric", month: "long", day: "numeric" })

export function formatLongDate(value) {
	return value ? longDate.format(new Date(value)) : ""
}

export function openInNewTab(url) {
	if (url) window.open(url, "_blank", "noopener")
}

// Link certificate: for a team member who already has one. The holder approves by email, and
// `onSent` reloads the page's list.
export function useCertificateLink({ call, toast, onSent }) {
	const linkOpen = ref(false)
	const linkForm = ref({ email: "", type: "erpnext" })
	const linkError = ref("")
	const linking = ref(false)

	function openLink() {
		linkForm.value = { email: "", type: "erpnext" }
		linkError.value = ""
		linkOpen.value = true
	}

	function sendLink() {
		const email = String(linkForm.value.email || "").trim()
		if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
			linkError.value = "Enter the email they use on Frappe School."
			return
		}

		linking.value = true
		linkError.value = ""
		call(`${API}.send_certificate_link_request`, { user_email: email, certificate_type: linkForm.value.type })
			.then((result) => {
				linkOpen.value = false
				if (result?.status === "Linked") toast.success("That certificate is already on your list.")
				else toast.success(`We emailed ${email}. The certificate shows here once they approve.`)
				return onSent()
			})
			.catch((error) => {
				linkError.value = error?.messages?.[0] || "Couldn't send the request. Try again."
			})
			.finally(() => {
				linking.value = false
			})
	}

	return { courseOptions: COURSES, linkOpen, linkForm, linkError, linking, openLink, sendLink }
}
