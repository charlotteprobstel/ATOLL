"""Country extraction from free-text affiliations, plus ISO-2 code <-> name mapping."""
import re

# canonical name: (ISO-2 code, extra aliases). The canonical name is itself an alias.
COUNTRIES = {
    "United States": ("US", ["USA", "U.S.A", "U.S.", "United States of America"]),
    "China": ("CN", ["P.R. China", "PR China", "P. R. China", "P.R.China", "PRC",
                     "People's Republic of China", "Peoples Republic of China"]),
    "Hong Kong": ("HK", ["Hong Kong SAR", "HKSAR"]),
    "Taiwan": ("TW", ["Taiwan ROC", "Republic of China"]),
    "Macao": ("MO", ["Macau"]),
    "United Kingdom": ("GB", ["UK", "U.K.", "England", "Scotland", "Wales", "Northern Ireland",
                              "Great Britain"]),
    "South Korea": ("KR", ["Korea", "Republic of Korea", "Korea (South)", "Korea, Republic of"]),
    "Japan": ("JP", []), "India": ("IN", []), "Canada": ("CA", []), "Australia": ("AU", []),
    "Germany": ("DE", ["Deutschland"]), "France": ("FR", []), "Italy": ("IT", ["Italia"]),
    "Spain": ("ES", ["España"]), "Portugal": ("PT", []),
    "Netherlands": ("NL", ["The Netherlands", "Holland"]), "Belgium": ("BE", []),
    "Switzerland": ("CH", []), "Austria": ("AT", []), "Sweden": ("SE", []),
    "Norway": ("NO", []), "Denmark": ("DK", []), "Finland": ("FI", []), "Iceland": ("IS", []),
    "Ireland": ("IE", ["Republic of Ireland"]), "Poland": ("PL", []),
    "Czech Republic": ("CZ", ["Czechia"]), "Slovakia": ("SK", []), "Hungary": ("HU", []),
    "Romania": ("RO", []), "Bulgaria": ("BG", []), "Greece": ("GR", []), "Croatia": ("HR", []),
    "Serbia": ("RS", []), "Slovenia": ("SI", []), "Lithuania": ("LT", []), "Latvia": ("LV", []),
    "Estonia": ("EE", []), "Ukraine": ("UA", []), "Russia": ("RU", ["Russian Federation"]),
    "Turkey": ("TR", ["Türkiye", "Turkiye"]), "Israel": ("IL", []), "Iran": ("IR", [
        "Islamic Republic of Iran"]), "Iraq": ("IQ", []), "Saudi Arabia": ("SA", ["KSA"]),
    "United Arab Emirates": ("AE", ["UAE"]), "Qatar": ("QA", []), "Kuwait": ("KW", []),
    "Jordan": ("JO", []), "Lebanon": ("LB", []), "Egypt": ("EG", []), "Oman": ("OM", []),
    "Pakistan": ("PK", []), "Bangladesh": ("BD", []), "Sri Lanka": ("LK", []), "Nepal": ("NP", []),
    "Singapore": ("SG", []), "Malaysia": ("MY", []), "Thailand": ("TH", []),
    "Vietnam": ("VN", ["Viet Nam"]), "Indonesia": ("ID", []), "Philippines": ("PH", []),
    "New Zealand": ("NZ", []), "Brazil": ("BR", ["Brasil"]), "Mexico": ("MX", ["México"]),
    "Argentina": ("AR", []), "Chile": ("CL", []), "Colombia": ("CO", []), "Peru": ("PE", []),
    "South Africa": ("ZA", []), "Nigeria": ("NG", []), "Ethiopia": ("ET", []), "Kenya": ("KE", []),
    "Morocco": ("MA", []), "Tunisia": ("TN", []), "Algeria": ("DZ", []), "Ghana": ("GH", []),
    "Cyprus": ("CY", []), "Luxembourg": ("LU", []), "Kazakhstan": ("KZ", []),
}
CODE_TO_NAME = {code: name for name, (code, _) in COUNTRIES.items()}

# Fallbacks for affiliations that omit the country.
US_STATES = ["Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut",
             "Delaware", "Florida", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas",
             "Kentucky", "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan",
             "Minnesota", "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada",
             "New Hampshire", "New Jersey", "New Mexico", "New York", "North Carolina",
             "North Dakota", "Ohio", "Oklahoma", "Oregon", "Pennsylvania", "Rhode Island",
             "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont",
             "Virginia", "Washington", "West Virginia", "Wisconsin", "Wyoming"]
CHINA_PLACES = ["Beijing", "Shanghai", "Guangzhou", "Shenzhen", "Wuhan", "Chengdu", "Hangzhou",
                "Nanjing", "Tianjin", "Chongqing", "Xi'an", "Changsha", "Zhengzhou", "Jinan",
                "Shenyang", "Harbin", "Suzhou", "Qingdao", "Kunming", "Fuzhou", "Hefei",
                "Guangdong", "Zhejiang", "Jiangsu", "Sichuan", "Hubei", "Hunan", "Shandong",
                "Henan", "Fujian", "Liaoning", "Yunnan", "Guangxi", "Shanxi", "Shaanxi",
                "Hebei", "Anhui", "Jiangxi", "Jilin", "Heilongjiang", "Guizhou", "Xinjiang"]


def _pattern(aliases):
    alts = sorted(aliases, key=len, reverse=True)
    return re.compile(r"(?<![A-Za-z])(" + "|".join(re.escape(a) for a in alts) + r")(?![A-Za-z])",
                      re.IGNORECASE)


_ALIAS_TO_NAME = {}
for _name, (_code, _aliases) in COUNTRIES.items():
    for _a in [_name, *_aliases]:
        _ALIAS_TO_NAME[_a.lower()] = _name
_COUNTRY_RE = _pattern(_ALIAS_TO_NAME)
_US_RE = re.compile(_pattern(US_STATES).pattern + r"|\b[A-Z]{2}\s+\d{5}(-\d{4})?\b")
_CHINA_RE = _pattern(CHINA_PLACES)
_CASE_SENSITIVE = {"us", "uk", "prc", "uae", "ksa"}  # avoid matching ordinary words


def country_of(affiliation):
    """Best-guess country for one affiliation string (the last country mentioned wins)."""
    if not affiliation:
        return None
    text = re.sub(r"\S+@\S+", " ", affiliation)  # drop e-mail addresses
    hits = [m for m in _COUNTRY_RE.finditer(text)
            if (m.group(1).lower() not in _CASE_SENSITIVE or m.group(1).isupper())
            and text[max(0, m.start() - 4):m.start()].lower() != "new "]  # New Mexico
    if hits:
        return _ALIAS_TO_NAME[hits[-1].group(1).lower()]
    if _US_RE.search(text):
        return "United States"
    if _CHINA_RE.search(text):
        return "China"
    return None
