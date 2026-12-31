import { computed, ref, watch } from "vue"
import { toast } from "frappe-ui"
import { STATE_OPTIONS } from "@app/utils/billing"
import { savedReason } from "@app/utils/dataFields"
import { currencyOfCountry, formatMoney } from "@app/utils/money"

// A lead's or customer's Data tab: saved on the record as each field changes, and logged in its
// Activity by the server.

const FIELDS = [
	"deal_value",
	"users",
	"hosting",
	"hosting_cost",
	"not_on_cloud_reason",
	"site_url",
	"server_name",
	"cloud_email",
	"website",
	"state",
	"annual_revenue",
	"company_description",
]
// As the Activity names them.
const MONEY_ENTRIES = ["deal value", "hosting cost per month", "company annual revenue"]
// A request that never answers would hold every save after it.
const SAVE_TIMEOUT_MS = 20000

function inTime(request) {
	let timer
	const late = new Promise((_, reject) => {
		timer = setTimeout(() => reject(Object.assign(new Error("Timed out"), { timedOut: true })), SAVE_TIMEOUT_MS)
	})
	return Promise.race([request, late]).finally(() => clearTimeout(timer))
}

// `method` is the record's update API; only a customer has Starter Packs.
export function useRecordData({ call, record, name, refresh, method, hasPacks = false }) {
	// The text field saved last, with what it held before: the only one that shows Undo.
	const lastSaved = ref(null)
	const catalog = ref([])
	// A menu shows what was picked while it saves, so a second pick adds to it.
	const picked = ref({})
	// The latest value on its way to the server, and that save, by field.
	let sending = {}
	// One save at a time: two at once on a record deadlock on the server.
	let queue = Promise.resolve()

	// The record on screen. A field can still save as the page moves to another one.
	let shownRecord = ""
	watch(
		() => record.value?.name,
		(current) => current && (shownRecord = current),
		{ immediate: true, flush: "sync" },
	)

	watch(name, () => {
		lastSaved.value = null
		picked.value = {}
		sending = {}
	})

	async function loadPacks() {
		try {
			const { packs } = await call("connect.api.starter_pack.get_catalog")
			catalog.value = packs.map((pack) => ({ label: pack.pack_name, value: pack.pack_key }))
		} catch {
			toast.error("Couldn't load the Starter Packs. Refresh the page to try again.")
		}
	}
	if (hasPacks) loadPacks()

	const currency = computed(() => currencyOfCountry(record.value?.country))

	const values = computed(() => {
		const details = record.value?.details || {}
		return {
			starter_packs: (details.starter_packs || []).map((pack) => pack.value),
			...Object.fromEntries(FIELDS.map((field) => [field, details[field] || ""])),
			...picked.value,
		}
	})

	// A pack that's no longer sold stays listed, so it can still be unticked.
	const packOptions = computed(() => {
		const picked = record.value?.details?.starter_packs || []
		return [...catalog.value, ...picked.filter((pack) => !catalog.value.some((option) => option.value === pack.value))]
	})

	// India's states come from a list; every other country's are typed.
	const stateOptions = computed(() => (record.value?.country === "India" ? STATE_OPTIONS : []))

	// Picked from a menu, so the old value can be picked again: no Undo.
	const isPicked = (field) => ["starter_packs", "hosting"].includes(field) || (field === "state" && stateOptions.value.length > 0)

	// Shown at once: reading the record again can fail after the save went through.
	function keep(id, patch) {
		if (record.value?.name !== id) return
		const details = { ...record.value.details, ...patch }
		if (patch.starter_packs) {
			details.starter_packs = patch.starter_packs.map((key) => packOptions.value.find((pack) => pack.value === key) || { value: key, label: key })
		}
		record.value = { ...record.value, details }
	}

	// Saves one change after those before it, and gives back what the field held until then.
	function send(id, field, patch, previous) {
		const saved = queue.then(async () => {
			// Read now, not when the field changed: an earlier save may have failed.
			const held = record.value?.name === id ? record.value.details[field] || "" : previous
			const request = call(method, { name: id, details: JSON.stringify(patch) })
			try {
				await inTime(request)
			} catch (error) {
				// It may still go through: read the record again if it does.
				if (error.timedOut) request.then(refresh, () => {})
				throw error
			}
			keep(id, patch)
			await inTime(refresh()).catch(() => {})
			return held
		})
		queue = saved.catch(() => {})
		return saved
	}

	// Rejects when the save fails, and the field shows that.
	async function saveData(patch) {
		const [[field, value]] = Object.entries(patch)
		// The same value is on its way: its answer is this one's too.
		if (field in sending && String(sending[field].value) === String(value)) return void (await sending[field].saved)
		const previous = field in sending ? sending[field].value : values.value[field]
		// A field left without a change has nothing to save or undo.
		if (String(previous) === String(value)) return
		const id = shownRecord
		// Not while a typed reason rides along: the field must stay if the save fails.
		if (isPicked(field) && !patch.not_on_cloud_reason) picked.value = { ...picked.value, [field]: value }
		const saved = send(id, field, patch, previous)
		sending[field] = { value, saved }
		let held
		try {
			held = await saved
		} finally {
			// A later change to the same field is still on its way.
			if (sending[field]?.saved === saved) {
				delete sending[field]
				const { [field]: done, ...rest } = picked.value
				picked.value = rest
			}
		}
		// Another record's Undo would write this one's old value into it.
		if (id !== name.value) return
		lastSaved.value = isPicked(field) ? savedReason(patch) : { field, previous: Array.isArray(held) ? held.map((pack) => pack.value) : held }
	}

	async function undoData() {
		if (!lastSaved.value) return
		await saveData({ [lastSaved.value.field]: lastSaved.value.previous })
		lastSaved.value = null
	}

	const recordData = computed(() => ({
		currency: currency.value,
		stateOptions: stateOptions.value,
		packOptions: packOptions.value,
		values: values.value,
	}))

	// The server sends amounts as bare numbers.
	const withMoney = (entry) => {
		if (!MONEY_ENTRIES.includes(entry.field)) return entry
		// Version history writes them with thousands separators.
		const amount = (value) => Number(String(value).replace(/,/g, ""))
		const shown = (value) => (amount(value) ? formatMoney(amount(value), currency.value) : value)
		return { ...entry, from: shown(entry.from), to: shown(entry.to) }
	}

	return { recordData, lastSaved, saveData, undoData, withMoney }
}
