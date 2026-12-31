// Saves a lead's or customer's notes and follow-ups. `page` is "lead" or "customer"; the record
// is read again after each change, so the tabs and the Activity agree with the server.

const ADD = {
	lead: { note: "connect.api.leads.add_lead_note", followUp: "connect.api.leads.log_lead_follow_up" },
	customer: {
		note: "connect.api.partner_customers.add_customer_note",
		followUp: "connect.api.partner_customers.log_customer_follow_up",
	},
}
const CHANGE = "connect.api.team_records"

export function recordStores({ call, page, name, reload }) {
	async function send(method, args) {
		await call(method, args)
		await reload()
	}
	const change = (action, args) => send(`${CHANGE}.${action}`, { page, name: name.value, ...args })

	return {
		notes: {
			add: (values) => send(ADD[page].note, { name: name.value, ...values }),
			update: (note, values) => change("update_note", { note, ...values }),
			pin: (note, pinned) => change("pin_note", { note, pinned: pinned ? 1 : 0 }),
			remove: (note) => change("delete_note", { note }),
		},
		followUps: {
			add: (values) => send(ADD[page].followUp, { name: name.value, values }),
			update: (follow_up, values) => change("update_follow_up", { follow_up, values: JSON.stringify(values) }),
			remove: (follow_up) => change("delete_follow_up", { follow_up }),
		},
	}
}
