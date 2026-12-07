import frappe

LANGUAGES = [
	"Arabic",
	"Bengali",
	"Chinese",
	"Dutch",
	"English",
	"Filipino",
	"French",
	"German",
	"Gujarati",
	"Hindi",
	"Indonesian",
	"Italian",
	"Japanese",
	"Kannada",
	"Korean",
	"Malay",
	"Malayalam",
	"Marathi",
	"Portuguese",
	"Punjabi",
	"Russian",
	"Spanish",
	"Swahili",
	"Tamil",
	"Telugu",
	"Thai",
	"Turkish",
	"Urdu",
	"Vietnamese",
]


def execute():
	"""Create the languages a partner can pick on their profile and customers can filter by."""
	for title in LANGUAGES:
		if not frappe.db.exists("FC Language", title):
			frappe.get_doc({"doctype": "FC Language", "title": title}).insert()
