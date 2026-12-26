"""Invented people. Phones use the reserved 555-01xx range, emails use example domains, SSNs start with 9."""

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

from faker import Faker
from markupsafe import Markup, escape

_EN, _ES = Faker("en_US"), Faker("es_MX")
DATE_FORMATS = ["%m/%d/%Y", "%Y-%m-%d", "%b %d, %Y", "%d %b %Y", "%m/%d/%y", "%B %d, %Y"]
DRUGS = ["Metformin 500 mg", "Lisinopril 10 mg", "Atorvastatin 20 mg", "Albuterol HFA", "Sertraline 50 mg",
         "Losartan 50 mg", "Levothyroxine 75 mcg", "Amoxicillin 875 mg", "Gabapentin 300 mg", "Tiotropium 18 mcg"]
CONDITIONS = ["Type 2 diabetes", "Essential hypertension", "COPD", "Asthma", "Hypothyroidism", "Migraine",
              "Atrial fibrillation", "Major depression", "Osteoarthritis", "Hyperlipidemia", "Parkinson disease",
              "Graves disease", "Crohn disease", "Bell palsy"]
LABS = [("Hemoglobin A1c", "%", 5, 10), ("Creatinine", "mg/dL", 0.6, 2), ("Potassium", "mmol/L", 3.2, 5.5),
        ("LDL cholesterol", "mg/dL", 60, 190), ("TSH", "mIU/L", 0.3, 6), ("Hemoglobin", "g/dL", 9, 17),
        ("Sodium", "mmol/L", 130, 148), ("Glucose", "mg/dL", 70, 260), ("ALT", "U/L", 10, 80)]
VISITS = ["Follow-up", "New patient", "Annual exam", "Telehealth", "Lab review", "Vaccination", "Procedure"]
# Plainly invented, so that no screen looks like one from a real clinic.
CLINICS = ["Example Clinic", "Sample Medical Group", "Demo Family Health", "Fictional Care Center",
           "Placeholder Outpatient", "Invented Memorial", "Imaginary Pediatrics"]


def phi(label: str, text: str) -> Markup:
    """Mark text as a patient identifier. The renderer reads the exact box of each mark from the browser."""
    return Markup(f'<x-phi t="{label}">{escape(text)}</x-phi>')


@dataclass
class Person:
    rng: random.Random
    first: str = ""
    last: str = ""
    order: str = "first"
    date_format: str = "%m/%d/%Y"
    id_style: int = 0
    born: date = field(default=date(1970, 1, 1))

    @property
    def plain_name(self) -> str:
        if self.order == "last":
            return f"{self.last}, {self.first}"
        if self.order == "caps":
            return f"{self.last.upper()}, {self.first.upper()}"
        return f"{self.first} {self.last}"

    @property
    def name(self) -> Markup:
        return phi("NAME", self.plain_name)

    @property
    def first_name(self) -> Markup:
        return phi("NAME", self.first)

    @property
    def last_name(self) -> Markup:
        return phi("NAME", self.last)

    @property
    def dob(self) -> Markup:
        return phi("DATE", self.born.strftime(self.date_format))

    @property
    def age(self) -> int:
        return (date(2026, 12, 1) - self.born).days // 365

    @property
    def mrn(self) -> Markup:
        n = self.rng.randrange(10**6, 10**8)
        return phi("ID", [f"{n}", f"MRN-{n}", f"{n % 1000:03d}-{n % 9973:04d}", f"P{n}"][self.id_style])

    @property
    def ssn(self) -> Markup:
        r = self.rng
        tail = f"{r.randrange(1, 9999):04d}"
        full = f"9{r.randrange(100):02d}-{r.randrange(1, 99):02d}-{tail}"
        return phi("ID", full if r.random() < 0.6 else f"***-**-{tail}")

    @property
    def member_id(self) -> Markup:
        r = self.rng
        letters = "".join(r.choices("ABCDEFGHJKLMNPQRSTUVWXYZ", k=3))
        return phi("ID", f"{letters}{r.randrange(10**8, 10**9)}")

    @property
    def phone(self) -> Markup:
        return phi("CONTACT", plain_phone(self.rng))

    @property
    def email(self) -> Markup:
        clean = _ascii(f"{self.first}.{self.last}")
        name = self.rng.choice([clean, clean.replace(".", ""), clean[0] + clean.split(".")[1]])
        return phi("CONTACT", f"{name}{self.rng.choice(['', self.rng.randrange(99)])}@example.{self.rng.choice(['com', 'org', 'net'])}")

    @property
    def address(self) -> Markup:
        return phi("ADDRESS", f"{_EN.street_address()}, {_EN.city()}, {_EN.state_abbr()} {_EN.postcode()}")

    @property
    def street(self) -> Markup:
        return phi("ADDRESS", _EN.street_address())

    @property
    def city(self) -> Markup:
        return phi("ADDRESS", f"{_EN.city()}, {_EN.state_abbr()} {_EN.postcode()}")

    def day(self, back: int = 400, ahead: int = 0) -> Markup:
        d = date(2026, 12, 1) + timedelta(days=self.rng.randint(-back, ahead))
        return phi("DATE", d.strftime(self.date_format))


def _ascii(text: str) -> str:
    import unicodedata

    kept = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return "".join(c for c in kept if c.isalnum() or c == ".")


def plain_phone(r: random.Random) -> str:
    area, n = r.randrange(201, 989), r.randrange(100, 200)
    return r.choice(["({}) 555-0{}", "{}-555-0{}", "{}.555.0{}", "+1 {} 555 0{}"]).format(area, n)


class World:
    """Everything one screen needs. The same seed always gives the same screen."""

    def __init__(self, seed: int):
        self.rng = random.Random(seed)
        _EN.seed_instance(seed)
        _ES.seed_instance(seed)
        self.order = self.rng.choice(["first", "first", "last", "caps"])
        self.date_format = self.rng.choice(DATE_FORMATS)
        self.id_style = self.rng.randrange(4)

    def person(self) -> Person:
        f = _ES if self.rng.random() < 0.3 else _EN
        born = date(2026, 1, 1) - timedelta(days=self.rng.randrange(365, 365 * 92))
        return Person(self.rng, f.first_name(), f.last_name(), self.order, self.date_format, self.id_style, born)

    def people(self, n: int) -> list[Person]:
        return [self.person() for _ in range(n)]

    def provider(self) -> str:
        """A clinician name. It looks like a patient name and must stay readable."""
        first, last = _EN.first_name(), _EN.last_name()
        return self.rng.choice([f"Dr. {last}", f"{first} {last}, MD", f"{last}, {first} MD", f"Dr. {first} {last}",
                                f"{first} {last}, NP"])

    def lab(self) -> dict:
        name, unit, lo, hi = self.rng.choice(LABS)
        return {"name": name, "unit": unit, "value": f"{self.rng.uniform(lo, hi):.1f}",
                "range": f"{lo} - {round(hi * 0.8, 1)}", "flag": self.rng.choice(["", "", "H", "L"])}

    def pick(self, options, k: int | None = None):
        options = list(options)
        return self.rng.choice(options) if k is None else self.rng.sample(options, min(k, len(options)))

    def chance(self, p: float) -> bool:
        return self.rng.random() < p

    def num(self, lo: int, hi: int) -> int:
        return self.rng.randint(lo, hi)

    def time(self) -> str:
        return f"{self.rng.randint(7, 18)}:{self.rng.choice(['00', '15', '30', '45'])}"

    def clinic_phone(self) -> str:
        return plain_phone(self.rng)

    drugs, conditions, visits, clinics = DRUGS, CONDITIONS, VISITS, CLINICS
