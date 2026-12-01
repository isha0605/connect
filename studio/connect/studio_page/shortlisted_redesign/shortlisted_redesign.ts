// Saved partners: as on the Partner Directory, Connect on a card opens the New project dialog for
// that partner (partnerConnect.ts).

import { hourlyRate, viewerCurrency } from "@app/utils/money"
import { partnerSummary } from "@app/utils/partnerCard"
import { partnerConnect } from "@app/utils/partnerConnect"
import { removeSavedRow } from "@app/utils/shortlist"
import { useMyContext } from "@app/utils/myContext"

export default function setup(context) {
	const myContext = useMyContext()
	// The cards show each partner's rate in their own currency, with a rough amount in the customer's.
	const rateFor = (amount, currency) => hourlyRate(amount, currency, viewerCurrency(myContext.data))
	return {
		myContext,
		...partnerConnect(context),
		hourlyRate: rateFor,
		partnerSummary,
		removeSavedPartner: (partner) => removeSavedRow(context, context.myShortlistFull, partner),
	}
}
