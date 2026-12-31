<script setup>
// Placeholder shaped like a lead's, customer's or deal's page (tabs, the first tab's rows and the
// panel of facts), shown while the record loads. Same boxes as the loaded page, so nothing jumps.
import { Skeleton } from "frappe-ui"

defineProps({
	// The page's own tabs: they are the same for every record, so they show at once.
	tabs: { type: Array, default: () => [] },
	// "lead", "customer" or "deal", for screen readers.
	record: { type: String, default: "deal" },
	// The first tab's title; Messages has none.
	heading: { type: String, default: "Activity" },
	// The panel's sections above Contact.
	sections: { type: Array, default: () => ["Deal", "Project", "Company"] },
})

const ACTIVITY_WIDTHS = ["w-72", "w-96", "w-64", "w-80", "w-72"]
// Row widths for the first, second and later sections.
const SECTION_WIDTHS = [
	["w-10", "w-24", "w-20", "w-28", "w-16"],
	["w-28", "w-32", "w-20"],
	["w-32", "w-24", "w-20"],
]
const CONTACT_WIDTHS = ["w-24", "w-40", "w-28"]
</script>

<template>
	<div class="flex min-h-0 min-w-0 flex-1" aria-busy="true" :aria-label="`Loading ${record}`">
		<div class="flex min-w-0 flex-1 flex-col">
			<div class="flex h-11 shrink-0 gap-6 overflow-hidden border-b border-outline-gray-1 px-3 sm:px-5">
				<span
					v-for="(tab, index) in tabs"
					:key="tab.value"
					class="flex shrink-0 items-center gap-2 whitespace-nowrap text-base"
					:class="index ? 'text-ink-gray-5' : 'text-ink-gray-8 shadow-[inset_0_-1px_var(--ink-gray-8)]'"
				>
					<span v-if="typeof tab.iconLeft === 'string'" class="size-4" :class="tab.iconLeft" aria-hidden="true" />
					<component :is="tab.iconLeft" v-else class="size-4" aria-hidden="true" />
					{{ tab.label }}
				</span>
			</div>

			<div class="px-3 sm:px-5">
				<div v-if="heading" class="my-3 flex h-8 items-center text-lg-semibold text-ink-gray-8 sm:mb-4 sm:mt-5">{{ heading }}</div>
				<div v-else class="pt-4" />
				<div v-for="(width, index) in ACTIVITY_WIDTHS" :key="index" class="flex h-12 items-start gap-5">
					<Skeleton class="mt-1 size-4 shrink-0 rounded-1" />
					<div class="min-w-0 flex-1 pt-1.5">
						<Skeleton class="h-3 max-w-full rounded-1" :class="width" />
					</div>
					<Skeleton class="mt-1.5 h-3 w-14 shrink-0 rounded-1" />
				</div>
			</div>
		</div>

		<div class="hidden shrink-0 flex-col overflow-hidden border-l border-outline-gray-1 lg:flex lg:w-[22rem]">
			<div class="flex shrink-0 items-center gap-5 border-b border-outline-gray-1 p-5">
				<Skeleton class="size-[46px] shrink-0 rounded-5" />
				<div class="flex flex-col gap-2.5">
					<div class="flex h-[27px] items-center"><Skeleton class="h-4 w-40 rounded-1" /></div>
					<div class="flex gap-1.5">
						<Skeleton class="size-7 rounded-4" />
						<Skeleton class="size-7 rounded-4" />
					</div>
				</div>
			</div>

			<div v-for="(title, position) in sections" :key="title" class="border-b border-outline-gray-1 p-3">
				<div class="flex h-8 items-center gap-2 px-2 text-base-semibold text-ink-gray-8">
					<span class="lucide-chevron-down size-4 text-ink-gray-5" aria-hidden="true" />
					{{ title }}
				</div>
				<div class="mt-3 flex flex-col gap-2">
					<div v-for="(width, index) in SECTION_WIDTHS[Math.min(position, 2)]" :key="index" class="flex h-7 items-center gap-2 px-3">
						<div class="w-[101px] shrink-0"><Skeleton class="h-3 w-16 rounded-1" /></div>
						<Skeleton class="ml-2 h-3 rounded-1" :class="width" />
					</div>
				</div>
			</div>
			<div class="p-3">
				<div class="flex h-8 items-center gap-2 px-2 text-base-semibold text-ink-gray-8">
					<span class="lucide-chevron-down size-4 text-ink-gray-5" aria-hidden="true" />
					Contact
				</div>
				<div class="mt-3 flex flex-col gap-2">
					<div v-for="(width, index) in CONTACT_WIDTHS" :key="index" class="flex h-7 items-center gap-2 px-3">
						<div class="flex size-6 shrink-0 items-center justify-center">
							<Skeleton :class="index ? 'size-4 rounded-1' : 'size-6 rounded-full'" />
						</div>
						<Skeleton class="h-3 rounded-1" :class="width" />
					</div>
				</div>
			</div>
		</div>
	</div>
</template>
