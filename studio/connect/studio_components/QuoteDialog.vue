<script setup>
// The partner's quote on a brief: the customer's brief as one summary row, then the price, timeline,
// an optional message and a scope file. The whole brief opens on a second view of the same dialog.
// Opened from the Requirement card and the message box; a brief already quoted opens with its quote.
// `brief` is a row as quotable_briefs gives it.
import { computed, nextTick, ref, watch } from "vue"
import { Button, Dialog, FormControl, FormLabel, Popover, ScrollArea, Tooltip, call, toast } from "frappe-ui"
import { currencySymbol, formatAmount } from "@app/utils/money"
import { useQuoteBrochure } from "@app/utils/quoteBrochure"

const props = defineProps({
	// Whether the dialog is open (v-model).
	modelValue: { type: Boolean, default: false },
	brief: { type: Object, default: null },
})
// `sent` fires once the quote is in the thread; the page reads the thread again.
const emit = defineEmits(["update:modelValue", "sent"])

const WEEK_CHOICES = [4, 8, 12, 16]
const TIMELINE_OPTIONS = [
	...WEEK_CHOICES.map((choice) => ({ value: choice, label: `${choice} weeks` })),
	{ value: "other", label: "Other" },
]
// On a phone the keyboard would cover half the dialog, so Price waits for a tap there. Read on each
// open, since the window can change width after the page loads.
const canAutofocusPrice = ref(false)
let shouldSelectPrice = false
const MAX_WEEKS = 104
// Twelve digits is far past any quote; more would lose precision as a number.
const MAX_AMOUNT_DIGITS = 12

// The price as the field shows it, grouped: "50,000".
const amountText = ref("")
// A week count from WEEK_CHOICES, or "other" with the count in otherWeeks.
const timeline = ref(null)
const otherWeeks = ref("")
const note = ref("")
const errors = ref({})
const sendError = ref("")
const sending = ref(false)
// "form", or "brief" while the whole brief is open in place of it.
const view = ref("form")
const root = ref(null)

const brochure = useQuoteBrochure({ call, toast, thread: () => props.brief?.thread })

// Blank lines split the requirement into paragraphs, which sit closer than a whole empty line.
const paragraphs = computed(() => (props.brief?.description || "").split(/\n\s*\n/).filter((text) => text.trim()))
const company = computed(() => props.brief?.company_name || "Customer")
const isUpdate = computed(() => Boolean(props.brief?.amount))
const symbol = computed(() => currencySymbol(props.brief?.currency))
const amount = computed(() => Number(amountText.value.replace(/\D/g, "")) || 0)
const weeks = computed(() => (timeline.value === "other" ? Number(otherWeeks.value) : timeline.value))
// The form as it opened; a prefilled update isn't dirty until something changes.
const formState = () =>
	JSON.stringify([amountText.value, timeline.value, otherWeeks.value, note.value.trim(), brochure.quoteBrochureUrl.value])
const openedState = ref("")
const isDirty = computed(() => formState() !== openedState.value)

const isCompanyCut = ref(false)
const isBriefAtEnd = ref(true)
// Which brief rows cut their values short, by fact label; read on hover.
const cutFacts = ref({})
// The facts, each naming its first value on the summary row and a few more in the brief; the rest
// open from "+N". Apps and budget lead, since they set the price.
const facts = computed(() => {
	const brief = props.brief || {}
	return [
		{ icon: "lucide-layout-grid", label: "Apps", values: brief.apps || [], shown: 1, briefShown: 3 },
		{ icon: "lucide-wallet", label: "Budget", values: brief.budget ? [brief.budget] : [], shown: 1, briefShown: 1 },
		{ icon: "lucide-factory", label: "Industries", values: brief.industries || [], shown: 1, briefShown: 2 },
		{ icon: "lucide-map-pin", label: "Country", values: brief.country ? [brief.country] : [], shown: 1, briefShown: 1 },
	]
		.filter((fact) => fact.values.length)
		.map((fact) => ({
			...fact,
			text: fact.values.slice(0, fact.shown).join(", "),
			rest: fact.values.slice(fact.shown),
			briefText: fact.values.slice(0, fact.briefShown).join(", "),
			briefRest: fact.values.slice(fact.briefShown),
		}))
})

