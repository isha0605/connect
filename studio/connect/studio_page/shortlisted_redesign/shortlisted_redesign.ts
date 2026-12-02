// Shortlisted: as on the Partner Directory, Connect on a card opens the New project dialog for
// that partner (partnerConnect.ts), and a guest's shortlist is added to their account once they
// sign in.

import { computed, watch } from "vue"
import { carryGuestShortlist } from "@app/utils/guestShortlist"
import { hourlyRate, rateIcon, viewerCurrency } from "@app/utils/money"
import { partnerSummary } from "@app/utils/partnerCard"
import { partnerConnect } from "@app/utils/partnerConnect"
import { removeGuestSavedRow, removeSavedRow } from "@app/utils/shortlist"
import { useMyContext } from "@app/utils/myContext"

export default function setup(context) {
	const myContext = useMyContext()
	carryGuestShortlist(context, {
		localShortlist: context.localShortlist,
		onAdded: () => {
			context.localShortlistDetails.update({ params: { names: "[]" } })
			context.myShortlistFull.reload()
		},
	})
	// A later reload of the guest's rows asks for the names the browser holds now.
	watch(context.localShortlist, (names) =>
		context.localShortlistDetails.update({ params: { names: JSON.stringify(names || []) } }),
	)

	// The account's partners, then any a guest saved in this browser that the account doesn't have yet.
	const savedRows = computed(() => {
		const saved = context.myShortlistFull.data || []
		const guestOnly = (context.localShortlistDetails.data || []).filter((row) => !saved.some((savedRow) => savedRow.name === row.name))
		return saved.concat(guestOnly)
	})

	// The cards show each rate in the customer's currency first, and the other currency beside it.
	const rateFor = (amount, currency) => hourlyRate(amount, currency, viewerCurrency(myContext.data))
	return {
		myContext,
		...partnerConnect(context),
		hourlyRate: rateFor,
		rateIcon: (currency) => rateIcon(currency, viewerCurrency(myContext.data)),
		savedRows,
		partnerSummary,
		removeSavedPartner: (partner) => removeSavedPartner(context, partner),
	}
}

// A guest's partner is in this browser's list; a customer's is on their account.
function removeSavedPartner(context, partner) {
	const { localShortlist, localShortlistDetails, myShortlistFull } = context
	if ((localShortlist.value || []).includes(partner.name)) {
		removeGuestSavedRow(context, localShortlistDetails, partner)
		return
	}

	removeSavedRow(context, myShortlistFull, partner)
}
