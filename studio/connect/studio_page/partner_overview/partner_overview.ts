// The partner's Overview: the tier they're working toward, where they stand on Frappe Cloud MRR,
// certified consultants and PMM level, their team's certificates, and their partner managers.
// MRR, tier and audits are sample data for now; certificates and managers are the partner's own.

import { computed, onScopeDispose, ref } from "vue"
import { DEFAULT_CURRENCY, compactMoney, sampleAmount } from "@app/utils/money"
import {
	SAMPLE_CERTIFICATES, formatLongDate, openInNewTab, useCertificateLink,
} from "@app/utils/partnerCertificates"
import { startTracking } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"

// The tiers, lowest first, with the targets from Partner Tier: MRR in each currency.
const TIERS = [
	{ name: "Beginner", mrr: { INR: 0, USD: 0 }, certified: 0, pmm: 0 },
	{ name: "Entry", mrr: { INR: 0, USD: 0 }, certified: 2, pmm: 2 },
	{ name: "Emerging", mrr: { INR: 30000, USD: 350 }, certified: 2, pmm: 2 },
	{ name: "Bronze", mrr: { INR: 63000, USD: 750 }, certified: 2, pmm: 3 },
	{ name: "Silver", mrr: { INR: 250000, USD: 3150 }, certified: 3, pmm: 4 },
	{ name: "Gold", mrr: { INR: 630000, USD: 7500 }, certified: 4, pmm: 5 },
]

// How far from `first` to `latest` each month has come: mostly rising, with the odd dip.
const SAMPLE_SHAPE = [0, 0.05, 0.12, 0.1, 0.22, 0.3, 0.38, 0.47, 0.6, 0.72, 0.9, 1]

// MRR for the last 12 months, from `first` to `latest`.
function sampleMrr(first, latest) {
	const months = ["Dec 2025", "Jan 2026", "Feb 2026", "Mar 2026", "Apr 2026", "May 2026", "Jun 2026",
		"Jul 2026", "Aug 2026", "Sep 2026", "Oct 2026", "Nov 2026"]
	return months.map((month, index) => ({
		month,
		amount: Math.round(first + (latest - first) * SAMPLE_SHAPE[index]),
	}))
}

// One partner per tier, so each can be seen with ?tier=<name>.
const DEFAULT_SAMPLE = "Silver"
const SAMPLES = {
	Beginner: { tier: "Beginner", mrr: sampleMrr(0, 0), pmm: 0, last_audit: null, open_findings: 0, upcoming_audit: null },
	Entry: { tier: "Entry", mrr: sampleMrr(0, 12000), pmm: 2, last_audit: "2026-02-18", open_findings: 0, upcoming_audit: null },
	Emerging: { tier: "Emerging", mrr: sampleMrr(22000, 45000), pmm: 2, last_audit: "2025-12-09", open_findings: 1, upcoming_audit: null },
	Bronze: { tier: "Bronze", mrr: sampleMrr(90000, 180000), pmm: 3, last_audit: "2026-01-22", open_findings: 0, upcoming_audit: null },
	Silver: {
		tier: "Silver", mrr: sampleMrr(182000, 504640), pmm: 4, last_audit: "2026-04-11", open_findings: 3,
		upcoming_audit: "2026-11-24",
	},
	Gold: { tier: "Gold", mrr: sampleMrr(640000, 590000), pmm: 5, last_audit: "2026-06-03", open_findings: 0, upcoming_audit: null },
}

const shortDate = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric" })

function formatDate(isoDate) {
	return shortDate.format(new Date(`${isoDate}T00:00:00`))
}

function initials(name) {
	return String(name || "?")
		.split(" ")
		.map((part) => part[0])
		.join("")
		.slice(0, 1)
		.toUpperCase()
}

// A certificate row: the Certifications page's columns, course · email · issued on, in one line.
function certificateRow(certificate) {
	const details = [certificate.course_label, certificate.partner_member_email, `Issued ${formatLongDate(certificate.issue_date)}`]
	return {
		...certificate,
		initial: initials(certificate.partner_member_name),
		details: details.filter(Boolean).join(" · "),
		viewLabel: `View ${certificate.partner_member_name}'s certificate`,
	}
}