// One line of facts for the summary row: each fact's first value, and for apps how many more, in words
// ("ERPNext and 4 more apps"). Industries stay in the full brief only, so the line holds what sets the price.
const factsLine = computed(() =>
	facts.value
		.filter((fact) => fact.label !== "Industries")
		.map((fact) => {
			const more = fact.rest.length
			if (!more) return fact.text
			return `${fact.text} and ${more} more ${more === 1 ? "app" : "apps"}`
		})
		.join(" · "),
)

watch(
	() => props.modelValue,
	(open) => (open ? start(props.brief) : brochure.removeQuoteBrochure()),
)


// Focus follows the view: the back button on the brief, the button that opened it on return.
async function showView(next) {
	view.value = next
	await nextTick()
	if (next === "brief") measureBriefEnd()
	const target = next === "brief" ? "[data-quote-back]" : "[data-quote-view-brief]"
	root.value?.querySelector(target)?.focus()
}

function measureBriefEnd() {
	const viewport = root.value?.querySelector("[data-brief-scroll] [data-slot=scroll-area-viewport]")
	if (!viewport) return
	isBriefAtEnd.value = viewport.scrollTop + viewport.clientHeight >= viewport.scrollHeight - 1
}

// On the brief, Escape goes back to the form instead of closing the dialog.
function onEscape(event) {
	if (view.value !== "brief") return
	// An open "+N" list takes this Escape for itself; the next one leaves the brief.
	if (root.value?.querySelector('[aria-expanded="true"]')) return
	event.stopPropagation()
	showView("form")
}

// A brief already quoted starts with its price, timeline and file.
function start(brief) {
	// A quote is a whole amount here: the field keeps only digits, so "1,000.50" would send 100050.
	amountText.value = brief?.amount ? formatAmount(Math.round(brief.amount), brief.currency) : ""
	const quoted = Number(brief?.weeks) || null
	timeline.value = !quoted ? null : WEEK_CHOICES.includes(quoted) ? quoted : "other"
	otherWeeks.value = timeline.value === "other" ? String(quoted) : ""
	note.value = ""
	errors.value = {}
	sendError.value = ""
	view.value = "form"
	shouldSelectPrice = Boolean(brief?.amount)
	canAutofocusPrice.value = window.matchMedia("(min-width: 640px)").matches
	brochure.startBrochure(brief)
	openedState.value = formState()
}

// Keeps digits only and groups them as they're typed. The caret stays after the same digit, so
// editing the middle of "50,000" doesn't throw it to the end.
async function typeAmount(value) {
	const input = document.activeElement
	const caret = input?.selectionStart ?? String(value).length
	const digitsBeforeCaret = String(value).slice(0, caret).replace(/\D/g, "").length
	const digits = String(value).replace(/\D/g, "").slice(0, MAX_AMOUNT_DIGITS)

	// Set the raw text first, so a typed letter is cleared even when the digits didn't change.
	amountText.value = value
	await nextTick()
	amountText.value = digits ? formatAmount(Number(digits), props.brief?.currency) : ""
	errors.value = { ...errors.value, amount: "" }
	await nextTick()

	if (input?.setSelectionRange && input === document.activeElement) {
		let position = 0
		for (let seen = 0; position < amountText.value.length && seen < digitsBeforeCaret; position++) {
			if (/\d/.test(amountText.value[position])) seen++
		}
		input.setSelectionRange(position, position)
	}
}

function pickTimeline(choice) {
	timeline.value = choice
	errors.value = { ...errors.value, weeks: "" }
}

// The picked option takes Tab; with none picked, the first does.
function isTimelineTabStop(index) {
	const picked = TIMELINE_OPTIONS.findIndex((option) => option.value === timeline.value)
	return index === (picked === -1 ? 0 : picked)
}

async function moveTimeline(event, index) {
	const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key]
	if (!step) return
	event.preventDefault()
	const next = (index + step + TIMELINE_OPTIONS.length) % TIMELINE_OPTIONS.length
	pickTimeline(TIMELINE_OPTIONS[next].value)
	await nextTick()
	root.value?.querySelectorAll("[role=radio]")[next]?.focus()
}

