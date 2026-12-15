"""Structured data check: does the page tell machines its facts directly?

Structured data (also called schema) is hidden, machine-readable facts in a page,
written in one of two common formats:

- JSON-LD:   <script type="application/ld+json">{"@type": "Dentist", "name": ...}</script>
- Microdata: <div itemscope itemtype="https://schema.org/Dentist"><span itemprop="name">...

We look for:
- FAQ schema (FAQPage): question-and-answer pairs AI tools can quote directly.
  (Google shows FAQ rich results only for some sites now, but AI tools still read it.)
- Business schema (Organization / LocalBusiness and types like Dentist, Restaurant):
  the name, address, phone, opening hours and website, with no guessing.
- Person schema (Person, or a ProfilePage about a person): for personal sites and
  portfolios, the person's name, role, profile links (sameAs) and photo. Only a person who
  is the page's main subject counts, not an article's author or a company's founder.
- Broken JSON-LD blocks: typing mistakes that make a block unreadable.

Items can point to each other by "@id" instead of repeating themselves: a FAQPage's
questions are often just {"@id": "#question-1"}, with the real question elsewhere on the
page (Yoast and Rank Math, the common WordPress SEO plugins, do this). We follow those
links, so such FAQs count like any other.

JSON-LD is read one block at a time by our own code, because extruct drops *every*
JSON-LD block if just one is broken. Microdata is read with extruct.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, field

import extruct
from bs4 import BeautifulSoup

from app.parser import clean_text

# Organization, LocalBusiness and their common, more specific types.
BUSINESS_TYPES = {
    "Organization", "Corporation", "NGO", "OnlineBusiness", "OnlineStore",
    "LocalBusiness", "ProfessionalService", "Store", "FoodEstablishment",
    "Restaurant", "CafeOrCoffeeShop", "Bakery", "BarOrPub", "FastFoodRestaurant",
    "MedicalOrganization", "MedicalBusiness", "MedicalClinic", "Hospital",
    "Dentist", "Physician", "Pharmacy", "Optician", "VeterinaryCare",
    "HealthAndBeautyBusiness", "BeautySalon", "HairSalon", "DaySpa", "NailSalon",
    "ExerciseGym", "SportsActivityLocation", "EducationalOrganization", "School",
    "CollegeOrUniversity", "Preschool", "ChildCare", "LegalService", "Attorney",
    "AccountingService", "FinancialService", "InsuranceAgency", "BankOrCreditUnion",
    "RealEstateAgent", "TravelAgency", "LodgingBusiness", "Hotel", "AutomotiveBusiness",
    "AutoRepair", "HomeAndConstructionBusiness", "Plumber", "Electrician",
    "GeneralContractor", "ClothingStore", "ElectronicsStore", "FurnitureStore",
    "GroceryStore", "JewelryStore",
}  # fmt: skip

# The details AI tools need to describe a business correctly.
BUSINESS_FIELDS = ("name", "address", "telephone", "opening_hours", "url")
# Types that usually have no shop to visit, so no address or opening hours are expected.
NON_LOCAL_TYPES = {"Organization", "Corporation", "NGO", "OnlineBusiness", "OnlineStore"}
# Online businesses may be reached by phone, email or a contact point: any one is enough.
ONLINE_FIELDS = ("name", "contact", "url")


@dataclass
class FaqItem:
    question: str
    answer: str


@dataclass
class BusinessInfo:
    type: str  # e.g. "Dentist"
    name: str = ""
    address: str = ""
    telephone: str = ""
    opening_hours: str = ""
    url: str = ""
    email: str = ""
    contact_point: bool = False  # has a ContactPoint (support/sales phone or email)

    @property
    def contact(self) -> str:
        """Any way to reach the business: phone, email or a ContactPoint."""
        if self.telephone or self.email:
            return self.telephone or self.email
        return "listed (contactPoint)" if self.contact_point else ""

    @property
    def is_local(self) -> bool:
        """A place customers visit (Dentist, Restaurant...), not an online-only business."""
        return self.type not in NON_LOCAL_TYPES

    @property
    def relevant_fields(self) -> tuple[str, ...]:
        return BUSINESS_FIELDS if self.is_local else ONLINE_FIELDS

    @property
    def missing_fields(self) -> list[str]:
        return [f for f in self.relevant_fields if not getattr(self, f)]

    @property
    def completeness(self) -> float:
        """Share of the relevant details that are filled in: 0.0 to 1.0."""
        return 1 - len(self.missing_fields) / len(self.relevant_fields)


@dataclass
class PersonInfo:
    name: str = ""
    job_title: str = ""
    same_as: list[str] = field(default_factory=list)  # profile links: LinkedIn, GitHub...
    image: str = ""
    url: str = ""


@dataclass
class StructuredDataReport:
    types: list[str] = field(default_factory=list)  # top-level schema types found on the page
    broken_json_ld_blocks: int = 0
    faq: list[FaqItem] = field(default_factory=list)
    business: BusinessInfo | None = None
    person: PersonInfo | None = None

    @property
    def has_faq(self) -> bool:
        return bool(self.faq)

    @property
    def has_business(self) -> bool:
        return self.business is not None


def check_structured_data(html: str, url: str) -> StructuredDataReport:
    """Find FAQ and business schema in one page's HTML. Never raises on bad input."""
    top_items, broken = _read_json_ld(html)
    top_items += _read_microdata(html, url)

    report = StructuredDataReport(broken_json_ld_blocks=broken)
    for item in top_items:
        for type_name in _types(item):
            if type_name not in report.types:
                report.types.append(type_name)

    all_items = [found for item in top_items for found in _walk(item)]
    by_id = _id_index(top_items)
    for item in all_items:
        if "FAQPage" in _types(item):
            report.faq += _faq_items(item, by_id)

    businesses = [_business_info(i) for i in all_items if BUSINESS_TYPES & set(_types(i))]
    if businesses:
        # If there are several, keep the one with the most details filled in.
        report.business = max(businesses, key=lambda b: b.completeness)

    people = [_person_info(p) for p in _main_people(top_items, by_id)]
    if people:
        report.person = max(people, key=lambda p: bool(p.name) + bool(p.job_title) + len(p.same_as))
    return report


