<script setup>
// "Your requirements" on a sent project: what partners got, read back, and Edit to change it.
// Editing happens in place (Pragati's BriefDetailsDialog); Send goes to every partner who has
// the requirements, and a quote made before then waits for its partner to confirm or redo it.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue"
import { Alert, Button, Dialog, ErrorMessage, FormControl, MultiSelect, ScrollArea, call, dialog, toast } from "frappe-ui"
import {
	EMPLOYEE_OPTIONS,
	OPERATION_OPTIONS,
	SYSTEM_OPTIONS,
} from "@app/utils/recommendation"
import {
	MISSING_ANSWERS,
	OTHER_SYSTEM,
	TIMELINES,
	missingAnswers,
	usesOtherSystems,
} from "@app/utils/projectDialog"
import AppsSelect from "./AppsSelect.vue"
import BudgetSelect from "./BudgetSelect.vue"

const props = defineProps({
	// Whether the dialog is open (v-model).
	modelValue: { type: Boolean, default: false },
	// The project, as get_project returns it: the latest version, which its owner can edit.
	project: { type: Object, default: null },
	// Or a Requirement card from a chat: the version that message carried, to read only.
	card: { type: Object, default: null },
	// A partner reads someone else's requirements, so it isn't "Your requirements" there.
	title: { type: String, default: "Your requirements" },
})
const emit = defineEmits(["update:modelValue", "updated"])

// The company's country, size and industries change in Settings, not here.
const COMPANY_FIELDS = ["country", "company_size", "industries"]
const EDITED = Object.keys(MISSING_ANSWERS).filter((field) => !COMPANY_FIELDS.includes(field))

const editing = ref(false)
const form = ref({})
let initial = ""
const tried = ref(false)
const sending = ref(false)
const sendError = ref("")
const descriptionField = ref(null)
const scroller = ref(null)
// The reading view's height, which editing keeps: the form scrolls inside the same dialog.
let readingHeight = 0
// Rounding at display scaling, and the line gap under the inline dialog, take a few pixels.
const SAFETY_GAP = 16

// A draft has gone to nobody, so its edits only save; once shared they go to every partner who has it.
const isDraft = computed(() => props.project?.status === "Draft")
const canEdit = computed(() => !props.card && ["Draft", "Shared"].includes(props.project?.status))
const lockNote = computed(() => {
	if (props.card) return ""
	const partner = props.project?.hired?.company_name || "your partner"
	if (props.project?.status === "Hiring") return `Waiting on ${partner} to answer your hire request`
	if (["Hired", "Completed"].includes(props.project?.status)) return `Hired. Changes go through ${partner} now`
	return ""
})
const editActions = computed(() =>
	canEdit.value ? [{ label: "Edit", iconLeft: "lucide-pencil", onClick: startEditing }] : [],
)
// Compared the way the server compares versions: list order and outer spaces don't count.
const dirty = computed(() => editing.value && comparable(form.value) !== initial)
const sendLabel = computed(() => (isDraft.value ? "Save" : "Save and send requirements"))
const errors = computed(() => (tried.value ? missingAnswers(form.value, EDITED) : {}))

// The rows come from the server (brief.requirement_rows), the same for the project and each
// card. A card sent before the rows were kept falls back to the fields it carried. Cards sent
// before partner tier and city were dropped still carry a "Looking for" row, hidden here.
const rows = computed(() => {
	if (!props.card) return props.project?.requirement_rows || []
	if (props.card.rows) return props.card.rows.filter((row) => row.label !== "Looking for")
	const c = props.card
	// "Spreadsheets…. Wants to solve: payroll…" (or "Wants fixed:") holds both Today and To fix.
	const [today, toFix = ""] = String(c.current_situation || "").split(/\.\s*Wants (?:to solve|fixed):\s*/)
	const size = labelIn(EMPLOYEE_OPTIONS, c.company_size) || c.company_size
	return [
		{ label: "Budget", text: c.budget },
		{ label: "Apps", text: andList(Array.isArray(c.apps) ? c.apps : []) },
		{ label: "Today", text: today },
		{ label: "To fix", text: toFix ? toFix.charAt(0).toUpperCase() + toFix.slice(1) : "" },
		{ label: "Company", text: [c.industry, size && `${size} employees`].filter(Boolean).join(" · ") },
	].filter((row) => row.text)
})
// The server sends an icon with each row once requirement_rows gives the new order and sentences
// (issue 3); until then, rows without icons keep the label column.
const hasIcons = computed(() => rows.value.length > 0 && rows.value.every((row) => row.icon))

// An updated card's old value for a row it changed, struck through above the new one. A row the
// update added has no old value to show.
function changedFrom(row) {
	const before = props.card?.previous_rows?.[row.label]
	return before && before !== row.text ? before : ""
}

// Logos come from App, not the stored rows, so a card sent before a logo changed shows the new one.
const appLogos = ref({})
const appNames = computed(() => (props.card ? props.card.apps : props.project?.apps) || [])
const description = computed(() => (props.card ? props.card.description : props.project?.description) || "")


