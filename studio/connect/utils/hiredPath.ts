// A project once its partner accepted the hire (Pragati's HiredPath): hired, built, live, with the
// one optional thing to do on the middle step. The partner marks the project live from their
// customer record; the customer confirms it, and that is when a review is asked for.

import { computed, ref } from "vue"
import { shortDate } from "@app/utils/projectPartnerList"

const FRAPPE_CLOUD_PARTNER_URL = "https://frappecloud.com/dashboard/settings/partner"
const FRAPPE_CLOUD_DOCS_URL = "https://docs.frappe.io/cloud"

export function useHiredPath({ call, toast, router, project }) {
	const hired = computed(() => project.value?.hired || null)
	const isHired = computed(() => !!hired.value?.confirmed && ["Hired", "Completed"].includes(project.value?.status))
	const isCompleted = computed(() => project.value?.status === "Completed")
	const isLive = computed(() => !!project.value?.live_on && !isCompleted.value)
	const isHostingLinked = computed(() => hired.value?.cloud_link_status === "Active")
	const hiredName = computed(() => hired.value?.company_name || "your partner")

	const steps = computed(() => {
		const name = hiredName.value
		const current = project.value || {}
		const done = isCompleted.value
		const built = isLive.value || done
		return [
			{
				key: "hired",
				state: "done",
				text: `You hired ${name}`,
				sub: `Terms agreed. You pay ${name} directly`,
				date: shortDate(current.hired_on),
			},
			{
				key: "build",
				state: built ? "done" : "now",
				text: built ? "Implementation complete" : "Implementation ongoing",
				sub: done ? `By ${name}` : isHostingLinked.value ? `${name} manages your hosting` : `Let ${name} manage your hosting`,
				hosting: !done && !isHostingLinked.value,
				date: built ? shortDate(current.live_on || current.completed_on) : "",
			},
			{
				key: "live",
				state: done ? "done" : isLive.value ? "now" : "next",
				text: done ? "Live" : isLive.value ? `${name} marked it live` : "Going live",
				sub: done
					? "You confirmed it’s working"
					: isLive.value
						? "Check your site, then confirm it’s working"
						: `You confirm once ${name} marks it live`,
				date: done ? shortDate(current.completed_on) : isLive.value ? shortDate(current.live_on) : "",
				isLast: true,
			},
		]
	})

	// Set up opens the customer's one-time Frappe Cloud link once there is one; until then the
	// partner settings page, where the copied code links them.
	function setUpHosting() {
		window.open(hired.value?.central_setup_url || FRAPPE_CLOUD_PARTNER_URL, "_blank", "noopener")
	}

	function openHostingDocs() {
		window.open(FRAPPE_CLOUD_DOCS_URL, "_blank", "noopener")
	}

	function copyReferralCode() {
		const code = hired.value?.referral_code
		if (!code) return
		navigator.clipboard
			.writeText(code)
			.then(() => toast.success("Partner code copied", { description: code }))
			.catch(() => toast.info(`Your partner code is ${code}`, { description: "Your browser blocked the clipboard. Copy it from here." }))
	}

	const answeringLive = ref(false)
	function notLiveYet() {
		if (answeringLive.value) return
		answeringLive.value = true
		call("connect.api.projects.not_live_yet", { name: project.value.name })
			.then((data) => {
				project.value = data
				toast.success(`Note sent to ${hiredName.value}`)
			})
			.catch((error) => toast.error(error?.messages?.[0] || "Couldn't send that. Try again."))
			.finally(() => (answeringLive.value = false))
	}

	// A completed project asks for a review of the partner, written in the profile's review form.
	const reviewAskOpen = ref(false)
	const canReview = computed(() => isCompleted.value && !!hired.value && !hired.value.is_reviewed)
	const completing = ref(false)
	function markComplete() {
		if (completing.value) return
		completing.value = true
		call("connect.api.projects.complete_project", { name: project.value.name })
			.then((data) => {
				project.value = data
				if (data.hired && !data.hired.is_reviewed) reviewAskOpen.value = true
				else toast.success("Project completed")
			})
			.catch((error) => toast.error(error?.messages?.[0] || "Couldn't complete the project. Try again."))
			.finally(() => (completing.value = false))
	}

	function reviewPartner() {
		reviewAskOpen.value = false
		if (hired.value) router.push({ path: `/partner-profile/${encodeURIComponent(hired.value.partner)}`, query: { review: "1" } })
	}

	return {
		hired,
		isHired,
		isLive,
		hiredName,
		steps,
		setUpHosting,
		openHostingDocs,
		copyReferralCode,
		answeringLive,
		notLiveYet,
		completing,
		markComplete,
		reviewAskOpen,
		canReview,
		reviewPartner,
	}
}
