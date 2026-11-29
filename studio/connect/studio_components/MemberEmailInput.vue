<script setup>
// The email box for adding someone to a chat. As you type a name or an email it suggests people
// from your own company's team who aren't in the chat yet; picking one fills in their email.
// Anyone else can still be typed in full.
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue"
import { Avatar, TextInput, call } from "frappe-ui"

const props = defineProps({
	modelValue: { type: String, default: "" },
	// Emails already in the chat, left out of the suggestions.
	exclude: { type: Array, default: () => [] },
	label: { type: String, default: "Email" },
	error: { type: String, default: "" },
})
const emit = defineEmits(["update:modelValue"])

const MAX_SUGGESTIONS = 5
// Every change to the page's own state re-renders Messaging, so typing stays here and reaches
// the page once the typing pauses, or at once on blur or a pick.
const SYNC_DELAY_MS = 150
const LIST_ID = `member-email-suggestions-${Math.random().toString(36).slice(2, 8)}`

const text = ref(props.modelValue)
const team = ref([])
const highlighted = ref(-1)
const isOpen = ref(false)
let syncTimer = null

watch(
	() => props.modelValue,
	(value) => {
		if (value !== text.value) text.value = value
	},
)

onMounted(() => {
	call("connect.api.account.get_my_team")
		.then((rows) => {
			team.value = (rows || []).filter((member) => !member.is_removed)
		})
		.catch(() => {
			// Without the team there are no suggestions; typing an email still works.
		})
})

onBeforeUnmount(() => clearTimeout(syncTimer))

const suggestions = computed(() => {
	const query = text.value.trim().toLowerCase()
	if (!query) return []
	const excluded = new Set(props.exclude.map((email) => (email || "").toLowerCase()))
	return team.value
		.filter((member) => !excluded.has(member.user.toLowerCase()) && member.user.toLowerCase() !== query)
		.filter((member) => member.user.toLowerCase().includes(query) || (member.full_name || "").toLowerCase().includes(query))
		.slice(0, MAX_SUGGESTIONS)
})

const isListShown = computed(() => isOpen.value && suggestions.value.length > 0)

watch(suggestions, () => {
	highlighted.value = -1
})

function sync() {
	clearTimeout(syncTimer)
	emit("update:modelValue", text.value)
}

function onType(value) {
	text.value = value
	isOpen.value = true
	clearTimeout(syncTimer)
	syncTimer = setTimeout(sync, SYNC_DELAY_MS)
}

function pick(member) {
	text.value = member.user
	isOpen.value = false
	sync()
}

function onKeydown(event) {
	if (!isListShown.value) return
	const count = suggestions.value.length
	if (event.key === "ArrowDown" || event.key === "ArrowUp") {
		event.preventDefault()
		const step = event.key === "ArrowDown" ? 1 : -1
		highlighted.value = (highlighted.value + step + count) % count
	} else if (event.key === "Enter" && highlighted.value >= 0) {
		event.preventDefault()
		pick(suggestions.value[highlighted.value])
	} else if (event.key === "Escape") {
		// Close only the list, not the dialog around it.
		event.stopPropagation()
		isOpen.value = false
	}
}

function onBlur() {
	isOpen.value = false
	sync()
}

function optionId(index) {
	return `${LIST_ID}-${index}`
}
</script>

<template>
	<div class="flex w-full flex-col">
		<TextInput
			:model-value="text"
			type="email"
			:label="label"
			placeholder="Name or email"
			:error="error"
			role="combobox"
			aria-autocomplete="list"
			:aria-expanded="isListShown"
			:aria-controls="LIST_ID"
			:aria-activedescendant="isListShown && highlighted >= 0 ? optionId(highlighted) : undefined"
			@update:model-value="onType"
			@keydown="onKeydown"
			@focus="isOpen = true"
			@blur="onBlur"
		/>
		<ul
			v-show="isListShown"
			:id="LIST_ID"
			role="listbox"
			:aria-label="`Suggestions for ${label}`"
			class="mt-1 flex flex-col rounded-4 border border-outline-gray-2 bg-surface-elevation-1 p-1"
		>
			<li
				v-for="(member, index) in suggestions"
				:id="optionId(index)"
				:key="member.user"
				role="option"
				:aria-selected="index === highlighted"
				class="flex cursor-pointer items-center gap-2 rounded-3 px-2 py-1.5"
				:class="index === highlighted ? 'bg-surface-gray-3' : 'hover:bg-surface-gray-2'"
				@mousedown.prevent="pick(member)"
				@mouseenter="highlighted = index"
			>
				<Avatar :label="member.full_name || member.user" :image="member.user_image" size="sm" class="shrink-0" />
				<span class="min-w-0 flex-1 truncate text-base text-ink-gray-8" :class="{ capitalize: member.full_name }">
					{{ member.full_name || member.user }}
				</span>
				<span v-if="member.full_name" class="min-w-0 truncate text-sm text-ink-gray-5">{{ member.user }}</span>
			</li>
		</ul>
	</div>
</template>
