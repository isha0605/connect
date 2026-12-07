import re

# Words a registered company name ends with that a sentence like "How Greycube came to be" leaves out.
COMPANY_SUFFIXES = {
	"co", "company", "corp", "corporation", "inc", "incorporated", "llc", "llp", "ltd", "limited",
	"pvt", "private", "plc", "opc", "gmbh", "ag", "bv", "sa", "sarl", "srl", "pty", "fze", "fzco", "fzllc",
	"technologies", "technology", "tech", "solutions", "solution", "enterprises", "enterprise",
	"infotech", "infosystems", "systems", "software", "softwares", "services", "consulting",
	"consultants", "consultancy", "labs", "global", "international", "india", "group", "it",
}
# Joining words and marks left at the end once a suffix goes, as in "Greycube & Co."
TRAILING_JOINERS = {"&", "and", "-", "–", ","}


def short_company_name(company_name: str | None) -> str:
	"""The company name without legal and generic endings, keeping at least its first word."""
	words = (company_name or "").split()
	while len(words) > 1 and _is_ending(words[-1]):
		words.pop()

	return " ".join(words).rstrip(" ,.-–&")


def _is_ending(word: str) -> bool:
	bare = re.sub(r"[().,]", "", word).lower()
	return bare in COMPANY_SUFFIXES or bare in TRAILING_JOINERS or not bare
