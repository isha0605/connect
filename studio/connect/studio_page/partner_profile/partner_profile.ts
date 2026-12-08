// Partner profile: the sections the partner's Listing shows (the partnerprofilesections and
// partnerprofilestories components, fed by useProfileView), reviews, a Connect button in the pinned
// header once the one beside the partner's name has scrolled away, and a lightbox for the photos.
// Connect opens the New project dialog for this partner (partnerConnect.ts).

import { computed, onScopeDispose, ref, watch } from "vue"
import { partnerConnect } from "@app/utils/partnerConnect"
import { useGallery } from "@app/utils/gallery"
import { viewerCurrency } from "@app/utils/money"
import { REVIEWS_SHOWN, useProfileView } from "@app/utils/profileView"
import { toggleShortlist } from "@app/utils/shortlist"
import { onPreviewChange, readPreview, withPreview } from "@app/utils/profilePreview"
import { goToSignIn } from "@app/utils/signIn"
import { startTracking } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"
import { partnerTile } from "@app/utils/partnerLogo"

const HERO_CONNECT = "contact-btn-ppr"
const HEADER = "header-row-ppr"
// How long to keep looking for the page's buttons after it opens.
const WAIT_FOR_PAGE_MS = 5000

// The Partner record in the shape the shared sections read, the same as get_my_profile's.
function profileOf(record) {
	if (!record) return null
	return {
		...record,
		apps: (record.apps || []).map((row) => row.app),
		migrations: (record.migrations || []).map((row) => row.migration_path),
		languages: (record.languages || []).map((row) => row.language),
		founders: (record.team || []).filter((member) => member.is_founder),
	}
}

export default function setup(context) {
	startTracking(context)
	const { route, partner, showHeaderConnect, selectedStoryIndustry, toast } = context
	const myContext = useMyContext()

	// Reviews: any signed-in user writes as many as they like, except about a partner they work for. ?review=1, from a review request the customer just confirmed, opens the form until
	// they have reviewed, so going Back to it or reloading doesn't open it again.
	const { call, reviewDialogOpen, reviewRating, reviewHeadline, reviewQuote } = context
	async function openReview({ fromLink = false } = {}) {
		if (window.is_guest) {
			goToSignIn()
			return
		}
		try {
			const { has_reviewed, is_own_partner } = await call("connect.api.partner.get_my_review_for_partner", {
				partner: route.params.partner_id,
			})
			if (is_own_partner) {
				if (!fromLink) toast.info("You can't review a partner you work for.")
				return
			}
			if (fromLink && has_reviewed) return
			reviewRating.value = 0
			reviewHeadline.value = ""
			reviewQuote.value = ""
			reviewDialogOpen.value = true
		} catch {
			toast.error("Couldn't open the review form. Try again.")
		}
	}
	if (route.query.review && !window.is_guest) openReview({ fromLink: true })

	// ?preview=1, from the partner's own Profile builder: their unsaved profile over the saved
	// one, kept in step as they type in the builder's tab. Only ever this browser's own draft.
	const partnerId = route.params.partner_id
	let savedRecord = null
	function showPreview(draft) {
		if (draft && savedRecord) partner.setData(withPreview(savedRecord, draft))
	}
	if (route.query.preview) {
		const stopWatching = watch(
			() => partner.data,
			(data) => {
				if (!data || savedRecord) return
				savedRecord = data
				showPreview(readPreview(partnerId))
				toast.info("Preview: your unsaved changes. Customers see the saved profile.")
			},
			{ immediate: true },
		)
		const stopListening = onPreviewChange(partnerId, showPreview)
		onScopeDispose(() => {
			stopWatching()
			stopListening()
		})
	}

	// Both Connects on the page: the one beside the partner's name and the header's.
	const connecting = partnerConnect(context)
	function connect() {
		connecting.connectWith({ name: route.params.partner_id, company_name: partner.data?.company_name })
	}

	// Watch the hero's Connect button against the area below the header: when it has
	// scrolled under the header, the header's own Connect appears. The page renders after
	// this runs, so look for the button until it's there.
	let observer = null
	let timer = null
	const startedAt = Date.now()
	function watchHeroConnect() {
		const button = document.querySelector(`[data-component-id="${HERO_CONNECT}"]`)
		const header = document.querySelector(`[data-component-id="${HEADER}"]`)
		if (!button || !header) {
			if (Date.now() - startedAt < WAIT_FOR_PAGE_MS) timer = setTimeout(watchHeroConnect, 100)
			return
		}
		observer = new IntersectionObserver(
			([entry]) => {
				showHeaderConnect.value = !entry.isIntersecting
			},
			{ rootMargin: `-${header.offsetHeight}px 0px 0px 0px` },
		)
		observer.observe(button)
	}
	watchHeroConnect()
	onScopeDispose(() => {
		clearTimeout(timer)
		observer?.disconnect()
	})

	// The sections are the Listing's, never in edit mode here.
	const isEditing = ref(false)
	const profile = computed(() => profileOf(partner.data))
	const stories = computed(() => partner.data?.success_stories || [])
	const customerCurrency = computed(() => viewerCurrency(myContext.data))
	const view = useProfileView({ profile, stories, isEditing, selectedStoryIndustry, forCustomers: true, viewerCurrency: customerCurrency })

	const gallery = useGallery(profile)

	// The first reviews until "Show all"; the list and the rule under each row read this one list.
	const shownReviews = computed(() => {
		const reviews = context.partnerReviews?.data || []
		return context.showAllReviews.value ? reviews : reviews.slice(0, REVIEWS_SHOWN)
	})

	return {
		partnerTile,
		myContext,
		...connecting,
		...view,
		isEditing,
		shownReviews,
		profile,
		connect,
		openReview,
		goToSignIn,
		toggleSavedPartner: () =>
			toggleShortlist(context, { name: route.params.partner_id, company_name: partner.data?.company_name }),
		...gallery,
	}
}
