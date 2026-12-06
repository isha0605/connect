<script setup>
// Placeholder shaped like a project's page (its tile, name and pills, then the boxed list of
// partners), shown while the project loads and while /projects is about to open someone's only
// project.
import { Skeleton } from "frappe-ui"

defineProps({
	rows: { type: Number, default: 4 },
})
</script>

<template>
	<div class="project-skeleton" aria-busy="true" aria-label="Loading project">
		<div class="column">
			<Skeleton class="tile" />
			<Skeleton class="title" />
			<div class="pills">
				<Skeleton class="pill apps" />
				<Skeleton class="pill budget" />
				<Skeleton class="pill timeline" />
				<Skeleton class="pill region" />
			</div>

			<div class="box">
				<div class="tabs">
					<Skeleton class="tab" />
					<Skeleton class="tab" />
					<Skeleton class="tab" />
				</div>
				<div class="rows">
					<div v-for="row in rows" :key="row" class="row">
						<Skeleton class="logo" />
						<div class="lines">
							<Skeleton class="line name" />
							<Skeleton class="line place" />
						</div>
						<Skeleton class="line offer" />
						<Skeleton class="button" />
					</div>
				</div>
			</div>
		</div>
	</div>
</template>

<style scoped>
/* Same boxes as the loaded page (custom_implementation's ci-column, header and pl-box) so nothing
   jumps when the project arrives. */
.project-skeleton {
	flex: 1;
	min-height: 0;
	overflow: hidden;
}
.column {
	box-sizing: border-box;
	max-width: 808px;
	margin: 0 auto;
	padding: 32px 20px 40px;
}
.tile {
	width: 36px;
	height: 36px;
	border-radius: 8px;
}
.title {
	width: 280px;
	max-width: 70%;
	height: 32px;
	margin-top: 20px;
	border-radius: 8px;
}
.pills {
	display: flex;
	flex-wrap: wrap;
	gap: 12px;
	margin-top: 14px;
}
.pill {
	height: 20px;
	border-radius: 6px;
}
.apps {
	width: 84px;
}
.budget {
	width: 112px;
}
.timeline {
	width: 120px;
}
.region {
	width: 156px;
}
.box {
	margin-top: 40px;
	border: 1px solid var(--outline-gray-1);
	border-radius: 12px;
}
.tabs {
	display: flex;
	gap: 24px;
	padding: 18px 16px;
	border-bottom: 1px solid var(--outline-gray-1);
}
.tab {
	width: 76px;
	height: 12px;
	border-radius: 4px;
}
.rows {
	padding: 8px;
}
.row {
	display: grid;
	grid-template-columns: 2.5rem minmax(8rem, 18rem) 9rem minmax(10rem, 1fr);
	column-gap: 12px;
	align-items: start;
	padding: 24px 8px;
	border-top: 1px solid var(--outline-gray-1);
}
.row:first-child {
	border-top-color: transparent;
}
.logo {
	width: 40px;
	height: 40px;
	border-radius: 8px;
}
.lines {
	display: flex;
	flex-direction: column;
	gap: 10px;
	padding-top: 4px;
}
.line {
	height: 10px;
	border-radius: 4px;
}
.name {
	width: 60%;
	height: 12px;
}
.place {
	width: 36%;
}
.offer {
	width: 88px;
	margin-top: 5px;
	justify-self: end;
}
.button {
	width: 72px;
	height: 28px;
	border-radius: 8px;
	justify-self: end;
}
@media (min-width: 1024px) {
	.column {
		max-width: 848px;
		padding-inline: 40px;
	}
}
@media (max-width: 639px) {
	.row {
		grid-template-columns: 2.5rem minmax(0, 1fr);
	}
	.offer,
	.button {
		display: none;
	}
}
</style>
