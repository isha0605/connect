<script setup lang="ts">
// The body of a chat's file viewer: an image, a video or audio player, or the PDF itself, so a
// file opens over the chat and not in a new tab. Studio's HTML block strips <iframe>, hence a component.
import { computed, ref } from "vue"
import { ScrollArea } from "frappe-ui"
import { getPreviewKind } from "@app/utils/messageFiles"
import { usePdfViewer } from "@app/utils/pdfViewer"

const props = defineProps({
	file: { type: Object, default: null },
})

const kind = computed(() => (props.file?.attachment ? getPreviewKind(props.file) : null))
const isPdf = computed(() => {
	const file = props.file || {}
	return file.file_type === "application/pdf" || /\.pdf$/i.test(file.file_name || file.attachment || "")
})
// A PDF is drawn by pdf.js, with its own zoom, instead of the browser's PDF viewer, whose
// toolbar repeats the viewer's header and ignores the page's zoom keys.
const showsPdfViewer = computed(() => kind.value === "document" && isPdf.value)

// The same thin scrollbar as Connect's pages; the viewer scrolls its viewport element.
const scrollArea = ref<InstanceType<typeof ScrollArea> | null>(null)
const scroller = computed(() => scrollArea.value?.viewportElement ?? null)
const pdf = usePdfViewer(
	computed(() => (showsPdfViewer.value ? props.file.attachment : "")),
	scroller,
)
</script>

<template>
	<!-- Studio puts the block's layout on this root, so the media inside keeps its own size. -->
	<div class="flex items-center justify-center">
		<img
			v-if="kind === 'image'"
			:src="file.attachment"
			:alt="file.file_name || ''"
			class="block h-auto max-h-full w-auto max-w-full rounded-lg object-contain"
		/>
		<video
			v-else-if="kind === 'video'"
			:src="file.attachment"
			controls
			autoplay
			playsinline
			class="block max-h-full max-w-full rounded-lg"
		/>
		<audio v-else-if="kind === 'audio'" :src="file.attachment" controls autoplay class="w-full max-w-md" />
		<div v-else-if="showsPdfViewer" class="relative h-full w-full">
			<ScrollArea
				ref="scrollArea"
				orientation="both"
				class="h-full w-full"
				@scroll.capture.passive="pdf.trackCurrentPage"
				@wheel="pdf.onWheel"
			>
				<!-- w-max lets a zoomed page scroll sideways instead of being cut off. -->
				<div class="mx-auto flex w-max min-w-full flex-col items-center gap-4 px-2 pb-20 pt-6 sm:px-6">
					<div
						v-for="(size, index) in pdf.pageSizes.value"
						:key="index"
						:ref="(element) => pdf.setPageElement(index, element as HTMLElement | null)"
						:style="pdf.pageStyle(index)"
						class="relative shrink-0 bg-white shadow-lg"
					>
						<canvas class="absolute inset-0 h-full w-full" :aria-label="`Page ${index + 1}`" />
					</div>
				</div>
			</ScrollArea>

			<p v-if="pdf.isLoading.value" class="absolute inset-0 flex items-center justify-center text-base text-white/70">
				Opening the PDF…
			</p>
			<p
				v-else-if="pdf.hasError.value"
				role="alert"
				class="absolute inset-0 flex items-center justify-center px-6 text-center text-base text-white/70"
			>
				This PDF can't be shown here. Download it to open it.
			</p>

			<!-- Zoom and page count float over the pages, so the viewer keeps one header. -->
			<div
				v-if="pdf.pageCount.value"
				class="absolute bottom-6 left-1/2 flex -translate-x-1/2 items-center gap-1 whitespace-nowrap rounded-full bg-black/80 px-2 py-1 text-sm text-white shadow-lg"
			>
				<button
					type="button"
					class="flex size-7 items-center justify-center rounded-full hover:bg-white/15 disabled:opacity-40"
					aria-label="Zoom out"
					:disabled="!pdf.canZoomOut.value"
					@click="pdf.zoomOut"
				>
					<span class="lucide-minus size-4" aria-hidden="true" />
				</button>
				<button
					type="button"
					class="h-7 min-w-14 rounded-full px-2 tabular-nums hover:bg-white/15"
					aria-label="Fit to width"
					title="Fit to width"
					@click="pdf.resetZoom"
				>
					{{ pdf.zoomLabel.value }}
				</button>
				<button
					type="button"
					class="flex size-7 items-center justify-center rounded-full hover:bg-white/15 disabled:opacity-40"
					aria-label="Zoom in"
					:disabled="!pdf.canZoomIn.value"
					@click="pdf.zoomIn"
				>
					<span class="lucide-plus size-4" aria-hidden="true" />
				</button>
				<span class="mx-1 h-4 w-px bg-white/25" aria-hidden="true" />
				<span class="px-2 tabular-nums text-white/80" aria-live="polite">
					{{ pdf.currentPage.value }} / {{ pdf.pageCount.value }}
				</span>
			</div>
		</div>
		<iframe
			v-else-if="kind === 'document'"
			:src="file.attachment"
			:title="file.file_name || ''"
			class="block h-full w-full border-0 bg-white"
		/>
	</div>
</template>
