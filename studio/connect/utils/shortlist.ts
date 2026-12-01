// Saving a partner (the bookmark on a directory card and on a profile) and taking them off the
// saved list. Each change ends in a toast that names the partner. A removal can be undone from
// its toast, and Undo puts the partner back where they were.

import { GUEST_SHORTLIST_KEY } from "@app/utils/guestShortlist"

const SAVED_ROUTE = "/saved-partners"
const FAILED = "Couldn't update your saved partners. Try again."
// Long enough to read the name and reach Undo.
const UNDO_TOAST_DURATION_MS = 8000

// A partner row from the directory or the saved list: `name` is the Partner id.
interface SavedPartner {
	name: string
	company_name?: string
}

// A page's resource of partner rows, such as the saved list.
interface PartnerRows {
	data: SavedPartner[] | null
}

const ADD = "connect.api.customer.add_to_shortlist"
const REMOVE = "connect.api.customer.remove_from_shortlist"

// ---- The bookmark: directory cards and the profile ----

// A customer's list: the bookmark changes at once, and changes back if the server refuses.
export function toggleShortlist(context, partner: SavedPartner) {
	const { myShortlist, call } = context
	const previous: string[] = myShortlist.data || []
	const isSaved = previous.includes(partner.name)
	myShortlist.data = isSaved ? previous.filter((name) => name !== partner.name) : [...previous, partner.name]

	call(isSaved ? REMOVE : ADD, { partner: partner.name })
		.then(() => {
			const undo = () => toggleShortlist(context, partner)
			isSaved ? showRemoved(context, partner, undo) : showSaved(context, partner)
			myShortlist.reload()
		})
		.catch((error) => {
			myShortlist.data = previous
			showFailed(context, error)
		})
}

// A guest's list is kept in this browser until they sign in (guestShortlist.ts).
export function toggleGuestShortlist(context, partner: SavedPartner) {
	const { localShortlist } = context
	const names: string[] = localShortlist.value || []
	const isSaved = names.includes(partner.name)
	setGuestShortlist(context, isSaved ? names.filter((name) => name !== partner.name) : [...names, partner.name])

	if (!isSaved) return showSaved(context, partner)
	showRemoved(context, partner, () => toggleGuestShortlist(context, partner))
}

// ---- A list of saved partners: the Saved partners page and Home ----

// The row leaves the list at once and comes back in its place if the server refuses, or on Undo.
export function removeSavedRow(context, rows: PartnerRows, partner: SavedPartner) {
	const index = takeOut(rows, partner)
	context
		.call(REMOVE, { partner: partner.name })
		.then(() => showRemoved(context, partner, () => restoreSavedRow(context, rows, partner, index)))
		.catch((error) => {
			putBack(rows, partner, index)
			showFailed(context, error)
		})
}

function restoreSavedRow(context, rows: PartnerRows, partner: SavedPartner, index: number) {
	putBack(rows, partner, index)
	context.call(ADD, { partner: partner.name }).catch((error) => {
		takeOut(rows, partner)
		showFailed(context, error)
	})
}

// A guest's row: the rows come from the browser's list of names, so both change together.
export function removeGuestSavedRow(context, rows: PartnerRows, partner: SavedPartner) {
	const names: string[] = context.localShortlist.value || []
	const nameIndex = names.indexOf(partner.name)
	const index = takeOut(rows, partner)
	setGuestShortlist(context, names.filter((name) => name !== partner.name))

	showRemoved(context, partner, () => {
		putBack(rows, partner, index)
		const restored = [...(context.localShortlist.value || [])]
		restored.splice(nameIndex, 0, partner.name)
		setGuestShortlist(context, restored)
	})
}

// ---- Shared ----

function takeOut(rows: PartnerRows, partner: SavedPartner): number {
	const index = (rows.data || []).findIndex((row) => row.name === partner.name)
	rows.data = (rows.data || []).filter((row) => row.name !== partner.name)
	return index
}

function putBack(rows: PartnerRows, partner: SavedPartner, index: number) {
	const current = (rows.data || []).filter((row) => row.name !== partner.name)
	current.splice(index < 0 ? current.length : index, 0, partner)
	rows.data = current
}

function setGuestShortlist(context, names: string[]) {
	context.localShortlist.value = names
	try {
		localStorage.setItem(GUEST_SHORTLIST_KEY, JSON.stringify(names))
	} catch (error) {
		// Private browsing can refuse storage; the list still holds for this visit.
	}
}

function displayName(partner: SavedPartner): string {
	return partner.company_name || "Partner"
}

// "View saved" is left off on the saved list itself, and where the page has no router.
function showSaved(context, partner: SavedPartner) {
	const { toast, router } = context
	const canOpenSaved = router && router.currentRoute.value.path !== SAVED_ROUTE
	toast.success(`${displayName(partner)} saved`, {
		action: canOpenSaved ? { label: "View saved", onClick: () => router.push(SAVED_ROUTE) } : undefined,
	})
}

function showRemoved(context, partner: SavedPartner, undo: () => void) {
	context.toast.success(`${displayName(partner)} removed from saved`, {
		duration: UNDO_TOAST_DURATION_MS,
		action: { label: "Undo", onClick: undo },
	})
}

function showFailed(context, error) {
	context.toast.error(error?.messages?.[0] || FAILED)
}
