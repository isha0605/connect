import { watch } from "vue"
import { startTracking } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"

// The app's root opens the partner directory for guests and Home for anyone signed in. Only the
// Studio editor shows this page, so it can still be edited.

export default function setup(context) {
	startTracking(context)
	const { router } = context
	const myContext = useMyContext()
	const inEditor = window.location.pathname.startsWith("/studio/")

	watch(
		() => myContext.data,
		(data) => {
			if (inEditor || !data) return
			const isGuest = !data.user || data.user === "Guest"
			router.replace(isGuest ? "/partner-directory" : "/home")
		},
		{ immediate: true },
	)

	return { myContext }
}
