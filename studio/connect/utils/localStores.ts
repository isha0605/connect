// Saves a sample deal's notes and follow-ups in the page, until the Deal record lands (issue 1),
// which also sends the invites.

export function localStores({ data, myName }) {
	const change = (key, fn) => (data.value = { ...data.value, [key]: fn(data.value[key]) })
	const patch = (key, id, values) => change(key, (rows) => rows.map((row) => (row.id === id ? { ...row, ...values } : row)))
	const remove = (key, id) => change(key, (rows) => rows.filter((row) => row.id !== id))
	// The dialogs name a time as the server does; the sample rows call it `at`.
	const row = ({ followed_up_on, content, ...values }) => ({
		...values,
		...(followed_up_on === undefined ? {} : { at: followed_up_on }),
		...(content === undefined ? {} : { text: content }),
	})
	const add = (key, values) =>
		change(key, (rows) => [{ id: `local-${Date.now()}`, by_name: myName.value, ...row(values) }, ...rows])

	return {
		notes: {
			add: async (values) => add("notes", { ...values, at: new Date().toISOString(), pinned: false }),
			update: async (id, values) => patch("notes", id, row(values)),
			pin: async (id, pinned) => patch("notes", id, { pinned }),
			remove: async (id) => remove("notes", id),
		},
		followUps: {
			add: async (values) => add("follow_ups", { ...values, logged_at: new Date().toISOString() }),
			update: async (id, values) => patch("follow_ups", id, row(values)),
			remove: async (id) => remove("follow_ups", id),
		},
	}
}
