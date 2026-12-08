<script setup>
// Contact on a partner, for a customer who already has projects: one of them goes to the
// partner as their brief (Pragati's ContactPartnerDialog). A project with every answer shows
// what it says, as the partner reads it, and is sent from here; one missing any opens the
// project questions, filled in, to answer the rest and send. The picker shows only when there
// is a choice. With no project yet, the page opens the project questions instead
// (partnerConnect.ts).
import { computed, getCurrentInstance, ref, watch } from "vue"
import { Dialog, ErrorMessage, LoadingIndicator, ScrollArea, Select, call } from "frappe-ui"
import { missingAnswers } from "@app/utils/projectDialog"
import ProjectQuestionsDialog from "./ProjectQuestionsDialog.vue"

const props = defineProps({
	// Whether the dialog is open (v-model).
	modelValue: { type: Boolean, default: false },
	// { name, company_name }
	partner: { type: Object, default: null },
	// The customer's projects that can be sent, newest first: list_projects rows.
	projects: { type: Array, default: () => [] },
})
const emit = defineEmits(["update:modelValue"])

const router = getCurrentInstance()?.appContext.config.globalProperties.$router
const MESSAGES_ROUTE = "/messaging"
const PROJECT_ROUTE = "/custom-implementation"
// Each requirement row's gray icon, in the project header's order.
const ROW_ICONS = {
	Apps: "lucide-layout-grid",
	Budget: "lucide-wallet",
	Timeline: "lucide-calendar",
	Today: "lucide-wrench",
	"To fix": "lucide-target",
	Company: "lucide-building-2",
}

const picked = ref(null)
// The picked project with every answer (get_project), to check and to fill the questions from.
const project = ref(null)
const loading = ref(false)
const sending = ref(false)
const sendError = ref("")
const answering = ref(false)
const answeringProject = ref(null)

const partnerName = computed(() => props.partner?.company_name || props.partner?.name || "")
// A select holding a single option can't do anything, so one project is just sent.
const isPicking = computed(() => props.projects.length > 1)
const projectOptions = computed(() => props.projects.map((p) => ({ label: p.project_title, value: p.project })))
const isComplete = computed(() => !!project.value && !Object.keys(missingAnswers(project.value)).length)
const rows = computed(() =>
	(project.value?.requirement_rows || []).map((row) => ({ ...row, icon: ROW_ICONS[row.label] || "lucide-dot" })),
)
const actions = computed(() => {
	if (!project.value) return []
	if (!isComplete.value) {
		return [{ label: "Answer the rest", variant: "solid", iconLeft: "lucide-pencil", onClick: answerTheRest }]
	}
	return [
		{ label: "Edit", variant: "subtle", onClick: editProject },
		{
			label: "Send requirements",
			variant: "solid",
			iconLeft: "lucide-message-square",
			loading: sending.value,
			onClick: send,
		},
	]
})

// Reset on open, not on close, so the answers don't vanish while the dialog fades out.
watch(
	() => props.modelValue,
	(open) => {
		if (!open) return
		sendError.value = ""
		picked.value = props.projects[0]?.project || null
		loadProject()
	},
	{ immediate: true },
)
watch(picked, () => loadProject())

function loadProject() {
	project.value = null
	if (!picked.value) return
	loading.value = true
	call("connect.api.projects.get_project", { name: picked.value })
		.then((data) => (project.value = data))
		.catch(() => (sendError.value = "Couldn't load this project. Try again."))
		.finally(() => (loading.value = false))
}

function close() {
	emit("update:modelValue", false)
}

function answerTheRest() {
	answeringProject.value = project.value
	close()
	answering.value = true
}

function editProject() {
	close()
	router?.push({ path: PROJECT_ROUTE, query: { project: picked.value } })
}

function send() {
	if (!props.partner || !isComplete.value || sending.value) return
	sending.value = true
	sendError.value = ""
	call("connect.api.projects.start_project_with_partner", { partner: props.partner.name, project: picked.value })
		.then((result) => {
			close()
			// Already sent to them: `message` is their Requirement card, which Messaging scrolls to.
			const query = result.message ? { thread: result.thread, message: result.message } : { thread: result.thread }
			router?.push({ path: MESSAGES_ROUTE, query })
		})
		.catch((error) => {
			sendError.value = error?.messages?.[0] || "Couldn't send your requirements. Try again."
		})
		.finally(() => {
			sending.value = false
		})
}
</script>

<template>
	<Dialog
		:open="modelValue"
		size="md"
		:title="partner ? `Contact ${partnerName}` : ''"
		:actions="actions"
		@update:open="!$event && close()"
	>
		<template v-if="partner && picked" #default>
			<!-- The body scrolls, never the dialog: the title and Send stay put. -->
			<ScrollArea class="-my-1 -ml-1 -mr-4 sm:-mr-6" viewport-class="max-h-[60vh] py-1 pl-1 pr-4 sm:pr-6">
				<form novalidate @submit.prevent="isComplete ? send() : answerTheRest()">
					<Select v-if="isPicking" v-model="picked" class="mb-6" label="Project" :options="projectOptions" />

					<div v-if="loading" class="flex justify-center py-6"><LoadingIndicator class="size-4 text-ink-gray-5" /></div>

					<!-- What the partner reads: label-and-value rows, then the description under a rule. -->
					<div v-else-if="isComplete" class="flex flex-col gap-6">
						<dl class="grid grid-cols-[8rem_minmax(0,1fr)] gap-x-3 gap-y-1 text-base">
							<template v-for="row in rows" :key="row.label">
								<dt class="flex min-h-7 items-center gap-2 self-start text-ink-gray-6">
									<span :class="row.icon" class="size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />{{ row.label }}
								</dt>
								<dd class="flex min-h-7 items-center whitespace-pre-line py-1 text-ink-gray-8">
									<span>{{ row.text }}</span>
								</dd>
							</template>
						</dl>
						<p
							v-if="project.description"
							class="whitespace-pre-line border-t border-outline-gray-1 pt-5 text-p-base leading-relaxed text-ink-gray-7"
						>{{ project.description }}</p>
					</div>

					<p v-else-if="project" class="text-p-base text-ink-gray-7">
						This project is missing a few answers partners need to quote. Answer them, then it goes to {{ partnerName }}.
					</p>

					<ErrorMessage v-if="sendError" class="mt-4" :message="sendError" />
				</form>
			</ScrollArea>
		</template>
	</Dialog>

	<ProjectQuestionsDialog v-model="answering" :partner="partner" :project="answeringProject" />
</template>