def _main_people(top_items: list[dict], by_id: dict[str, dict]) -> list[dict]:
    """Person items that are a page's main subject: top-level, or a ProfilePage's subject."""
    found = []
    for item in top_items:
        types = _types(item)
        if "Person" in types:
            found.append(item)
        if "ProfilePage" in types:
            for key in ("mainEntity", "about"):
                found += [
                    p
                    for p in (_resolve(v, by_id) for v in _as_list(item.get(key)))
                    if isinstance(p, dict) and "Person" in _types(p)
                ]
    return found


def _person_info(item: dict) -> PersonInfo:
    return PersonInfo(
        name=_text(item.get("name")),
        job_title=_text(item.get("jobTitle")),
        same_as=[s for s in (_text(v) for v in _as_list(item.get("sameAs"))) if s],
        image=_image(item.get("image")),
        url=_text(item.get("url")),
    )


def _image(value) -> str:
    """A photo link: plain text, or an ImageObject with a url inside."""
    if isinstance(value, list):
        return next((i for i in (_image(v) for v in value) if i), "")
    if isinstance(value, dict):
        return _text(value.get("url") or value.get("contentUrl"))
    return _text(value)


# ---------- reading the two formats ----------


def _read_json_ld(html: str) -> tuple[list[dict], int]:
    """Top-level JSON-LD items, plus how many blocks were broken."""
    soup = BeautifulSoup(html, "html.parser")
    items: list[dict] = []
    broken = 0
    for script in soup.find_all("script", type=lambda t: t and t.lower() == "application/ld+json"):
        raw = script.string or script.get_text()
        if not raw.strip():
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            broken += 1
            continue
        for item in data if isinstance(data, list) else [data]:
            if not isinstance(item, dict):
                continue
            # "@graph" is a list of several items packed into one block.
            if isinstance(item.get("@graph"), list):
                items += [g for g in item["@graph"] if isinstance(g, dict)]
            else:
                items.append(item)
    return items, broken


