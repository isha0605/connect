// The side panel on a lead or customer. Below 1024px it's closed until Details opens it over the
// page, so the keyboard has to follow it in and back out.

import { nextTick, onScopeDispose, ref, watch } from "vue"

// An open menu, dialog or "+2" list, which takes Escape for itself. A tooltip doesn't count.
const OPEN_LAYER = "[data-dismissable-layer]:not(:has([role=tooltip]))"

interface SidePanelBlocks {
	panel: string
	openButton: string
	closeButton: string
	// What the panel covers on a phone.
	page: string
}

const find = (componentId: string) => document.querySelector<HTMLElement>(`[data-component-id="${componentId}"]`)

export function useSidePanel(blocks: SidePanelBlocks) {
	const sideOpen = ref(false)
	const phone = window.matchMedia("(max-width: 639px)")

	async function openSide() {
		sideOpen.value = true
		await nextTick()
		find(blocks.closeButton)?.focus()
	}

	async function closeSide() {
		sideOpen.value = false
		await nextTick()
		find(blocks.openButton)?.focus()
	}

	// On a phone the panel hides the page behind it, so Tab mustn't reach that page.
	function updatePageBehind() {
		const page = find(blocks.page)
		if (page) page.inert = sideOpen.value && phone.matches
	}

	function onKeydown(event: KeyboardEvent) {
		if (event.key !== "Escape" || document.querySelector(OPEN_LAYER)) return
		const focused = document.activeElement
		if (focused === document.body || find(blocks.panel)?.contains(focused)) closeSide()
	}

	// Capture, so an open menu is still there to be seen when its own Escape is pressed.
	watch(
		sideOpen,
		(isOpen) => {
			updatePageBehind()
			if (isOpen) window.addEventListener("keydown", onKeydown, true)
			else window.removeEventListener("keydown", onKeydown, true)
		},
		{ flush: "post" },
	)
	phone.addEventListener("change", updatePageBehind)
	onScopeDispose(() => {
		phone.removeEventListener("change", updatePageBehind)
		window.removeEventListener("keydown", onKeydown, true)
	})

	return { sideOpen, openSide, closeSide }
}
