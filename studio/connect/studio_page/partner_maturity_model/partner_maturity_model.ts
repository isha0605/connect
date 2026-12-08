import { useMyContext } from "@app/utils/myContext"

const LEVELS = [
	{ level: "1", description: "The company-level certification is not done yet." },
	{ level: "2", description: "The company is certified. Its first SOP audit is not done yet." },
	{
		level: "3",
		description:
			"Certified and audited. Some processes are not defined or not followed, and work is tracked across spreadsheets or several apps.",
	},
	{
		level: "4",
		description:
			"Processes are defined, from the SOPs or the partner's own, and are followed in part or in full. Decisions do not yet come from data, and the business plan may not be clear.",
	},
	{
		level: "5",
		description:
			"Processes closely follow SOP best practices. The partner reviews its data on a regular cadence, makes decisions from it, and acts on feedback from leads and customers.",
	},
]

const SECTIONS = [
	{
		title: "How Frappe sets the level",
		body: "Frappe's Ecosystem team audits each partner's processes and the tools they use to track their work. The partner shows evidence that they follow the SOPs. Gaps found in an audit are recorded, and the partner can fix them and ask for a new audit.",
	},
	{
		title: "What it means for you",
		body: "A higher level means a partner follows the SOPs more closely: clear answers while you decide, a shared project plan with milestones, issues tracked after go-live, and your feedback acted on.",
	},
]

/** Public page that explains the Partner Maturity Model. The PMM icon on a partner's profile links here. */
export default function setup() {
	return { myContext: useMyContext(), levels: LEVELS, sections: SECTIONS }
}
