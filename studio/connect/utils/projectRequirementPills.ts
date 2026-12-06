// The project header's properties row (Pragati's project header): apps, budget and timeline, each
// edited in place until a partner is hired, then where the partners are, as a fact. Before the
// requirements go out a change just saves. After, a budget or timeline change waits a few seconds
// behind an Undo toast and then goes to every partner who has them, as one update; a change of
// apps asks first, since it changes what was quoted.

import { computed, onScopeDispose, ref, watch } from "vue"
import { budgetCurrency, budgetOptions, startingBudgetCurrency } from "@app/utils/recommendation"
import { TIMELINES } from "@app/utils/projectDialog"

const SEND_HOLD_MS = 5000
const HOLD_TOAST = "requirements-hold"
const SAVED = { budget: "Budget updated", timeline: "Go-live updated", apps: "Apps updated" }

export function useRequirementPills({ call, toast, project, quotesSoFar, appCatalog, onSaved }) {
	const canEdit = computed(() => ["Draft", "Shared", "Hiring"].includes(project.value?.status))
	// Locked, not hidden, while a hire request is out: the pickers still open so the picks can be
	// read, every option off, and the reason at the foot of the list.
	const pickerLock = computed(() =>
		project.value?.status === "Hiring"
			? `Locked while ${project.value?.hired?.company_name || "your partner"} answers your hire request`
			: "",
	)
	const sentTo = computed(() => project.value?.update_recipients || 0)
	const lock = (options) => (pickerLock.value ? options.map((option) => ({ ...option, disabled: true })) : options)

	// Resolves to whether it saved; a failure is told here.
	function save(answers) {
		return call("connect.api.projects.update_requirements", { name: project.value.name, answers: JSON.stringify(answers) })
			.then((updated) => {
				onSaved(updated)
				return true
			})
			.catch((error) => {
				toast.error(error?.messages?.[0] || "Couldn't save that. Try again.")
				return false
			})
	}

	// ---- Budget and timeline, held for Undo once partners have them ----
	const pending = ref({})
	let holdTimer = null
	const termValue = (key) => pending.value[key] ?? project.value?.[key] ?? ""
	const budgetChoices = computed(() => {
		const currency = project.value?.country
			? startingBudgetCurrency(project.value.country)
			: budgetCurrency(project.value?.budget) || startingBudgetCurrency("")
		return lock(budgetOptions(currency))
	})
	const timelineChoices = computed(() => lock(TIMELINES.map((label) => ({ label, value: label }))))

	function setTerm(key, value) {
		if (value === termValue(key)) return
		if (!sentTo.value) return save({ [key]: value }).then((saved) => saved && toast.success(SAVED[key]))

		const next = { ...pending.value, [key]: value }
		for (const field of Object.keys(next)) if (next[field] === (project.value?.[field] ?? "")) delete next[field]
		pending.value = next
		clearTimeout(holdTimer)
		if (!Object.keys(next).length) return toast.dismiss(HOLD_TOAST)

		holdTimer = setTimeout(() => {
			commitPending()
			toast.dismiss(HOLD_TOAST)
		}, SEND_HOLD_MS)
		const parts = Object.keys(next)
		const what = parts.length > 1 ? "changes" : parts[0]
		toast(`${sentTo.value} ${sentTo.value === 1 ? "partner" : "partners"} will see the new ${what}`, {
			id: HOLD_TOAST,
			duration: SEND_HOLD_MS,
			action: { label: "Undo", onClick: undoPending },
		})
	}

	function commitPending() {
		clearTimeout(holdTimer)
		holdTimer = null
		const patch = { ...pending.value }
		const n = sentTo.value
		pending.value = {}
		if (!Object.keys(patch).length || !project.value) return
		save(patch).then((saved) => saved && toast.success(`Sent to ${n} ${n === 1 ? "partner" : "partners"}`))
	}

	function undoPending() {
		clearTimeout(holdTimer)
		holdTimer = null
		pending.value = {}
	}

	// Leaving the page mid-hold sends what was held, as the timer would have.
	onScopeDispose(commitPending)

	// ---- Apps: picked in a multi-select that commits when it closes ----
	const appsOpen = ref(false)
	const appsDraft = ref([])
	const appsConfirm = ref(null)
	const appOptions = computed(() => lock((appCatalog.value.apps || []).map((app) => ({ label: app, value: app }))))
	const apps = computed(() => project.value?.apps || [])
	const appLogos = computed(() => apps.value.map((app) => ({ label: app, image: appCatalog.value.logos?.[app] || "" })))
	const appLabel = computed(() => (apps.value.length === 1 ? apps.value[0] : `${apps.value.length} apps`))
	// Any app's logo, picked or not, for the picker's options.
	const appLogoOf = (app) => appCatalog.value.logos?.[app] || undefined

	watch(appsOpen, (isOpen) => {
		if (isOpen) appsDraft.value = [...apps.value]
		else commitApps()
	})

	function commitApps() {
		const before = apps.value
		const after = appsDraft.value || []
		if (before.length === after.length && before.every((app) => after.includes(app))) return
		if (!after.length) return toast("Pick at least one app")
		if (!sentTo.value) return save({ apps: after }).then((saved) => saved && toast.success(SAVED.apps))
		appsConfirm.value = { apps: [...after], ...appsChangeCopy(before, after) }
	}

	// The alert says what the quotes were priced on; the body says what that means.
	function appsChangeCopy(before, after) {
		const added = after.filter((app) => !before.includes(app))
		const removed = before.filter((app) => !after.includes(app))
		const n = sentTo.value
		const q = quotesSoFar()
		const pricedOn =
			added.length + removed.length > 1 ? "on your old apps" : added.length ? `without ${added[0]}` : `with ${removed[0]}`
		const change = [added.length && `You added ${listOf(added)}.`, removed.length && `You removed ${listOf(removed)}.`]
			.filter(Boolean)
			.join(" ")
		return {
			title: `Send this change to ${n} ${n === 1 ? "partner" : "partners"}?`,
			alert: q ? `${q} ${q === 1 ? "quote was" : "quotes were"} priced ${pricedOn}` : "",
			body: q
				? `${q === 1 ? "That quote" : "Those quotes"} may no longer match what you need. Each partner sees what changed, and those who quoted may revise.`
				: `${change} Each partner sees what changed.`,
		}
	}

	function confirmApps() {
		const n = sentTo.value
		save({ apps: appsConfirm.value.apps }).then((saved) => saved && toast.success(`Sent to ${n} ${n === 1 ? "partner" : "partners"}`))
		appsConfirm.value = null
	}

	// Where the partners are: the company's country when partners are there, else anywhere.
	const regionLabel = computed(() => {
		const countries = project.value?.criteria?.countries || []
		return countries.length ? `Partners in ${listOf(countries)}` : "Partners anywhere"
	})

	return {
		canEdit,
		pickerLock,
		termValue,
		setTerm,
		budgetChoices,
		timelineChoices,
		appsOpen,
		appsDraft,
		appOptions,
		appLogos,
		appLabel,
		appLogoOf,
		appsConfirm,
		confirmApps,
		regionLabel,
	}
}

function listOf(items) {
	return items.length > 1 ? `${items.slice(0, -1).join(", ")} and ${items.at(-1)}` : items[0] || ""
}
