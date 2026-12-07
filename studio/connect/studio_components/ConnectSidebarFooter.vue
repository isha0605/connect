<script setup>
// The person signed in, at the foot of the sidebar, with their theme and Log out.
import { computed, inject } from "vue"
import { Avatar, Dropdown, call, sidebarCollapsedKey } from "frappe-ui"
import { useThemeMenu } from "@app/utils/themeMenu"

const props = defineProps({
	// connect.api.account.get_my_context
	context: { type: Object, default: null },
	// Menu icons, by item, named in the sidebar's block JSON: Studio's build bundles only the lucide
	// icons it finds there, not those in a component's script.
	icons: { type: Object, default: () => ({}) },
})

const isCollapsed = inject(sidebarCollapsedKey, computed(() => false))
const themeMenu = useThemeMenu(() => props.icons)
// People sign up as "tanak"; the sidebar shows "Tanak". Only the first letter, so "McKay" stays.
const name = computed(() => {
	const shown = props.context?.full_name || props.context?.user || ""
	return shown.charAt(0).toUpperCase() + shown.slice(1)
})

const menuItems = computed(() => [themeMenu.value, { label: "Log out", icon: props.icons.logOut, onClick: logOut }])

function logOut() {
	call("logout").then(() => (window.location.href = "/connect/partner-directory"))
}
</script>

<template>
	<!-- The same box, radius and states as frappe-ui's SidebarHeader trigger, so the two ends match. -->
	<div class="flex h-12 shrink-0 items-center px-1">
		<Dropdown :options="menuItems" side="top" align="start" match-trigger-width>
			<template v-slot="{ open }">
				<button
					type="button"
					class="flex h-10 w-full items-center gap-2 rounded-4 px-1.5 text-left"
					:class="open ? 'bg-surface-elevation-2 shadow-sm' : 'hover:bg-surface-gray-3'"
					:aria-label="`Account menu for ${name}`"
				>
					<Avatar :label="name" size="lg" />
					<template v-if="!isCollapsed">
						<span class="flex-1 truncate text-base text-ink-gray-8">{{ name }}</span>
						<span class="lucide-chevrons-up-down size-4 shrink-0 text-ink-gray-7" aria-hidden="true" />
					</template>
				</button>
			</template>
		</Dropdown>
	</div>
</template>
