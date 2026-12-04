// The customer's projects: shared projects (a Customer Project, made from the New project
// dialog) and paid Starter Packs (a Starter Pack Order), newest first, from
// connect.api.projects.list_projects. A paid one opens its implementation steps; a project
// opens on its quotes. With exactly one Customer Project, the sidebar's /projects opens that
// project instead; ?view=list (the breadcrumbs, Home's View all) always shows the list.

import { computed, watch } from "vue"
import { projectDialog, projectPath } from "@app/utils/projectDialog"
import { startTracking } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"
import { lastLoadingShape, rememberLoadingShape } from "@app/utils/loadingShape"

export default function setup(context) {
	startTracking(context)
	const { route, router, myProjects } = context
	const wantsList = route.query.view === "list"

	// The repeater needs one key across both kinds of row.
	const projects = computed(() =>
		(myProjects?.data || []).map((row) => ({ ...row, key: row.order || row.project })),
	)

	// Until the first response (or an error) arrives, rows show as skeletons.
	const isLoadingProjects = computed(() => !Array.isArray(myProjects?.data) && !myProjects?.error)

	const projectCount = computed(() => {
		if (isLoadingProjects.value) return ""
		const count = projects.value.length
		return `${count} project${count === 1 ? "" : "s"}, newest first`
	})

	// Only after the list has loaded, so the empty state doesn't flash while it's in flight.
	const hasNoProjects = computed(() => Array.isArray(myProjects?.data) && myProjects.data.length === 0)

	// Starter Pack orders don't count: one Customer Project opens directly, whatever orders sit beside it.
	const onlyProject = computed(() => {
		const customerProjects = projects.value.filter((row) => row.kind !== "order")
		return customerProjects.length === 1 ? customerProjects[0] : null
	})

	// While loading, the skeleton follows last time's shape: no projects shows the empty state's,
	// a single project the project page's (the page it is about to open).
	const lastShape = lastLoadingShape("projects")
	const showsEmptyLayout = computed(
		() => hasNoProjects.value || (isLoadingProjects.value && lastShape === "empty"),
	)
	// Stays up after the list arrives, until the redirect lands, so the list never flashes.
	const showsProjectSkeleton = computed(
		() => !wantsList && (!!onlyProject.value || (isLoadingProjects.value && lastShape === "single")),
	)

	watch(
		() => myProjects?.data,
		(data) => {
			if (!Array.isArray(data)) return
			rememberLoadingShape("projects", data.length === 0 ? "empty" : onlyProject.value ? "single" : null)
			// Replace, not push: Back from the project must not land here and bounce forward again.
			if (!wantsList && onlyProject.value) router.replace(projectPath(onlyProject.value))
		},
		{ immediate: true },
	)

	function openProject(row) {
		if (row) router.push(projectPath(row))
	}

	// The list only ever shows a date, so recent ones read better as words.
	function projectDate(value) {
		if (!value) return ""
		const at = new Date(value)
		const today = new Date()
		if (at.toDateString() === today.toDateString()) return "Today"
		const yesterday = new Date(today)
		yesterday.setDate(today.getDate() - 1)
		if (at.toDateString() === yesterday.toDateString()) return "Yesterday"
		const options = { month: "short", day: "numeric" }
		if (at.getFullYear() !== today.getFullYear()) options.year = "numeric"
		return at.toLocaleDateString("en-US", options)
	}

	// New project: shared with every matching partner, then opens on its quotes.
	const dialog = projectDialog()

	return {
		myContext: useMyContext(),
		...dialog,
		projects,
		projectCount,
		isLoadingProjects,
		hasNoProjects,
		showsEmptyLayout,
		showsProjectSkeleton,
		openProject,
		projectDate,
	}
}
