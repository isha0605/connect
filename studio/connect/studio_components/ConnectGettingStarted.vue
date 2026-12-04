<script>
import { ref } from "vue"

// Every page mounts its own sidebar, so the steps live here, once per tab: the next page shows the
// last steps at once and reloads them quietly.
const steps = ref([])
</script>

<script setup>
// Getting started, above the account menu: an approved partner's steps to finish setting up, for its
// Owner and Admins, from connect.partner.getting_started. The server decides which are done, so a step
// ticks once the partner does it anywhere. Gone once every step is done or skipped.
import { computed, getCurrentInstance, inject, onBeforeUnmount, onMounted, ref, watch } from "vue"
import { Button, Dialog, call, sidebarCollapsedKey, toast } from "frappe-ui"

const API = "connect.api.partner"

const props = defineProps({
	// connect.api.account.get_my_context
	context: { type: Object, default: null },
})

const router = getCurrentInstance()?.appContext.config.globalProperties.$router
const isCollapsed = inject(sidebarCollapsedKey, computed(() => false))

const open = ref(false)
const busyStep = ref("")
const isShowingTour = ref(false)

// The steps belong to whoever sets the partner up: its Owner and Admins, once approved.
const isApprovedPartner = computed(() => !!(props.context?.partner?.is_approved && props.context.partner.is_admin))
const required = computed(() => steps.value.filter((step) => step.is_required))
const optional = computed(() => steps.value.filter((step) => !step.is_required))
const requiredDone = computed(() => required.value.filter((step) => step.is_done).length)
const progress = computed(() => (required.value.length ? (requiredDone.value / required.value.length) * 100 : 100))
const summary = computed(() => `${requiredDone.value} of ${required.value.length} required steps done`)

const ICONS = {
	company_details: "lucide-building-2",
	public_profile: "lucide-id-card",
	frappe_cloud: "lucide-cloud",
	team: "lucide-users",
	crm: "lucide-link",
	review_request: "lucide-star",
	tour: "lucide-compass",
}

const openSettings = (tab) => window.dispatchEvent(new CustomEvent("connect:open-settings", { detail: { tab } }))

// What each step's button does. The server owns which steps a person sees; this only knows where to go.
const ACTIONS = {
	company_details: () => router?.push("/partner-listing"),
	public_profile: () => router?.push("/partner-listing"),
	frappe_cloud: connectFrappeCloud,
	team: () => openSettings("users"),
	crm: () => openSettings("crm"),
	review_request: () => router?.push("/customers?view=past"),
	tour: () => (isShowingTour.value = true),
}

// The tour names the partner pages in the sidebar's order. Only an Owner or Admin sees the steps,
// and they see every one of these pages.
const TOUR = [
	{ label: "Leads", route: "/leads", icon: "lucide-users", text: "New enquiries from customers. Reply and send quotes here." },
	{ label: "Customers", route: "/customers", icon: "lucide-building-2", text: "The customers you work with, and past projects to ask for reviews." },
	{ label: "Partnership", route: "/partner-overview", icon: "lucide-handshake", text: "Your tier, certificates and certified consultants." },
	{ label: "Audits", route: "/partner-audits", icon: "lucide-clipboard-check", text: "Frappe's partner audits and anything left to fix." },
	{ label: "Public profile", route: "/partner-listing", icon: "lucide-store", text: "What customers see about you in the partner directory." },
	{ label: "Invoices", route: "/partner-invoicing", icon: "lucide-receipt", text: "Your Frappe Cloud invoices and revenue." },
	{ label: "Resources", route: "/resources", icon: "lucide-book-open", text: "Guides, decks and logos from Frappe for partners." },
]

function load() {
	if (!isApprovedPartner.value) {
		steps.value = []
		return
	}
	call(`${API}.get_my_getting_started`)
		.then((result) => (steps.value = result || []))
		// The list helps; it never blocks a page. Keep the last steps shown.
		.catch(() => {})
}

function start(step) {
	const action = ACTIONS[step.name]
	if (!action) return
	// Connecting Frappe Cloud may finish right here and the tour shows in this dialog, so both keep it open.
	if (!["frappe_cloud", "tour"].includes(step.name)) open.value = false
	action()
}

function skip(step) {
	busyStep.value = step
	call(`${API}.skip_getting_started_step`, { step })
		.then((result) => {
			steps.value = result || []
			if (!steps.value.length) {
				open.value = false
				toast.success("You're all set.")
			}
		})
		.catch((error) => toast.error(error?.messages?.[0] || "Couldn't skip this step. Try again."))
		.finally(() => (busyStep.value = ""))
}

// Seeing the tour once is all it asks, so closing it finishes the step.
function finishTour() {
	isShowingTour.value = false
	skip("tour")
}

function visit(route) {
	open.value = false
	isShowingTour.value = false
	router?.push(route)
}

// Frappe Cloud answers at once when it already knows the partner's team (most partners who moved
// from frappe.io); else the admin goes there to pick or create it, and comes back.
function connectFrappeCloud() {
	busyStep.value = "frappe_cloud"
	call(`${API}.connect_cloud_account`)
		.then((result) => {
			if (result?.url) {
				window.location.href = result.url
				return
			}
			toast.success("Frappe Cloud is connected.")
			load()
		})
		.catch((error) => toast.error(error?.messages?.[0] || "Couldn't reach Frappe Cloud. Try again."))
		.finally(() => (busyStep.value = ""))
}

