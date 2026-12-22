// The Starter Pack list and basket, shared by the Starter Packs page and the recommendation
// page: tick packs, see what they come to, open a pack's scope, and check out.
//
// Expects the page to have the catalog resource and the pickedPacks, scopePackKey and
// showScope variables.

import { computed } from "vue"
import { MODULE_ICONS, commercialTerms } from "@app/utils/recommendation"
import { track } from "@app/utils/tracking"
import { useMyContext } from "@app/utils/myContext"

const BASE_PACKS = ["core", "core-manufacturing"]

// Core and Core + Manufacturing are alternatives, so adding one takes the other out.
export function addPack(keys, key) {
	const others = BASE_PACKS.includes(key) ? BASE_PACKS : []
	return [...keys.filter((k) => !others.includes(k)), key]
}

const PACK_APPS = { core: "ERPNext", "core-manufacturing": "ERPNext", "hr-payroll": "Frappe HR" }

// Pack options grouped under the app they set up. `pickOne` marks packs that replace each other.
export function packsByApp(options) {
	const groups = []
	for (const pack of options) {
		const app = PACK_APPS[pack.value] || "Other"
		const group = groups.find((found) => found.app === app)
		if (group) group.packs.push(pack)
		else groups.push({ app, pickOne: BASE_PACKS.includes(pack.value), packs: [pack] })
	}
	return groups
}

export function packBasket(context) {
	const { route, router, catalog, pickedPacks, scopePackKey, showScope } = context
	const myContext = useMyContext()

	const packs = computed(() => catalog.data?.packs || [])
	const gstRate = computed(() => catalog.data?.gst_rate ?? 18)
	const picked = computed(() => packs.value.filter((p) => pickedPacks.value.includes(p.pack_key)))

	function money(amount) {
		return new Intl.NumberFormat("en-IN", {
			style: "currency",
			currency: catalog.data?.currency || "INR",
			maximumFractionDigits: 0,
		}).format(amount)
	}

	function isPicked(key) {
		return pickedPacks.value.includes(key)
	}

	function togglePack(key) {
		if (isPicked(key)) {
			pickedPacks.value = pickedPacks.value.filter((k) => k !== key)
			track("pack_removed_from_cart", { pack: key, cart: pickedPacks.value.join(",") })
			return
		}
		pickedPacks.value = addPack(pickedPacks.value, key)
		track("pack_added_to_cart", { pack: key, cart: pickedPacks.value.join(",") })
	}

	const scopePack = computed(() => packs.value.find((p) => p.pack_key === scopePackKey.value) || null)

	function moduleIcon(name) {
		return MODULE_ICONS[name] || "lucide-box"
	}

	function openScope(key) {
		scopePackKey.value = key
		showScope.value = true
	}

	const subtotal = computed(() => picked.value.reduce((sum, p) => sum + p.price, 0))
	const totalLabel = computed(() => money(subtotal.value * (1 + gstRate.value / 100)))
	const totalBreakdown = computed(() => {
		const hours = picked.value.reduce((sum, p) => sum + p.total_hours, 0)
		return `${money(subtotal.value)} plus ${gstRate.value}% GST · ${hours} hours`
	})
	const isGuest = computed(() => !myContext.data || myContext.data.user === "Guest")

	const commercial = computed(() => commercialTerms(gstRate.value, money))

	// Someone signed out signs up (or in) first, which carries on to checkout afterwards.
	function startCheckout() {
		const query = { packs: pickedPacks.value.join(",") }
		track("checkout_started", { packs: query.packs, signed_in: !isGuest.value })
		// Picked inside one of the customer's projects: the order is bought for that project.
		if (route?.query?.project) query.project = String(route.query.project)
		if (isGuest.value) {
			const next = router.resolve({ path: "/starter-pack-checkout", query }).fullPath
			router.push({ path: "/login-signup", query: { next } })
		} else {
			router.push({ path: "/starter-pack-checkout", query })
		}
	}

	return {
		packs,
		money,
		isPicked,
		togglePack,
		scopePack,
		openScope,
		moduleIcon,
		totalLabel,
		totalBreakdown,
		isGuest,
		commercialTerms: commercial,
		startCheckout,
	}
}