def _read_microdata(html: str, url: str) -> list[dict]:
    try:
        data = extruct.extract(html, base_url=url, syntaxes=["microdata"], uniform=True)
    except Exception:  # extruct can fail on very broken HTML; microdata is a bonus
        return []
    return [i for i in data.get("microdata", []) if isinstance(i, dict)]


# ---------- helpers ----------


def _types(item: dict) -> list[str]:
    """'@type' as a list of short names: 'https://schema.org/Dentist' -> 'Dentist'."""
    raw = item.get("@type", [])
    values = raw if isinstance(raw, list) else [raw]
    return [str(v).rstrip("/").rsplit("/", 1)[-1] for v in values if v]


def _walk(value) -> Iterator[dict]:
    """Every item with an @type, including ones nested inside other items."""
    if isinstance(value, dict):
        if "@type" in value:
            yield value
        for child in value.values():
            yield from _walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child)


def _text(value) -> str:
    """Plain text from a schema value, which may be text, a list or a nested item."""
    if isinstance(value, list):
        return next((t for t in (_text(v) for v in value) if t), "")
    if isinstance(value, dict):
        return _text(value.get("@value") or value.get("text") or value.get("name") or "")
    if value is None:
        return ""
    text = str(value)
    if "<" in text:  # answers often contain HTML like <p> or <a>; keep only the words
        text = BeautifulSoup(text, "html.parser").get_text(" ")
    return clean_text(text)


def _id_index(top_items: list[dict]) -> dict[str, dict]:
    """Every full item that has an "@id", so {"@id": "..."} links can be followed."""
    index: dict[str, dict] = {}
    for top in top_items:
        for item in _walk_all(top):
            item_id = item.get("@id")
            if isinstance(item_id, str) and len(item) > 1:  # more than just the link itself
                index.setdefault(item_id, item)
    return index


def _walk_all(value) -> Iterator[dict]:
    """Every dict, with or without @type (a full item may leave @type out)."""
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _walk_all(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_all(child)


def _resolve(value, by_id: dict[str, dict]):
    """{"@id": "#q1"} -> the full item with that @id (if the page has it)."""
    if isinstance(value, dict) and set(value) == {"@id"}:
        return by_id.get(str(value["@id"]), value)
    return value


def _as_list(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _faq_items(faq_page: dict, by_id: dict[str, dict]) -> list[FaqItem]:
    items = []
    for question in _as_list(faq_page.get("mainEntity")):
        question = _resolve(question, by_id)
        if not isinstance(question, dict):
            continue
        q = _text(question.get("name"))
        a = _text(_resolve(question.get("acceptedAnswer"), by_id))
        if q and a:  # a question without an answer is no use to AI tools
            items.append(FaqItem(question=q, answer=a))
    return items


def _address(value) -> str:
    """A PostalAddress item becomes one line: '12 MG Road, Vijayawada, 520010, IN'."""
    if isinstance(value, list):
        return next((a for a in (_address(v) for v in value) if a), "")
    if isinstance(value, dict):
        parts = [
            _text(value.get(key))
            for key in (
                "streetAddress",
                "addressLocality",
                "addressRegion",
                "postalCode",
                "addressCountry",
            )
        ]
        return ", ".join(p for p in parts if p)
    return _text(value)


def _opening_hours(item: dict) -> str:
    hours = [_text(h) for h in _as_list(item.get("openingHours"))]
    if any(hours):
        return "; ".join(h for h in hours if h)
    if item.get("openingHoursSpecification"):
        return "listed (openingHoursSpecification)"
    return ""


def _business_info(item: dict) -> BusinessInfo:
    known = [t for t in _types(item) if t in BUSINESS_TYPES]
    # Prefer the most specific type: "Dentist" tells more than "LocalBusiness".
    specific = [t for t in known if t not in ("Organization", "LocalBusiness")]
    return BusinessInfo(
        type=(specific or known)[0],
        name=_text(item.get("name")),
        address=_address(item.get("address")),
        telephone=_text(item.get("telephone")),
        opening_hours=_opening_hours(item),
        url=_text(item.get("url")),
        email=_text(item.get("email")).removeprefix("mailto:"),
        contact_point=bool(item.get("contactPoint")),
    )
