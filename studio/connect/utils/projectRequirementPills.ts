// The project header's properties row (Pragati's project header): apps, budget, timeline and where
// the partners are, read back. They change only from All requirements (⋯) → Edit.

import { computed } from "vue"

export function useRequirementPills({ project, appCatalog }) {
	const apps = computed(() => project.value?.apps || [])
	const appLogos = computed(() => apps.value.map((app) => ({ label: app, image: appCatalog.value.logos?.[app] || "" })))
	const appLabel = computed(() => (apps.value.length === 1 ? apps.value[0] : `${apps.value.length} apps`))
	const termValue = (key) => project.value?.[key] ?? ""

	// Where the partners are: the company's country when partners are there, else anywhere.
	const regionLabel = computed(() => {
		const countries = project.value?.criteria?.countries || []
		return countries.length ? `Partners in ${listOf(countries)}` : "Partners anywhere"
	})

	return { appLogos, appLabel, termValue, regionLabel }
}

function listOf(items) {
	return items.length > 1 ? `${items.slice(0, -1).join(", ")} and ${items.at(-1)}` : items[0] || ""
}
