<script>
import { ref } from "vue"

// Every page mounts its own sidebar, so these live once per tab: the next page shows the last steps at
// once and reloads them quietly, and the panel stays open while the partner moves between pages.
const steps = ref([])
const open = ref(false)
const isMinimized = ref(false)
const isShowingTour = ref(false)
// Two sidebars can be mounted for a moment while pages change. Only the newest draws the panel.
const sidebars = ref([])
let nextSidebar = 0
</script>

<script setup>
// Getting started, as in Frappe CRM: a card above the account menu and a panel on the right with an
// approved partner's steps to finish setting up, for its Owner and Admins, from
// connect.partner.getting_started. The server decides which are done, so a step ticks once the partner
// does it anywhere. Gone once every step is done or skipped.
import { computed, getCurrentInstance, inject, onBeforeUnmount, onMounted, ref, watch } from "vue"
import { Badge, Button, call, sidebarCollapsedKey, toast } from "frappe-ui"

const API = "connect.api.partner"
const LOGO = "/assets/connect/images/connect-logo.svg"

const props = defineProps({
	// connect.api.account.get_my_context
	context: { type: Object, default: null },
})

const router = getCurrentInstance()?.appContext.config.globalProperties.$router
const isCollapsed = inject(sidebarCollapsedKey, computed(() => false))
const busy = ref("")
const sidebar = nextSidebar++
const isNewestSidebar = computed(() => sidebars.value.at(-1) === sidebar)

// The steps belong to whoever sets the partner up: its Owner and Admins, once approved.
const isApprovedPartner = computed(() => !!(props.context?.partner?.is_approved && props.context.partner.is_admin))
const isComplete = (step) => step.is_done || step.is_skipped
const completed = computed(() => steps.value.filter(isComplete).length)
const percentage = computed(() => (steps.value.length ? Math.round((completed.value / steps.value.length) * 100) : 0))
const skippable = computed(() => steps.value.filter((step) => !step.is_required && !isComplete(step)))
const resettable = computed(() => steps.value.filter((step) => step.can_reset))

const ICONS = {
	company_details: "lucide-building-2",
	public_profile: "lucide-id-card",
	frappe_cloud: "lucide-cloud",
	team: "lucide-users",
	crm: "lucide-link",
	review_request: "lucide-star",
	tour: "lucide-compass",
}

function openSettings(tab) {
	// Settings opens over the page, so the panel steps aside until the partner comes back to it.
	isMinimized.value = true
	window.dispatchEvent(new CustomEvent("connect:open-settings", { detail: { tab } }))
}

// What each step does. The server owns which steps a person sees; this only knows where to go.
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
		.then(show)
		// The list helps; it never blocks a page. Keep the last steps shown.
		.catch(() => {})
}

function show(result) {
	steps.value = result || []
	if (!steps.value.length && open.value) {
		open.value = false
		toast.success("You're all set.")
	}
}

// A step done on the page beside the panel ticks once the partner turns back to the panel: on
// opening or expanding it, or moving onto it. Each sidebar loads the steps again on its own page.
let lastLoad = 0
function refresh() {
	if (Date.now() - lastLoad < 3000) return
	lastLoad = Date.now()
	load()
}

function openPanel() {
	open.value = true
	isMinimized.value = false
	refresh()
}

function toggleMinimized() {
	isMinimized.value = !isMinimized.value
	if (!isMinimized.value) refresh()
}

function start(step) {
	if (isComplete(step) || busy.value) return
	ACTIONS[step.name]?.()
}

// Skip and Reset take a list, so Skip all and Reset all are the same calls.
function change(method, names, label) {
	busy.value = label
	call(`${API}.${method}`, { steps: names })
		.then(show)
		.catch((error) => toast.error(error?.messages?.[0] || "Couldn't update your steps. Try again."))
		.finally(() => (busy.value = ""))
}

const skip = (names, label = names[0]) => change("skip_getting_started_steps", names, label)
const reset = (names, label = names[0]) => change("reset_getting_started_steps", names, label)

