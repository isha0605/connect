// Which skeleton a page shows while it loads. The page's shape (empty, a single project, …) is
// only known once the response arrives, so the page reuses this browser's last answer for the
// signed-in person: empty last time shows the empty state's skeleton, and so on. No answer
// means the page's usual skeleton.

import { signedInUser } from "@app/utils/myContext"

const KEY_PREFIX = "connect:loading-shape:"

export type LoadingShape = "empty" | "single"

export function lastLoadingShape(page: string): LoadingShape | null {
	try {
		return window.localStorage.getItem(storageKey(page)) as LoadingShape | null
	} catch {
		return null
	}
}

export function rememberLoadingShape(page: string, shape: LoadingShape | null) {
	try {
		if (shape) window.localStorage.setItem(storageKey(page), shape)
		else window.localStorage.removeItem(storageKey(page))
	} catch {
		// Storage blocked: the page falls back to its usual skeleton.
	}
}

export function wasEmptyLastTime(page: string): boolean {
	return lastLoadingShape(page) === "empty"
}

export function rememberEmpty(page: string, isEmpty: boolean) {
	rememberLoadingShape(page, isEmpty ? "empty" : null)
}

function storageKey(page: string) {
	return KEY_PREFIX + page + ":" + signedInUser()
}
