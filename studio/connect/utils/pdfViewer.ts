// A PDF drawn by pdf.js inside the chat's file viewer, with its own zoom and page count, so it
// looks and zooms the same in every browser and under the viewer's one header.

import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch, type Ref } from "vue"
import { GlobalWorkerOptions, getDocument, type PDFDocumentProxy, type RenderTask } from "pdfjs-dist"
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url"

GlobalWorkerOptions.workerSrc = workerUrl

// Zoom is relative to the fitted width: 1 is "fit", as the viewer opens.
const ZOOM_STEPS = [0.5, 0.75, 1, 1.25, 1.5, 2, 3]
// A page wider than this is hard to read on a wide screen, so "fit" stops here.
const MAX_FIT_WIDTH = 960
const SIDE_GUTTER = 48
const PHONE_GUTTER = 16

type PageSize = { width: number; height: number }

export function usePdfViewer(url: Ref<string>, scroller: Readonly<Ref<HTMLElement | null>>) {
	const pageSizes = ref<PageSize[]>([])
	const zoom = ref(1)
	const fitWidth = ref(0)
	const currentPage = ref(1)
	const isLoading = ref(true)
	const hasError = ref(false)

	let pdf: PDFDocumentProxy | null = null
	let loadingTask: ReturnType<typeof getDocument> | null = null
	const pageElements: HTMLElement[] = []
	const visible = new Set<number>()
	const renderedScale = new Map<number, number>()
	const renderTasks = new Map<number, RenderTask>()
	let intersections: IntersectionObserver | null = null
	let resizes: ResizeObserver | null = null

	const scale = computed(() => {
		const first = pageSizes.value[0]
		return first && fitWidth.value ? (zoom.value * fitWidth.value) / first.width : 1
	})
	const zoomLabel = computed(() => `${Math.round(zoom.value * 100)}%`)
	const pageCount = computed(() => pageSizes.value.length)
	const canZoomIn = computed(() => zoom.value < ZOOM_STEPS[ZOOM_STEPS.length - 1])
	const canZoomOut = computed(() => zoom.value > ZOOM_STEPS[0])

	function pageStyle(index: number) {
		const size = pageSizes.value[index]
		return { width: `${size.width * scale.value}px`, height: `${size.height * scale.value}px` }
	}

	async function open(address: string) {
		close()
		isLoading.value = true
		hasError.value = false
		try {
			loadingTask = getDocument(address)
			pdf = await loadingTask.promise
			pageSizes.value = await readPageSizes(pdf)
		} catch {
			hasError.value = true
		} finally {
			isLoading.value = false
		}
	}

	function close() {
		renderTasks.forEach((task) => task.cancel())
		renderTasks.clear()
		renderedScale.clear()
		visible.clear()
		pageElements.forEach((element) => element && intersections?.unobserve(element))
		pageElements.length = 0
		pageSizes.value = []
		zoom.value = 1
		currentPage.value = 1
		loadingTask?.destroy()
		loadingTask = null
		pdf = null
	}

	// Each page renders the first time it scrolls near view, and again after a zoom.
	function setPageElement(index: number, element: HTMLElement | null) {
		if (!element || pageElements[index] === element) return
		pageElements[index] = element
		element.dataset.pageIndex = String(index)
		intersections?.observe(element)
	}

	function onIntersect(entries: IntersectionObserverEntry[]) {
		for (const entry of entries) {
			const index = Number((entry.target as HTMLElement).dataset.pageIndex)
			if (entry.isIntersecting) {
				visible.add(index)
				renderPage(index)
			} else {
				visible.delete(index)
			}
		}
	}

	async function renderPage(index: number) {
		const canvas = pageElements[index]?.querySelector("canvas")
		const pageScale = scale.value
		if (!pdf || !canvas || renderedScale.get(index) === pageScale) return
		renderedScale.set(index, pageScale)
		renderTasks.get(index)?.cancel()

		const page = await pdf.getPage(index + 1)
		const viewport = page.getViewport({ scale: pageScale })
		// Drawn at the screen's pixel density, so text stays sharp on a retina display.
		const density = window.devicePixelRatio || 1
		canvas.width = Math.floor(viewport.width * density)
		canvas.height = Math.floor(viewport.height * density)
		const task = page.render({
			canvas,
			canvasContext: canvas.getContext("2d")!,
			viewport,
			transform: density === 1 ? undefined : [density, 0, 0, density, 0, 0],
		})
		renderTasks.set(index, task)
		try {
			await task.promise
		} catch (error) {
			if ((error as Error)?.name !== "RenderingCancelledException") renderedScale.delete(index)
		}
	}

	// A zoom keeps the reader on the same spot of the document.
	async function setZoom(next: number) {
		const element = scroller.value
		const position = element ? element.scrollTop / Math.max(element.scrollHeight, 1) : 0
		zoom.value = next
		await nextTick()
		if (element) element.scrollTop = position * element.scrollHeight
		visible.forEach(renderPage)
	}

	const zoomIn = () => setZoom(ZOOM_STEPS.find((step) => step > zoom.value) ?? zoom.value)
	const zoomOut = () => setZoom([...ZOOM_STEPS].reverse().find((step) => step < zoom.value) ?? zoom.value)
	const resetZoom = () => setZoom(1)

	function trackCurrentPage() {
		const element = scroller.value
		if (!element) return
		const middle = element.scrollTop + element.clientHeight / 2
		const index = pageElements.findIndex((page) => page && page.offsetTop + page.offsetHeight > middle)
		currentPage.value = index === -1 ? pageCount.value : index + 1
	}

	// Ctrl or Cmd with + / - / 0, or with the wheel, zooms the PDF instead of the whole page.
	function onKeydown(event: KeyboardEvent) {
		if (!pageCount.value || !(event.ctrlKey || event.metaKey)) return
		const action = { "+": zoomIn, "=": zoomIn, "-": zoomOut, "0": resetZoom }[event.key]
		if (!action) return
		event.preventDefault()
		action()
	}

	function onWheel(event: WheelEvent) {
		if (!pageCount.value || !(event.ctrlKey || event.metaKey)) return
		event.preventDefault()
		if (event.deltaY < 0) zoomIn()
		else zoomOut()
	}

	function measure() {
		const width = scroller.value?.clientWidth || 0
		fitWidth.value = Math.min(Math.max(width - (window.innerWidth < 640 ? PHONE_GUTTER : SIDE_GUTTER), 0), MAX_FIT_WIDTH)
	}

	watch(scale, () => visible.forEach(renderPage))
	watch(url, (address) => (address ? open(address) : close()), { immediate: true })

	// The scroll area exists only while a PDF is shown; the viewport root still clips to it.
	watch(scroller, (element, previous) => {
		if (previous) resizes?.unobserve(previous)
		if (element) resizes?.observe(element)
	})

	onMounted(() => {
		intersections = new IntersectionObserver(onIntersect, { rootMargin: "400px 0px" })
		pageElements.forEach((element) => element && intersections!.observe(element))
		resizes = new ResizeObserver(measure)
		if (scroller.value) resizes.observe(scroller.value)
		window.addEventListener("keydown", onKeydown)
	})

	onBeforeUnmount(() => {
		intersections?.disconnect()
		resizes?.disconnect()
		window.removeEventListener("keydown", onKeydown)
		close()
	})

	return {
		pageSizes,
		pageCount,
		currentPage,
		isLoading,
		hasError,
		zoomLabel,
		canZoomIn,
		canZoomOut,
		zoomIn,
		zoomOut,
		resetZoom,
		pageStyle,
		setPageElement,
		trackCurrentPage,
		onWheel,
	}
}

async function readPageSizes(pdf: PDFDocumentProxy): Promise<PageSize[]> {
	const pages = await Promise.all(Array.from({ length: pdf.numPages }, (_, index) => pdf.getPage(index + 1)))
	return pages.map((page) => {
		const { width, height } = page.getViewport({ scale: 1 })
		return { width, height }
	})
}
