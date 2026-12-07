// Saved partners: as on the Partner Directory, Connect on a card opens the New project dialog for
// that partner (partnerConnect.ts).

import { hourlyRate, rateIcon, viewerCurrency } from "@app/utils/money"
import { partnerSummary } from "@app/utils/partnerCard"
import { partnerConnect } from "@app/utils/partnerConnect"
import { removeSavedRow } from "@app/utils/shortlist"
import { useMyContext } from "@app/utils/myContext"
import { partnerTile } from "@app/utils/partnerLogo"

export default function setup(context) {
	const myContext = useMyContext()
	// The cards show each rate in the customer's currency first, and the other currency beside it.
	const rateFor = (amount, currency) => hourlyRate(amount, currency, viewerCurrency(myContext.data))
	return {
		partnerTile,
		myContext,
		...partnerConnect(context),
		hourlyRate: rateFor,
		rateIcon: (currency) => rateIcon(currency, viewerCurrency(myContext.data)),
		partnerSummary,
		removeSavedPartner: (partner) => removeSavedRow(context, context.myShortlistFull, partner),
	}
}