// Back to reading each time it opens.
watch(
	() => props.modelValue,
	(open) => {
		if (open) editing.value = false
		if (open) scheduleFit()
	},
)
watch(editing, scheduleFit)
onMounted(() => {
	window.addEventListener("resize", fitHeight)
	loadAppLogos()
})
onBeforeUnmount(() => window.removeEventListener("resize", fitHeight))
watch(() => form.value.description, () => nextTick(fitDescription))

function startEditing() {
	readingHeight = scrollViewport()?.offsetHeight || 0
	const current = props.project || {}
	form.value = {
		budget: current.budget || "",
		timeline: current.timeline || "",
		apps: [...(current.apps || [])],
		operations: current.operations || "",
		systems: [...(current.systems || [])],
		other_system: current.other_system || "",
		description: current.description || "",
	}
	initial = comparable(form.value)
	tried.value = false
	sendError.value = ""
	editing.value = true
	nextTick(fitDescription)
}

function loadAppLogos() {
	call("connect.api.partner.list_partner_filter_options")
		.then((found) => (appLogos.value = found?.app_logos || {}))
		.catch(() => {})
}

function payload() {
	const answers = { ...form.value }
	if (!usesOtherSystems(answers.operations)) answers.systems = []
	return JSON.stringify({ ...answers, description: answers.description.trim() })
}

function send() {
	if (sending.value) return
	tried.value = true
	if (Object.keys(errors.value).length) return
	sending.value = true
	sendError.value = ""
	call("connect.api.projects.update_requirements", { name: props.project.name, answers: payload() })
		.then((project) => {
			emit("updated", project)
			editing.value = false
			const sent = project.update_sent_to || 0
			if (project.status === "Draft") toast.success("Saved")
			else if (sent) toast.success(`Sent to ${sent} ${sent === 1 ? "partner" : "partners"}`)
			else toast.info("Nothing changed, so nothing was sent")
		})
		.catch((error) => {
			sendError.value = error?.messages?.[0] || "Couldn't send your requirements. Try again."
		})
		.finally(() => {
			sending.value = false
		})
}

// Cancel, × or Esc with unsaved changes ask first; Cancel goes back to reading.
function leaveEditing(then) {
	if (!dirty.value) return then()
	dialog.confirm({
		title: "Discard changes?",
		message: "Your edits to the requirements won't be sent.",
		confirmLabel: "Discard",
		theme: "red",
		onConfirm: ({ close }) => {
			close()
			then()
		},
	})
}

function cancel() {
	leaveEditing(() => (editing.value = false))
}

function onOpen(open) {
	if (open) return
	leaveEditing(() => emit("update:modelValue", false))
}

// The body scrolls inside the dialog, never the page: it gets the window's height less the
// dialog's own title, buttons and margins, measured, since fonts and zoom change them.
// After the dialog is on the page: it opens with a transition.
function scheduleFit() {
	nextTick(() => requestAnimationFrame(fitHeight))
}

function scrollViewport() {
	return scroller.value?.$el?.querySelector?.("[data-slot=scroll-area-viewport]")
}

function fitHeight() {
	const viewport = scrollViewport()
	const content = viewport?.closest(".dialog-content")
	const overlay = content?.closest(".dialog-scroll-container")
	if (!overlay) return
	const style = getComputedStyle(content)
	// The dialog's own margins, and the padding of the frappe-ui wrapper that centres it.
	const wrapper = getComputedStyle(content.parentElement)
	const margins =
		parseFloat(style.marginTop) +
		parseFloat(style.marginBottom) +
		parseFloat(wrapper.paddingTop) +
		parseFloat(wrapper.paddingBottom)
	const chrome = content.offsetHeight - viewport.offsetHeight
	// The overlay's own height, not the window's: the same units as the dialog at any zoom.
	const room = overlay.clientHeight - chrome - margins - SAFETY_GAP
	const height = editing.value && readingHeight ? Math.min(room, readingHeight) : room
	viewport.style.maxHeight = `${Math.max(height, 160)}px`
}

// The description grows with its text, so the dialog keeps a single scroll.
function fitDescription() {
	const area = descriptionField.value?.$el?.querySelector?.("textarea")
	if (!area) return
	area.style.overflow = "hidden"
	area.style.resize = "none"
	area.style.height = "auto"
	area.style.height = `${area.scrollHeight}px`
}

function comparable(values) {
	const entries = Object.entries(values).map(([key, value]) => [
		key,
		Array.isArray(value) ? [...value].sort() : String(value ?? "").trim(),
	])
	return JSON.stringify(Object.fromEntries(entries))
}

function labelIn(options, value) {
	return options.find((o) => o.value === value)?.label || ""
}

function andList(values) {
	if (values.length <= 1) return values.join("")
	return `${values.slice(0, -1).join(", ")} and ${values[values.length - 1]}`
}
</script>

