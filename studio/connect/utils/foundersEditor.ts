// The Listing's Founders dialog: the founders who sign the founding story, added, changed and
// removed in the draft, which saves them with the rest of the profile. One dialog shows the list,
// or the form for one founder.

import { computed, ref, watch } from "vue"
import { FOUNDER_LIMITS, MAX_FOUNDERS } from "@app/utils/partnerProfile"

const EMPTY_FOUNDER = { member_name: "", designation: "", bio: "", photo: "" }

function founderProblem(founder) {
	if (!founder.member_name) return "Add the founder's name."
	if (founder.member_name.length > FOUNDER_LIMITS.member_name) return `Shorten the name to ${FOUNDER_LIMITS.member_name} characters.`
	if (founder.designation.length > FOUNDER_LIMITS.designation) return `Shorten the role to ${FOUNDER_LIMITS.designation} characters.`
	return ""
}

// draft is the Listing's draft ref; upload(target, onUploaded) is its image upload.
export function useFoundersEditor({ draft, upload }) {
	const foundersOpen = ref(false)
	// null while the list shows; -1 while adding a founder
	const founderIndex = ref(null)
	const founderForm = ref({ ...EMPTY_FOUNDER })
	const founderError = ref("")
	watch(founderForm, () => (founderError.value = ""), { deep: true })

	const founders = computed(() => draft.value.founders || [])

	function openFounders() {
		founderIndex.value = null
		foundersOpen.value = true
	}

	function editFounder(index) {
		founderForm.value = { ...EMPTY_FOUNDER, ...(index === -1 ? {} : founders.value[index]) }
		founderError.value = ""
		founderIndex.value = index
	}

	function saveFounder() {
		const founder = {
			...founderForm.value,
			member_name: founderForm.value.member_name.trim(),
			designation: (founderForm.value.designation || "").trim(),
		}
		founderError.value = founderProblem(founder)
		if (founderError.value) return

		const list = [...founders.value]
		if (founderIndex.value === -1) list.push(founder)
		else list[founderIndex.value] = founder
		draft.value.founders = list
		founderIndex.value = null
	}

	function removeFounder(index) {
		draft.value.founders = founders.value.filter((_founder, position) => position !== index)
	}

	return {
		foundersOpen,
		founderIndex,
		founderForm,
		founderError,
		founderRows: computed(() =>
			founders.value.map((founder, index) => ({ ...founder, index, last: index === founders.value.length - 1 })),
		),
		canAddFounder: computed(() => founders.value.length < MAX_FOUNDERS),
		founderDialogTitle: computed(() => {
			if (founderIndex.value === null) return "Founders"
			return founderIndex.value === -1 ? "Add founder" : "Edit founder"
		}),
		openFounders,
		editFounder,
		saveFounder,
		removeFounder,
		backToFounders: () => (founderIndex.value = null),
		uploadFounderPhoto: () => upload("founder", (url) => (founderForm.value.photo = url)),
	}
}
