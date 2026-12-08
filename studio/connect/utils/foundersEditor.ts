// The founders who sign the founding story, edited as rows in the Listing's draft, which saves
// them with the rest of the profile. A row without a name stays on screen but is not saved.

import { computed, nextTick, ref } from "vue"
import { FOUNDER_NAME_LIMIT, MAX_FOUNDERS, imageTile } from "@app/utils/partnerProfile"

const EMPTY_FOUNDER = { member_name: "", designation: "", bio: "", photo: "" }

// draft is the Listing's draft ref; upload(target, onUploaded) is its image upload.
export function useFoundersEditor({ draft, upload }) {
	// rows the admin has left at least once, so an empty name only shows its error after that
	const leftRows = ref(new Set())

	// the founder whose photo is open in the viewer, and that photo's width over its height
	const viewedIndex = ref(null)
	const viewedRatio = ref(1)

	const founders = computed(() => draft.value.founders || [])

	function updateFounder(index, changes) {
		draft.value.founders = founders.value.map((founder, position) => (position === index ? { ...founder, ...changes } : founder))
	}

	function addFounder() {
		draft.value.founders = [...founders.value, { ...EMPTY_FOUNDER }]
		nextTick(() => {
			const inputs = document.querySelectorAll('[data-component-id="founding-founder-name-input"]')
			const input = inputs[inputs.length - 1]
			;(input?.matches("input") ? input : input?.querySelector("input"))?.focus()
		})
	}

	function removeFounder(index) {
		draft.value.founders = founders.value.filter((_founder, position) => position !== index)
		const kept = [...leftRows.value].filter((row) => row !== index)
		leftRows.value = new Set(kept.map((row) => (row > index ? row - 1 : row)))
	}

	function uploadFounderPhoto(index) {
		upload("founder", (url) => updateFounder(index, { photo: url }))
	}

	// the camera menu on a founder who has a photo, as on the Desk form sidebar image
	function photoMenu(index) {
		return [
			{ label: "Change photo", icon: "lucide-image-plus", onClick: () => uploadFounderPhoto(index) },
			{ label: "Remove photo", icon: "lucide-trash-2", theme: "red", onClick: () => updateFounder(index, { photo: "" }) },
		]
	}

	function viewedFounder() {
		return founders.value[viewedIndex.value]
	}

	// the viewer closes first, as on the Desk, so the upload or removal shows on the row
	function closeViewerThen(action) {
		const index = viewedIndex.value
		viewedIndex.value = null
		action(index)
	}

	function viewFounderPhoto(index) {
		// the dialog hands focus back to what had it, so a mouse click still returns to the photo
		const rows = document.querySelectorAll('[data-component-id="founding-founder-item"]')
		rows[index]?.querySelector('[data-component-id="founding-founder-photo-view"]')?.focus()

		// the viewer opens once the photo's shape is known, so its crop circle doesn't jump
		const image = new Image()
		image.onload = () => openViewer(index, image.naturalWidth / image.naturalHeight || 1)
		image.onerror = () => openViewer(index, 1)
		image.src = founders.value[index].photo
	}

	function openViewer(index, ratio) {
		viewedRatio.value = ratio
		viewedIndex.value = index
	}

	// The photo fills the frame as far as its shape allows; frame sizes are container units.
	// The circle is its shorter side, centered, which is what the round avatar shows.
	function photoViewerSizes(ratio) {
		const width = `min(100cqw, calc(100cqh * ${ratio}))`
		const height = `min(100cqh, calc(100cqw / ${ratio}))`
		return { photoWidth: width, photoHeight: height, circleSize: ratio >= 1 ? height : width }
	}

	function downloadViewedPhoto() {
		const photo = viewedFounder().photo
		const link = document.createElement("a")
		link.href = photo
		link.download = photo.split("/").pop().split("?")[0]
		// another site's image can't be downloaded, so it opens in a new tab instead
		link.target = "_blank"
		link.rel = "noopener"
		link.click()
	}

	return {
		photoViewer: computed(() => {
			const founder = viewedFounder()
			return {
				open: Boolean(founder?.photo),
				name: founder?.member_name || "",
				image: imageTile(founder?.photo),
				...photoViewerSizes(viewedRatio.value),
			}
		}),
		viewFounderPhoto,
		closePhotoViewer: () => (viewedIndex.value = null),
		downloadViewedPhoto,
		changeViewedPhoto: () => closeViewerThen(uploadFounderPhoto),
		removeViewedPhoto: () => closeViewerThen((index) => updateFounder(index, { photo: "" })),
		founderRows: computed(() =>
			founders.value.map((founder, index) => ({
				...founder,
				index,
				photoMenu: photoMenu(index),
				error: leftRows.value.has(index) && !founder.member_name.trim() ? "Add a name, or remove this founder." : "",
			})),
		),
		canAddFounder: computed(() => founders.value.length < MAX_FOUNDERS),
		founderNameLimit: FOUNDER_NAME_LIMIT,
		addFounder,
		removeFounder,
		setFounderName: (index, name) => updateFounder(index, { member_name: name }),
		leaveFounderName: (index) => (leftRows.value = new Set([...leftRows.value, index])),
		uploadFounderPhoto,
	}
}
