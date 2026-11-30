<script setup>
// A real link around Studio blocks: it takes Tab focus, opens with Enter and can open in a new tab.
// Studio has no link block, so a page places this and puts its blocks in the slot. `to` moves inside
// Connect without a reload; `href` opens another site or a file in a new tab.
import { RouterLink } from "vue-router"

defineProps({
	to: { type: [String, Object], default: null },
	href: { type: String, default: "" },
})
</script>

<template>
	<RouterLink v-if="to" :to="to"><slot /></RouterLink>
	<a v-else :href="href" target="_blank" rel="noopener"><slot /></a>
</template>