function stateIcon(step) {
	if (step.is_done) return "lucide-circle-check text-ink-green-6"
	if (step.is_skipped) return "lucide-circle-dashed text-ink-gray-4"
	return "lucide-circle text-ink-gray-4"
}

function stateLabel(step) {
	if (step.is_done) return "Done"
	return step.is_skipped ? "Skipped" : "Not done"
}

function actionLabel(step) {
	if (step.name === "frappe_cloud") return "Connect"
	return step.name === "tour" ? "Show me" : "Open"
}

// Someone who finishes a step in another tab, or on Frappe Cloud, sees it ticked when they come back.
function onVisible() {
	if (document.visibilityState === "visible") load()
}

watch(isApprovedPartner, load)
watch(open, (isOpen) => !isOpen && (isShowingTour.value = false))
onMounted(() => {
	load()
	document.addEventListener("visibilitychange", onVisible)
})
onBeforeUnmount(() => document.removeEventListener("visibilitychange", onVisible))
</script>

<template>
	<div v-if="steps.length" class="px-2 pb-1">
		<button
			v-if="isCollapsed"
			type="button"
			class="grid size-9 place-items-center rounded hover:bg-surface-gray-3 focus-visible:ring-2 focus-visible:ring-outline-gray-3"
			:aria-label="`Getting started: ${summary}`"
			@click="open = true"
		>
			<span class="lucide-rocket size-4 text-ink-gray-6" aria-hidden="true" />
		</button>
		<button
			v-else
			type="button"
			class="flex w-full flex-col gap-2 rounded-lg border border-outline-gray-2 bg-surface-white p-3 text-left hover:bg-surface-gray-2 focus-visible:ring-2 focus-visible:ring-outline-gray-3"
			@click="open = true"
		>
			<span class="flex w-full items-center gap-2">
				<span class="lucide-rocket size-4 shrink-0 text-ink-gray-6" aria-hidden="true" />
				<span class="flex-1 truncate text-base font-medium text-ink-gray-8">Getting started</span>
				<span class="text-sm text-ink-gray-5">{{ requiredDone }}/{{ required.length }}</span>
			</span>
			<span
				class="block h-1 w-full overflow-hidden rounded-full bg-surface-gray-3"
				role="progressbar"
				:aria-valuenow="requiredDone"
				aria-valuemin="0"
				:aria-valuemax="required.length"
				:aria-label="summary"
			>
				<span class="block h-full rounded-full bg-surface-gray-7" :style="{ width: `${progress}%` }" />
			</span>
		</button>
	</div>

	<Dialog v-model:open="open" :title="isShowingTour ? 'Find your way around' : 'Getting started'" size="lg">
		<template #default>
			<div v-if="isShowingTour" class="flex flex-col gap-1">
				<button
					v-for="place in TOUR"
					:key="place.route"
					type="button"
					class="flex items-center gap-3 rounded-lg px-2 py-2 text-left hover:bg-surface-gray-2 focus-visible:ring-2 focus-visible:ring-outline-gray-3"
					@click="visit(place.route)"
				>
					<span :class="[place.icon, 'size-4 shrink-0 text-ink-gray-6']" aria-hidden="true" />
					<span class="flex min-w-0 flex-1 flex-col">
						<span class="text-base font-medium text-ink-gray-8">{{ place.label }}</span>
						<span class="text-sm text-ink-gray-5">{{ place.text }}</span>
					</span>
					<span class="lucide-chevron-right size-4 shrink-0 text-ink-gray-4" aria-hidden="true" />
				</button>
			</div>
			<div v-else class="flex flex-col gap-5">
				<p class="text-p-base text-ink-gray-6">
					Finish setting up your partner account. {{ summary }}.
				</p>
				<section v-for="group in [
					{ title: 'Required', steps: required },
					{ title: 'Recommended', steps: optional },
				]" :key="group.title" class="flex flex-col gap-1">
					<h3 v-if="group.steps.length" class="text-sm font-medium text-ink-gray-5">{{ group.title }}</h3>
					<div
						v-for="step in group.steps"
						:key="step.name"
						class="flex items-center gap-3 rounded-lg px-2 py-2"
					>
						<span :class="[stateIcon(step), 'size-4 shrink-0']" :aria-label="stateLabel(step)" role="img" />
						<span :class="[ICONS[step.name], 'size-4 shrink-0 text-ink-gray-6']" aria-hidden="true" />
						<div class="flex min-w-0 flex-1 flex-col">
							<span class="text-base font-medium" :class="step.is_done ? 'text-ink-gray-5 line-through' : 'text-ink-gray-8'">
								{{ step.title }}
							</span>
							<span class="text-sm text-ink-gray-5">{{ step.is_skipped ? "Skipped" : step.description }}</span>
						</div>
						<Button
							v-if="!step.is_required && !step.is_done && !step.is_skipped"
							variant="ghost"
							label="Skip"
							:disabled="!!busyStep"
							@click="skip(step.name)"
						/>
						<Button
							v-if="!step.is_done && ACTIONS[step.name]"
							:label="actionLabel(step)"
							:loading="busyStep === step.name"
							@click="start(step)"
						/>
					</div>
				</section>
			</div>
		</template>
		<template v-if="isShowingTour" #actions>
			<div class="flex justify-end gap-2">
				<Button variant="subtle" label="Back" @click="isShowingTour = false" />
				<Button variant="solid" label="Got it" :loading="busyStep === 'tour'" @click="finishTour" />
			</div>
		</template>
	</Dialog>
</template>