// An update opens with its price; the first focus selects it so typing replaces it.
function selectPriceOnce(event) {
	if (!shouldSelectPrice) return
	shouldSelectPrice = false
	event.target.select?.()
}

function check() {
	const found = {}
	if (!(amount.value > 0)) found.amount = "Enter your price"
	if (!timeline.value) found.weeks = "Pick a timeline"
	else if (timeline.value === "other" && !otherWeeks.value) found.weeks = "Enter the weeks"
	else if (!Number.isInteger(weeks.value) || weeks.value < 1 || weeks.value > MAX_WEEKS) {
		found.weeks = `Enter 1 to ${MAX_WEEKS} weeks`
	}
	errors.value = found
	return !Object.keys(found).length
}

// A failed send takes focus to the first field it flags, in the form's order.
async function focusFirstError() {
	await nextTick()
	const target = errors.value.amount
		? "input[inputmode=numeric]"
		: timeline.value === "other"
			? "input[aria-label=Weeks]"
			: "[role=radio][tabindex='0']"
	root.value?.querySelector(target)?.focus()
}

async function send() {
	if (sending.value || brochure.isQuoteBrochureUploading.value) return
	if (!check()) return focusFirstError()
	sending.value = true
	sendError.value = ""
	try {
		await call("connect.api.projects.send_quote", {
			quote: props.brief.name,
			amount: amount.value,
			weeks: weeks.value,
			note: note.value.trim(),
			brochure: brochure.quoteBrochureUrl.value || undefined,
		})
		brochure.brochureSent()
		emit("update:modelValue", false)
		emit("sent")
	} catch (error) {
		sendError.value = error?.messages?.[0] || "Couldn't send the quote. Try again."
	} finally {
		sending.value = false
	}
}
</script>