// Seeing the tour once is all it asks, so closing it finishes the step.
function finishTour() {
	isShowingTour.value = false
	skip(["tour"])
}

function visit(route) {
	isShowingTour.value = false
	router?.push(route)
}

// Frappe Cloud answers at once when it already knows the partner's team (most partners who moved
// from frappe.io); else the admin goes there to pick or create it, and comes back.
function connectFrappeCloud() {
	busy.value = "frappe_cloud"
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
		.finally(() => (busy.value = ""))
}

// Someone who finishes a step in another tab, or on Frappe Cloud, sees it ticked when they come back.
function onVisible() {
	if (document.visibilityState === "visible") load()
}

watch(isApprovedPartner, load)
watch(open, (isOpen) => !isOpen && (isShowingTour.value = false))
onMounted(() => {
	sidebars.value = [...sidebars.value, sidebar]
	load()
	document.addEventListener("visibilitychange", onVisible)
})
onBeforeUnmount(() => {
	sidebars.value = sidebars.value.filter((each) => each !== sidebar)
	document.removeEventListener("visibilitychange", onVisible)
})
</script>

<template>
	<div v-if="steps.length" class="px-2 pb-1">
		<Button
			v-if="isCollapsed"
			variant="ghost"
			:aria-label="`Getting started: ${completed} of ${steps.length} steps`"
			@click="openPanel"
		>
			<span class="lucide-list-checks size-4 text-ink-gray-7" aria-hidden="true" />
		</Button>
		<div v-else class="flex flex-col gap-3 rounded-5 bg-surface-elevation-2 px-3 py-2.5 text-base shadow-sm">
			<div class="flex gap-2 text-ink-gray-9">
				<span class="lucide-list-checks my-0.5 size-4 shrink-0" aria-hidden="true" />
				<div class="flex flex-col gap-0.5 text-p-sm">
					<span class="font-medium">Getting started</span>
					<span class="text-ink-gray-7">{{ completed }}/{{ steps.length }} steps</span>
				</div>
			</div>
			<Button theme="blue" :label="completed ? 'Continue' : 'Start now'" @click="openPanel">
				<template #prefix>
					<span class="lucide-chevrons-right size-4" aria-hidden="true" />
				</template>
			</Button>
		</div>
	</div>

	<Teleport to="body">
		<section
			v-if="open && steps.length && isNewestSidebar"
			role="dialog"
			aria-label="Getting started"
			class="fixed bottom-0 right-0 z-40 m-5 flex w-80 flex-col gap-2 rounded-6 border border-outline-gray-1 bg-surface-elevation-2 p-3 text-ink-gray-9 shadow-2xl"
			:class="{ 'top-12': !isMinimized }"
			@keydown.esc="open = false"
			@pointerenter="refresh"
		>
			<header class="flex items-center justify-between px-2 py-1.5">
				<h2 class="text-base font-medium">{{ isShowingTour ? "Find your way around" : "Getting started" }}</h2>
				<div class="flex gap-1">
					<Button variant="ghost" :aria-label="isMinimized ? 'Expand' : 'Minimize'" @click="toggleMinimized">
						<span :class="[isMinimized ? 'lucide-maximize-2' : 'lucide-minimize-2', 'size-3.5']" aria-hidden="true" />
					</Button>
					<Button variant="ghost" aria-label="Close" @click="open = false">
						<span class="lucide-x size-3.5" aria-hidden="true" />
					</Button>
				</div>
			</header>

			<template v-if="!isMinimized">
				<div v-if="isShowingTour" class="flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto">
					<button
						v-for="place in TOUR"
						:key="place.route"
						type="button"
						class="flex items-center gap-3 px-2 py-2 text-left hover:bg-surface-gray-1 focus-visible:ring-2 focus-visible:ring-outline-gray-3"
						@click="visit(place.route)"
					>
						<span :class="[place.icon, 'size-4 shrink-0 text-ink-gray-6']" aria-hidden="true" />
						<span class="flex min-w-0 flex-1 flex-col">
							<span class="text-base font-medium text-ink-gray-8">{{ place.label }}</span>
							<span class="text-p-sm text-ink-gray-5">{{ place.text }}</span>
						</span>
					</button>
				</div>

				<div v-else class="flex min-h-0 flex-1 flex-col">
					<div class="mb-7 mt-4 flex flex-col items-center gap-1">
						<img :src="LOGO" alt="" class="mb-4 size-10 shrink-0" />
						<p class="text-base font-medium">Welcome to Frappe Connect</p>
						<p class="text-p-base text-ink-gray-7">{{ completed }}/{{ steps.length }} steps completed</p>
					</div>

					<div class="flex items-center justify-between py-0.5">
						<Badge :label="`${percentage}% completed`" :theme="percentage === 100 ? 'green' : 'amber'" size="lg" />
						<div class="flex">
							<Button
								v-if="resettable.length"
								variant="ghost"
								label="Reset all"
								:loading="busy === 'reset-all'"
								@click="reset(resettable.map((step) => step.name), 'reset-all')"
							/>
							<Button
								v-if="skippable.length"
								variant="ghost"
								label="Skip all"
								:loading="busy === 'skip-all'"
								@click="skip(skippable.map((step) => step.name), 'skip-all')"
							/>
						</div>
					</div>

					<ul class="mt-2.5 flex min-h-0 flex-col gap-1.5 overflow-y-auto">
						<li
							v-for="step in steps"
							:key="step.name"
							class="group flex items-center justify-between gap-2 px-2 py-1.5 hover:bg-surface-gray-1"
						>
							<button
								type="button"
								class="flex min-w-0 flex-1 items-center gap-2 text-left focus-visible:ring-2 focus-visible:ring-outline-gray-3"
								:class="isComplete(step) ? 'cursor-default text-ink-gray-5' : 'text-ink-gray-8'"
								:title="step.description"
								:aria-disabled="isComplete(step)"
								@click="start(step)"
							>
								<span :class="[ICONS[step.name], 'size-4 shrink-0']" aria-hidden="true" />
								<span class="truncate text-base" :class="{ 'line-through': isComplete(step) }">{{ step.title }}</span>
								<span v-if="step.is_skipped" class="sr-only">(skipped)</span>
								<span v-else-if="step.is_done" class="sr-only">(done)</span>
							</button>
							<span
								v-if="busy === step.name"
								class="lucide-loader-circle size-3.5 shrink-0 animate-spin text-ink-gray-5"
								aria-hidden="true"
							/>
							<Button
								v-else-if="step.can_reset"
								label="Reset"
								size="sm"
								class="hidden !h-5 text-xs group-focus-within:flex group-hover:flex"
								@click="reset([step.name])"
							/>
							<Button
								v-else-if="!step.is_required && !isComplete(step)"
								label="Skip"
								size="sm"
								class="hidden !h-5 text-xs group-focus-within:flex group-hover:flex"
								@click="skip([step.name])"
							/>
							<span v-else-if="step.is_required && !step.is_done" class="shrink-0 text-xs text-ink-gray-5">Required</span>
						</li>
					</ul>
				</div>

				<div v-if="isShowingTour" class="flex justify-end gap-2">
					<Button variant="subtle" label="Back" @click="isShowingTour = false" />
					<Button variant="solid" label="Got it" :loading="busy === 'tour'" @click="finishTour" />
				</div>
				<button
					v-else
					type="button"
					class="flex w-full items-center gap-2 px-2 py-1.5 text-ink-gray-8 hover:bg-surface-gray-1 focus-visible:ring-2 focus-visible:ring-outline-gray-3"
					@click="visit('/resources')"
				>
					<span class="lucide-book-open size-4" aria-hidden="true" />
					<span class="text-base">Partner resources</span>
				</button>
			</template>
		</section>
	</Teleport>
</template>
