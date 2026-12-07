<script setup>
// Placeholder inbox (thread list + empty chat pane) shown until the thread lists arrive.
import { Skeleton } from "frappe-ui"

defineProps({
	rows: { type: Number, default: 8 },
})
</script>

<template>
	<div class="messaging-skeleton" aria-busy="true" aria-label="Loading messages">
		<div class="inbox">
			<div class="inbox-header">Messages</div>
			<div class="tabs">
				<Skeleton class="line tab" />
				<Skeleton class="line tab" />
			</div>
			<div v-for="row in rows" :key="row" class="thread">
				<Skeleton class="avatar" />
				<div class="lines">
					<div class="top">
						<Skeleton class="line name" />
						<Skeleton class="line time" />
					</div>
					<Skeleton class="line preview" />
				</div>
			</div>
		</div>
		<div class="chat">
			<div class="chat-header">
				<Skeleton class="line chat-title" />
			</div>
		</div>
	</div>
</template>

<style scoped>
/* Mirrors the loaded page: 320px inbox (48px header, tab row, 53px thread rows with a 32px
   avatar) beside a bordered chat pane, so nothing jumps when the threads arrive. */
.messaging-skeleton {
	display: flex;
	flex: 1;
	min-width: 0;
	height: 100%;
}
.inbox {
	display: flex;
	flex-direction: column;
	flex-shrink: 0;
	width: 320px;
	overflow: hidden;
	background: var(--surface-base);
}
.inbox-header {
	display: flex;
	flex-shrink: 0;
	align-items: center;
	height: 48px;
	padding: 0 20px;
	border-bottom: 1px solid var(--outline-gray-2);
	color: var(--ink-gray-9);
	font-size: 18px;
	font-weight: 500;
}
.tabs {
	display: flex;
	justify-content: space-around;
	padding: 24px 12px 14px;
}
.tab {
	width: 64px;
}
.thread {
	display: flex;
	gap: 10px;
	padding: 10px 16px;
	height: 53px;
	box-sizing: border-box;
}
.avatar {
	width: 32px;
	height: 32px;
	flex-shrink: 0;
	border-radius: 6px;
}
.lines {
	display: flex;
	flex: 1;
	flex-direction: column;
	gap: 9px;
	padding-top: 2px;
}
.top {
	display: flex;
	justify-content: space-between;
}
.line {
	height: 10px;
	border-radius: 4px;
}
.name {
	width: 55%;
}
.time {
	width: 40px;
}
.preview {
	width: 72%;
}
.chat {
	display: flex;
	flex: 1;
	flex-direction: column;
	min-width: 0;
	margin: 4px 4px 4px 0;
	border: 1px solid var(--outline-gray-2);
	border-top: none;
	background: var(--surface-base);
	box-shadow: 0 1px 3px rgba(0, 0, 0, 0.06);
}
.chat-header {
	display: flex;
	align-items: center;
	height: 44px;
	padding: 0 20px;
	border-bottom: 1px solid var(--outline-gray-2);
}
.chat-title {
	width: 140px;
}
/* The phone layout shows only the inbox until a thread is picked. */
@media (max-width: 575px) {
	.inbox {
		width: 100%;
	}
	.chat {
		display: none;
	}
}
</style>
