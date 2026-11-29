// Saving a partner (the bookmark on a directory card and on a profile) and taking them off the
// saved list. Each change ends in a toast, so the visitor knows it worked.

import { GUEST_SHORTLIST_KEY } from "@app/utils/guestShortlist"

const SAVED = "Partner saved"
const REMOVED = "Partner removed from saved"
const FAILED = "Couldn't update your saved partners. Try again."

function toggled(names: string[], partner: string): string[] {
	return names.includes(partner) ? names.filter((name) => name !== partner) : [...names, partner]
}

// A customer's list: the bookmark changes at once, and changes back if the server refuses.
export function toggleShortlist(context, partner: string) {
	const { myShortlist, call, toast } = context
	const previous: string[] = myShortlist.data || []
	const isSaved = previous.includes(partner)
	myShortlist.data = toggled(previous, partner)

	const method = isSaved ? "connect.api.customer.remove_from_shortlist" : "connect.api.customer.add_to_shortlist"
	call(method, { partner })
		.then(() => {
			toast.success(isSaved ? REMOVED : SAVED)
			myShortlist.reload()
		})
		.catch((error) => {
			myShortlist.data = previous
			toast.error(error?.messages?.[0] || FAILED)
		})
}

// A guest's list is kept in this browser until they sign in (guestShortlist.ts).
export function toggleGuestShortlist(context, partner: string) {
	const { localShortlist, toast } = context
	const isSaved = (localShortlist.value || []).includes(partner)
	localShortlist.value = toggled(localShortlist.value || [], partner)
	saveGuestShortlist(localShortlist.value)
	toast.success(isSaved ? REMOVED : SAVED)
}

// Used where a saved partner can only be removed: the Shortlisted page and Home's saved partners.
export function removeFromShortlist(context, partner: string): Promise<boolean> {
	const { call, toast } = context
	return call("connect.api.customer.remove_from_shortlist", { partner })
		.then(() => {
			toast.success(REMOVED)
			return true
		})
		.catch((error) => {
			toast.error(error?.messages?.[0] || FAILED)
			return false
		})
}

export function removeFromGuestShortlist(context, partner: string) {
	const { localShortlist, toast } = context
	localShortlist.value = (localShortlist.value || []).filter((name) => name !== partner)
	saveGuestShortlist(localShortlist.value)
	toast.success(REMOVED)
}

function saveGuestShortlist(names: string[]) {
	try {
		localStorage.setItem(GUEST_SHORTLIST_KEY, JSON.stringify(names))
	} catch (error) {
		// Private browsing can refuse storage; the list still holds for this visit.
	}
}