<template>
	<Dialog
		:open="modelValue"
		:title="title"
		size="md"
		:actions="!editing && !lockNote ? editActions : []"
		@update:open="onOpen"
	>
		<template #default>
			<!-- frappe-ui's ScrollArea: a thin scrollbar, shown while scrolling, in place of the browser's. -->
			<ScrollArea v-if="project || card" ref="scroller" class="-mr-4 sm:-mr-6" viewport-class="pr-4 sm:pr-6">
				<div v-if="editing" class="space-y-6">
					<Alert v-if="!isDraft" theme="blue" title="Partners who quoted will confirm or re-quote" />
					<form novalidate class="space-y-4" @submit.prevent="send">
						<BudgetSelect v-model="form.budget" />
						<FormControl
							v-model="form.timeline"
							type="select"
							label="When do you need it live?"
							placeholder="Select"
							:options="TIMELINES"
						/>
						<AppsSelect v-model="form.apps" required :error="errors.apps" />
						<FormControl
							v-model="form.operations"
							type="select"
							label="How you handle this today"
							placeholder="Select one"
							:options="OPERATION_OPTIONS"
						/>
						<MultiSelect
							v-if="usesOtherSystems(form.operations)"
							v-model="form.systems"
							label="Which systems do you use?"
							:options="SYSTEM_OPTIONS"
							placeholder="Select"
						/>
						<FormControl
							v-if="usesOtherSystems(form.operations) && form.systems.includes(OTHER_SYSTEM)"
							v-model="form.other_system"
							type="text"
							label="What else do you use?"
							placeholder="e.g. a custom system built in-house"
						/>
						<FormControl
							ref="descriptionField"
							v-model="form.description"
							type="textarea"
							label="What problem do you want to solve?"
							:rows="4"
							required
							:error="errors.description"
						/>
						<ErrorMessage v-if="sendError" :message="sendError" />
					</form>
				</div>

				<!-- Rows with icons: each requirement as a line after its icon, then the description
				     under a rule. The label is kept for screen readers. -->
				<div v-else-if="hasIcons" class="flex flex-col gap-4">
					<dl class="flex flex-col gap-3 text-base">
						<div v-for="row in rows" :key="row.label" class="flex items-start gap-2.5">
							<dt class="flex h-5 shrink-0 items-center">
								<span :class="row.icon" class="size-4 text-ink-gray-5" aria-hidden="true" />
								<span class="sr-only">{{ row.label }}</span>
							</dt>
							<dd class="flex min-w-0 flex-col gap-1 leading-5">
								<s v-if="changedFrom(row)" class="whitespace-pre-line break-words text-ink-gray-5">{{ changedFrom(row) }}</s>
								<span v-if="row.label === 'Apps' && appNames.length" class="flex flex-wrap gap-x-4 gap-y-2 text-ink-gray-8">
									<span v-for="app in appNames" :key="app" class="inline-flex items-center gap-1.5">
										<img v-if="appLogos[app]" :src="appLogos[app]" alt="" class="size-4 shrink-0 rounded-sm" />
										{{ app }}
									</span>
								</span>
								<span v-else class="whitespace-pre-line break-words text-ink-gray-8">{{ row.text }}</span>
							</dd>
						</div>
					</dl>
					<section v-if="description" class="flex flex-col gap-2 border-t border-outline-gray-1 pt-4">
						<h4 class="text-base font-medium text-ink-gray-8">Description</h4>
						<p class="whitespace-pre-line break-words text-p-base text-ink-gray-7">{{ description }}</p>
					</section>
				</div>

				<div v-else class="flex flex-col gap-6">
					<dl class="grid grid-cols-[7rem_minmax(0,1fr)] gap-x-3 gap-y-4 text-base">
						<template v-for="row in rows" :key="row.label">
							<dt class="text-ink-gray-6">{{ row.label }}</dt>
							<dd class="flex min-w-0 flex-col gap-1">
								<s v-if="changedFrom(row)" class="whitespace-pre-line break-words text-ink-gray-5">{{ changedFrom(row) }}</s>
								<span v-if="row.label === 'Apps' && appNames.length" class="flex flex-wrap gap-x-4 gap-y-2 text-ink-gray-8">
									<span v-for="app in appNames" :key="app" class="inline-flex items-center gap-1.5">
										<img v-if="appLogos[app]" :src="appLogos[app]" alt="" class="size-4 shrink-0 rounded-sm" />
										{{ app }}
									</span>
								</span>
								<span v-else class="whitespace-pre-line break-words text-ink-gray-8">{{ row.text }}</span>
							</dd>
						</template>
					</dl>
					<section v-if="description" class="flex flex-col gap-2">
						<h4 class="text-base font-medium text-ink-gray-8">Description</h4>
						<p class="whitespace-pre-line break-words text-p-base leading-relaxed text-ink-gray-6">{{ description }}</p>
					</section>
				</div>
			</ScrollArea>
		</template>

		<template v-if="lockNote" #actions>
			<p class="text-p-sm text-ink-gray-6">{{ lockNote }}</p>
		</template>
		<template v-else-if="editing" #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="cancel" />
				<Button variant="solid" :label="sendLabel" :disabled="!dirty" :loading="sending" @click="send" />
			</div>
		</template>
	</Dialog>
</template>