<template>
	<!-- Typed input blocks closing by an outside click or Escape; × still closes. In the brief,
	     Escape goes back to the form. -->
	<Dialog
		:open="modelValue"
		size="md"
		bare
		:dismissible="!isDirty"
		@update:open="(open) => emit('update:modelValue', open)"
	>
		<!-- One column: the brief's summary row, then the form. A fixed height keeps the header and Send quote
		     still; an error scrolls the middle, and the whole brief opens in the same frame. -->
		<div ref="root" class="flex h-[min(38rem,calc(100dvh-4rem))] flex-col" @keydown.esc="onEscape">
			<div
				class="flex shrink-0 items-center justify-between gap-2 px-4 pt-5 sm:px-6"
			>
				<div class="flex min-w-0 items-center gap-1.5">
					<Button
						v-if="view === 'brief'"
						data-quote-back
						class="-ml-1.5"
						variant="ghost"
						icon="lucide-arrow-left"
						aria-label="Back to the quote"
						@click="showView('form')"
					/>
					<Dialog.Title as-child>
						<h2 class="truncate text-lg font-semibold text-ink-gray-8">
							{{ view === "brief" ? "Brief" : isUpdate ? "Update quote" : "Send a quote" }}
						</h2>
					</Dialog.Title>
				</div>
				<Dialog.Description as-child>
					<p class="sr-only">
						{{ view === "brief" ? `${company}'s brief in full` : `Your price and timeline for ${company}` }}
					</p>
				</Dialog.Description>
				<Button
					v-if="view === 'form'"
					variant="ghost"
					icon="lucide-x"
					aria-label="Close"
					@click="emit('update:modelValue', false)"
				/>
			</div>

			<!-- The whole brief: the facts, then the requirement. -->
			<!-- A fade at the bottom says there's more, until the end is in view. -->
			<div
				v-if="view === 'brief'"
				data-brief-scroll
				class="relative flex min-h-0 flex-1 flex-col"
				@scroll.capture="measureBriefEnd"
			>
				<ScrollArea class="min-h-0 flex-1" viewport-class="px-4 pb-5 pt-6 sm:px-6">
					<div class="flex flex-col gap-5">
						<!-- No labels: the icon names each fact. One line per fact, so the list stays apart from the
						     text below; "+N" lists the values not shown. -->
						<dl v-if="facts.length" class="flex flex-col gap-1.5">
							<div v-for="fact in facts" :key="fact.label" class="flex h-6 min-w-0 items-center gap-2.5">
								<dt class="flex shrink-0">
									<Tooltip :text="fact.label">
										<span :class="fact.icon" class="size-4 text-ink-gray-5" aria-hidden="true" />
									</Tooltip>
									<span class="sr-only">{{ fact.label }}</span>
								</dt>
								<dd class="flex min-w-0 items-center gap-1 text-base">
									<!-- Values too long for the line show in full on hover. -->
									<Tooltip :text="cutFacts[fact.label] ? fact.briefText : ''">
										<span
											class="truncate text-ink-gray-8"
											@mouseenter="cutFacts[fact.label] = $event.target.scrollWidth > $event.target.clientWidth"
										>
											{{ fact.briefText }}
										</span>
									</Tooltip>
									<Popover v-if="fact.briefRest.length">
										<template #trigger>
											<button
												type="button"
												class="shrink-0 rounded text-ink-gray-6 hover:text-ink-gray-8"
												:aria-label="`${fact.briefRest.length} more ${fact.label.toLowerCase()}`"
											>
												+{{ fact.briefRest.length }}
											</button>
										</template>
										<template #default>
											<ul class="flex flex-col py-1">
												<li v-for="value in fact.briefRest" :key="value" class="px-3 py-1.5 text-base text-ink-gray-7">
													{{ value }}
												</li>
											</ul>
										</template>
									</Popover>
								</dd>
							</div>
						</dl>
						<div
							v-if="paragraphs.length"
							class="space-y-2 text-p-sm text-ink-gray-7"
							:class="facts.length && 'border-t border-outline-gray-1 pt-5'"
						>
							<p v-for="(paragraph, index) in paragraphs" :key="index" class="whitespace-pre-line">{{ paragraph }}</p>
						</div>
					</div>
				</ScrollArea>
				<div
					v-show="!isBriefAtEnd"
					class="pointer-events-none absolute inset-x-0 bottom-0 h-12 bg-gradient-to-t from-surface-elevation-1"
					aria-hidden="true"
				/>
			</div>

			<!-- v-show keeps the form's scroll position while the brief is open. -->
			<ScrollArea v-show="view === 'form'" class="min-h-0 flex-1" viewport-class="px-4 pb-4 pt-6 sm:px-6">
				<!-- A wrapper of its own: ScrollArea puts one more element between its viewport and these. -->
				<div class="flex flex-col gap-4">
					<!-- The brief as one row: who it is and the facts that set the price. The whole row opens the
					     brief on a second view of the dialog, so the form keeps the attention. -->
					<button
						type="button"
						data-quote-view-brief
						class="mb-1 flex min-w-0 items-center justify-between gap-3 rounded-4 bg-surface-gray-2 p-4 text-left transition-colors hover:bg-surface-gray-3"
						:aria-label="`View ${company}'s brief`"
						@click="showView('brief')"
					>
						<span class="flex min-w-0 flex-col gap-0.5">
							<!-- Empty text shows no tooltip; `disabled` would remount the trigger and lose the first hover. -->
							<Tooltip :text="isCompanyCut ? company : ''">
								<span
									class="truncate text-base font-medium text-ink-gray-8"
									@mouseenter="isCompanyCut = $event.target.scrollWidth > $event.target.clientWidth"
								>
									{{ company }}
								</span>
							</Tooltip>
							<span v-if="factsLine" class="truncate text-sm text-ink-gray-6">{{ factsLine }}</span>
						</span>
						<span class="lucide-chevron-right size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
					</button>

					<!-- frappe-ui's Dialog focuses the first field inside an [autofocus] element on open. -->
					<div :autofocus="canAutofocusPrice" @focusin="selectPriceOnce">
						<FormControl
							:model-value="amountText"
							type="text"
							inputmode="numeric"
							autocomplete="off"
							label="Price"
							required
							:error="errors.amount"
							@update:model-value="typeAmount"
						>
							<template #prefix>
								<span class="text-base text-ink-gray-5">{{ symbol }}</span>
							</template>
						</FormControl>
					</div>

					<div class="flex flex-col gap-1.5">
						<FormLabel label="Timeline" required />
						<!-- A radio group: one tab stop, arrows move the pick. Custom chips at frappe-ui's button
						     size: frappe-ui's pressed look is too faint in light, and its outline fill darkens in dark. -->
						<div class="flex flex-wrap gap-2" role="radiogroup" aria-label="Timeline" aria-required="true">
							<button
								v-for="(option, index) in TIMELINE_OPTIONS"
								:key="option.value"
								type="button"
								role="radio"
								class="h-7 shrink-0 rounded-4 border px-2 text-base leading-tighter transition-colors"
								:class="
									timeline === option.value
										? 'border-outline-gray-4 bg-surface-gray-2 text-ink-gray-8'
										: 'border-outline-gray-2 bg-transparent text-ink-gray-7 hover:border-outline-gray-3'
								"
								:aria-checked="timeline === option.value"
								:tabindex="isTimelineTabStop(index) ? 0 : -1"
								@click="pickTimeline(option.value)"
								@keydown="moveTimeline($event, index)"
							>
								{{ option.label }}
							</button>
						</div>
						<FormControl
							v-if="timeline === 'other'"
							v-model="otherWeeks"
							class="mt-1"
							type="number"
							placeholder="Weeks"
							aria-label="Weeks"
							:error="errors.weeks"
							@update:model-value="errors = { ...errors, weeks: '' }"
						/>
						<!-- The same red as a field's own error ("Enter your price"); frappe-ui's ErrorMessage uses another. -->
						<p v-if="errors.weeks && timeline !== 'other'" role="alert" class="whitespace-pre-line text-p-sm text-ink-red-5">
							{{ errors.weeks }}
						</p>
					</div>

					<!-- Optional, so no asterisk. Shown open: a line on the price is what makes a quote read well. -->
					<FormControl
						v-model="note"
						class="connect-quote-note"
						type="textarea"
						label="Message"
						placeholder="Anything the customer should know"
						:rows="3"
					/>

					<!-- The same card the thread shows for a file. -->
					<div
						v-if="brochure.hasQuoteBrochure.value"
						class="flex min-w-0 items-center gap-2.5 rounded-4 border border-outline-gray-2 bg-surface-gray-1 px-2.5 py-2"
					>
						<span class="flex size-8 shrink-0 items-center justify-center rounded-3 bg-surface-gray-2">
							<span class="lucide-file-text size-4 text-ink-gray-6" aria-hidden="true" />
						</span>
						<span class="flex min-w-0 flex-1 flex-col">
							<span class="truncate text-sm font-medium text-ink-gray-7">{{ brochure.quoteBrochureName.value }}</span>
							<span class="text-xs text-ink-gray-5">{{ brochure.quoteBrochureSize.value }}</span>
						</span>
						<Button
							variant="ghost"
							icon="lucide-x"
							aria-label="Remove the file"
							tooltip="Remove the file"
							@click="brochure.removeQuoteBrochure"
						/>
					</div>

					<Button
						v-if="!brochure.hasQuoteBrochure.value"
						class="self-start"
						label="Attach scope"
						icon-left="lucide-paperclip"
						@click="brochure.pickQuoteBrochure"
					/>
				</div>
			</ScrollArea>

			<div v-show="view === 'form'" class="flex shrink-0 flex-col gap-2 px-4 pb-7 pt-4 sm:px-6">
				<p v-if="sendError" role="alert" class="whitespace-pre-line text-p-sm text-ink-red-5">{{ sendError }}</p>
				<Button
					class="w-full"
					variant="solid"
					:label="isUpdate ? 'Update quote' : 'Send quote'"
					:loading="sending"
					:disabled="brochure.isQuoteBrochureUploading.value"
					@click="send"
				/>
			</div>
		</div>
	</Dialog>
</template>

<!-- Not scoped: frappe-ui's Textarea puts the class on the wrapper it renders. Three lines to
     start, growing to about eight, then it scrolls. -->
<style>
.connect-quote-note textarea {
	field-sizing: content;
	min-height: calc(3lh + 0.75rem);
	max-height: calc(8lh + 0.75rem);
	resize: none;
}
</style>
