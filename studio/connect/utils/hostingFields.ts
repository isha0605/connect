// The hosting choice on a Data tab, shared by deals and customers: the fields it brings with it,
// and the reason "Not on Frappe Cloud" needs before it saves.
import { computed, nextTick, ref, watch } from "vue"
import { HOSTING_OPTIONS, HOST_FIELDS, NOT_ON_CLOUD } from "@app/utils/dealData"

const HOSTS = {
	site_url: { label: "Site URL", kind: "website" },
	server_name: { label: "Server name", kind: "server" },
}

export function useHostingFields({ data, save, form }) {
	// "Not on Frappe Cloud" is picked but has no reason yet, so nothing is saved.
	const needsReason = ref(false)

	const hosting = computed(() => (needsReason.value ? NOT_ON_CLOUD : data().values.hosting))
	const values = computed(() => ({ ...data().values, hosting: hosting.value }))

	function hostingFields(label) {
		const menu = { key: "hosting", label, kind: "menu", options: HOSTING_OPTIONS, placeholder: "Select hosting" }
		if (hosting.value === NOT_ON_CLOUD) {
			const reason = { key: "not_on_cloud_reason", label: "Reason for not using Frappe Cloud", prose: true }
			return [menu, { ...reason, requiredMessage: "Add a reason to save this change" }]
		}
		const cost = { key: "hosting_cost", label: "Hosting cost per month", kind: "money" }
		// Both belong to the site or server, so they show once the hosting is picked.
		const host = HOST_FIELDS[data().values.hosting]
		if (!host) return [menu, cost]
		return [menu, cost, { key: host, ...HOSTS[host] }, { key: "cloud_email", label: "Customer's Frappe Cloud email", kind: "email" }]
	}

	// Moving a deal's stage confirms the hosting, so a choice still waiting for its reason goes.
	watch([() => data().values.hosting, () => data().stage], () => (needsReason.value = false))

	async function askReason() {
		needsReason.value = true
		// After the menu has put focus back on itself.
		await nextTick()
		setTimeout(() => form.value?.focusField("not_on_cloud_reason"))
	}

	async function saveWithReason(patch) {
		if (patch.hosting === NOT_ON_CLOUD) return askReason()
		if ("hosting" in patch) {
			needsReason.value = false
			return save({ ...patch, not_on_cloud_reason: "" })
		}
		if (needsReason.value && patch.not_on_cloud_reason) {
			// The hosting cost is kept, out of sight, for when the hosting goes back to Frappe Cloud.
			await save({ hosting: NOT_ON_CLOUD, ...patch })
			needsReason.value = false
			return
		}
		return save(patch)
	}

	return { values, hostingFields, saveWithReason }
}