// The team's linked certificates, from the same call as the Certifications page.
function useCertificates({ call, socket }) {
	const status = ref(null)
	const loadError = ref(false)
	const inEditor = window.location.pathname.startsWith("/studio/")

	function load() {
		return call("connect.api.partner.get_certificate_link_status")
			.then((data) => {
				status.value = data
				loadError.value = false
			})
			.catch(() => {
				if (inEditor) status.value = { linked_certificates: SAMPLE_CERTIFICATES, linked_count: SAMPLE_CERTIFICATES.length }
				else loadError.value = true
			})
	}
	load()

	// The holder approving from their email updates this list without a refresh.
	socket?.on("partner_application_certificates_updated", load)
	onScopeDispose(() => socket?.off("partner_application_certificates_updated", load))

	return { status, loadError, load }
}

export default function setup(context) {
	startTracking(context)
	const { call, route, router, socket, toast } = context
	const myContext = useMyContext()

	const data = SAMPLES[route.query.tier] || SAMPLES[DEFAULT_SAMPLE]
	const tierIndex = TIERS.findIndex((tier) => tier.name === data.tier)
	const tier = TIERS[tierIndex]
	const nextTier = TIERS[tierIndex + 1] || null
	// The cards compare against the next tier, or against the current one at the top.
	const target = nextTier || tier

	// The partner arrives with the page's context, after the page first shows.
	const partner = computed(() => myContext?.data?.partner || {})
	const currency = computed(() => partner.value.currency || DEFAULT_CURRENCY)

	const { status, loadError, load } = useCertificates({ call, socket })

	const mrr = computed(() => {
		const points = data.mrr.map((point) => ({ ...point, amount: sampleAmount(point.amount, currency.value) }))
		const targetMrr = target.mrr[currency.value]
		return {
			points,
			currency: currency.value,
			amount: compactMoney(points.at(-1)?.amount || 0, currency.value),
			target: targetMrr ? `/ ${compactMoney(targetMrr, currency.value)}` : "",
		}
	})

	const lastAudit = data.last_audit ? `Last audit ${formatDate(data.last_audit)}` : "No audit yet"

	return {
		myContext,
		breadcrumbItems: [{ label: "Partnership", route: "/partner-overview" }],
		tier,
		heading: computed(() => {
			const company = partner.value.company_name || "Your company"
			return nextTier ? `${company}, working toward ${nextTier.name}` : `${company}, ${tier.name} partner`
		}),
		mrr,
		certs: computed(() => ({
			count: status.value ? String(status.value.linked_count) : "–",
			target: `/ ${target.certified}`,
		})),
		pmm: {
			level: String(data.pmm),
			target: `/ ${target.pmm}`,
			auditBadge: data.upcoming_audit ? `Audit ${formatDate(data.upcoming_audit)}` : "",
			meta: data.open_findings ? `${lastAudit} · ${data.open_findings} open` : lastAudit,
		},
		goTo: (path) => router.push(path),
		openOnEnter: (event, path) => event.key === "Enter" && router.push(path),

		certificatesLoaded: computed(() => !!status.value),
		certificatesLoadError: loadError,
		certificates: computed(() => {
			const rows = (status.value?.linked_certificates || []).map(certificateRow)
			return rows.map((row, index) => ({ ...row, isLast: index === rows.length - 1 }))
		}),
		openCertificate: (certificate) => openInNewTab(certificate.certificate_url),
		...useCertificateLink({ call, toast, onSent: load }),

		managers: computed(() =>
			(partner.value.managers || []).map((manager) => ({
				name: manager.full_name || manager.email,
				email: manager.email,
				initial: initials(manager.full_name || manager.email),
				href: `mailto:${manager.email}`,
				label: `Email ${manager.full_name || manager.email}`,
			})),
		),
	}
}
