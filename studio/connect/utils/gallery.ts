// The photo lightbox the partner profile and the partner's own Listing share: the Studio component
// partnerprofilelightbox reads what useGallery returns. A photo opens over the page, never in a new tab.

import { computed, nextTick, onScopeDispose, ref, watch } from "vue"

const GALLERY_CLOSE = '[data-component-id="gallery-lightbox-close"]'
const GALLERY_CONTROLS = `${GALLERY_CLOSE}, [data-component-id="gallery-lightbox-prev"], [data-component-id="gallery-lightbox-next"], [data-component-id="gallery-lightbox"] video`

function escapeAttr(value) {
	return String(value).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;")
}

// profile is the page's profile ref. Each of its photos is an image, or a video with the image as
// its cover. Kept in the photos' own order, so a tile's index is its place in the lightbox.
export function useGallery(profile) {
	const galleryItems = computed(() =>
		(profile.value?.photos || []).map((photo) => ({ image: photo.image || "", video: photo.video || "" })),
	)

	// -1 while the lightbox is closed.
	const galleryIndex = ref(-1)
	const galleryOpen = computed(() => galleryIndex.value >= 0)
	const galleryCounter = computed(() => `${galleryIndex.value + 1} / ${galleryItems.value.length}`)

	function openGallery(index) {
		if (galleryItems.value[index]) galleryIndex.value = index
	}

	function closeGallery() {
		galleryIndex.value = -1
	}

	function showPrevious() {
		const count = galleryItems.value.length
		galleryIndex.value = (galleryIndex.value - 1 + count) % count
	}

	function showNext() {
		galleryIndex.value = (galleryIndex.value + 1) % galleryItems.value.length
	}

	// Rebuilt for each item, so moving on from a video stops it.
	const lightboxMedia = computed(() => {
		const item = galleryItems.value[galleryIndex.value]
		if (!item) return ""
		const fit = "max-width:100%;max-height:100%;border-radius:12px;display:block;"
		if (item.video) {
			const poster = item.image ? ` poster="${escapeAttr(item.image)}"` : ""
			return `<video src="${escapeAttr(item.video)}"${poster} controls autoplay playsinline style="${fit}"></video>`
		}
		return `<img src="${escapeAttr(item.image)}" alt="" style="${fit}object-fit:contain;">`
	})

	// Tab cycles through the lightbox's own controls, so focus never lands on the page behind it.
	function keepFocusInGallery(event) {
		const controls = [...document.querySelectorAll(GALLERY_CONTROLS)].filter((control) => control.offsetParent)
		if (!controls.length) return
		event.preventDefault()
		const current = controls.indexOf(document.activeElement)
		const step = event.shiftKey ? controls.length - 1 : 1
		controls[(current + step) % controls.length].focus()
	}

	function onGalleryKey(event) {
		if (event.key === "Escape") closeGallery()
		else if (event.key === "ArrowLeft") showPrevious()
		else if (event.key === "ArrowRight") showNext()
		else if (event.key === "Tab") keepFocusInGallery(event)
	}

	// Focus moves to Close on open and back to the photo that opened the lightbox on close.
	let focusBeforeGallery = null
	watch(galleryOpen, (open) => {
		if (open) {
			focusBeforeGallery = document.activeElement
			window.addEventListener("keydown", onGalleryKey)
			nextTick(() => document.querySelector(GALLERY_CLOSE)?.focus())
		} else {
			window.removeEventListener("keydown", onGalleryKey)
			focusBeforeGallery?.focus()
			focusBeforeGallery = null
		}
	})
	onScopeDispose(() => window.removeEventListener("keydown", onGalleryKey))

	return {
		openMedia: (photo) => openGallery(photo.index),
		galleryItems,
		galleryOpen,
		galleryCounter,
		closeGallery,
		showPrevious,
		showNext,
		lightboxMedia,
	}
}
