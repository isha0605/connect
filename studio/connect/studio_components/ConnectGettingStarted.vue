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
}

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
	// Connecting Frappe Cloud may finish right here, so the list stays open to show it ticked.
	if (step.name !== "frappe_cloud") open.value = false
	action()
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
	return "lucide-circle text-ink-gray-4"
}

// Someone who finishes a step in another tab, or on Frappe Cloud, sees it ticked when they come back.
function onVisible() {
	if (document.visibilityState === "visible") load()
}

watch(isApprovedPartner, load)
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

	<Dialog v-model:open="open" title="Getting started" size="lg">
		<template #default>
			<div class="flex flex-col gap-5">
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
						<span :class="[stateIcon(step), 'size-4 shrink-0']" :aria-label="step.is_done ? 'Done' : 'Not done'" role="img" />
						<span :class="[ICONS[step.name], 'size-4 shrink-0 text-ink-gray-6']" aria-hidden="true" />
						<div class="flex min-w-0 flex-1 flex-col">
							<span class="text-base font-medium" :class="step.is_done ? 'text-ink-gray-5 line-through' : 'text-ink-gray-8'">
								{{ step.title }}
							</span>
							<span class="text-sm text-ink-gray-5">{{ step.description }}</span>
						</div>
						<Button
							v-if="!step.is_done && ACTIONS[step.name]"
							:label="step.name === 'frappe_cloud' ? 'Connect' : 'Open'"
							:loading="busyStep === step.name"
							@click="start(step)"
						/>
					</div>
				</section>
			</div>
		</template>
	</Dialog>
</template>
