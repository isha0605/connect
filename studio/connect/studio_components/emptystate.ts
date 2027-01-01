export default {
	props: {
		message: { type: String, default: "No data" },
		icon: { type: [String, Object], default: "" },
		description: { type: String, default: "" },
		actionLabel: { type: String, default: "" },
		actionRoute: { type: String, default: "" },
		action: null,
		secondaryLabel: { type: String, default: "" },
		secondaryAction: null,
	},
}
