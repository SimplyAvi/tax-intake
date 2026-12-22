"""Fake people, employers and payers. Every SSN falls in 987-65-4320..4329, which SSA reserves for advertising use."""
import random

FIRST = ["Maria", "James", "Aisha", "Wei", "Carlos", "Priya", "Daniel", "Olivia", "Mohammed", "Grace", "Tomas", "Keisha",
         "Ethan", "Sofia", "Hiroshi", "Nadia", "Lucas", "Amara", "Dmitri", "Ingrid", "Rafael", "Yuki", "Hannah", "Omar"]
MIDDLE = ["A", "B", "C", "D", "E", "J", "K", "L", "M", "R", "S", "T"]
LAST = ["Alvarez", "Brennan", "Chowdhury", "Delacroix", "Eriksen", "Fontaine", "Gallagher", "Hashemi", "Ibarra", "Jankowski",
        "Kowalczyk", "Lindqvist", "Marchetti", "Nakamura", "Okonkwo", "Petrovic", "Quintero", "Rasmussen", "Silvestri", "Tanaka"]
STREETS = ["Maple Ave", "Oak Street", "Harbor Rd", "Elm Court", "Ridge Lane", "Sunset Blvd", "Mill Pond Dr", "Cedar Way",
           "Willow Pkwy", "Birch Terrace", "Lakeview Dr", "Quarry Rd"]
CITIES = [("Albany", "NY", "12203"), ("Newark", "NJ", "07102"), ("Pittsburgh", "PA", "15213"), ("Columbus", "OH", "43215"),
          ("Hartford", "CT", "06103"), ("Richmond", "VA", "23219"), ("Austin", "TX", "78701"), ("Tampa", "FL", "33602"),
          ("Boise", "ID", "83702"), ("Madison", "WI", "53703"), ("Denver", "CO", "80203"), ("Raleigh", "NC", "27601")]
EMPLOYERS = ["Northwind Logistics LLC", "Bluestone Dental Group PC", "Cascade Software Inc", "Harborview Medical Partners",
             "Greenfield Hardware Co", "Summit Engineering LLP", "Riverbend School District", "Lakeside Restaurant Group",
             "Ironwood Staffing Inc", "Copperline Builders LLC", "Meridian Veterinary Clinic", "Tidewater Freight Corp"]
BANKS = ["First Harbor Savings Bank", "Keystone Federal Credit Union", "Granite Trust Company", "Prairie National Bank",
         "Coastal Community Bank", "Redwood Mutual Savings"]
FUNDS = ["Evergreen Dividend Income Fund", "Lighthouse Total Market Index", "Cobalt Municipal Bond Fund", "Atlas Global Equity Fund"]
BROKERS = ["Pinecrest Securities LLC", "Harbor Light Brokerage Inc", "Vantage Row Investments", "Oakmont Clearing Services"]
LENDERS = ["Summit Ridge Mortgage Co", "Heritage Home Lending LLC", "Blue Harbor Home Loans", "Cornerstone Mortgage Corp"]
PENSIONS = ["State Teachers Retirement Fund", "Ironbridge Pension Trust", "Granite 401(k) Plan Services", "Pinnacle IRA Custodian Inc"]
PAYROLL_COMPANIES = ["PayStream Solutions", "Ledgerline Payroll", "CrewPay Services", "Brightcheck Payroll"]
NO_TAX_STATES = {"TX", "FL"}
LOCALITY = {"NY": "NYC", "PA": "PITTSBURGH", "OH": "COLUMBUS"}
# The first two digits of every EIN the IRS assigns, from irs.gov "How EINs are assigned and valid EIN prefixes" (updated 04-Nov-2026),
# which leaves out 00, 07 to 09, 17 to 19, 28, 29, 49, 69, 70, 78, 79, 89, 96 and 97. Fake.ein relies on the ascending order.
EIN_PREFIXES = (1, 2, 3, 4, 5, 6, *range(10, 17), *range(20, 28), *range(30, 49), *range(50, 69), *range(71, 78), *range(80, 89),
                *range(90, 96), 98, 99)


class Fake:
    """Deterministic source of fake identities for one document."""

    def __init__(self, rng: random.Random, cities=None, me: dict | None = None):
        self.rng = rng
        self.cities = cities or CITIES
        self.me = me  # a household's one taxpayer: every document of the household names the same person

    def ssn(self) -> str:
        return f"987-65-43{self.rng.randint(20, 29)}"

    def ein(self) -> str:
        # A prefix the IRS never assigns moves up to the next one it does, rather than being drawn again: the draw stays randint(10, 99),
        # so every later value of a seed is unchanged.
        drawn = self.rng.randint(10, 99)
        prefix = next(p for p in EIN_PREFIXES if p >= drawn)
        return f"{prefix}-{self.rng.randint(1000000, 9999999)}"

    def address(self):
        city, st, zip_ = self.rng.choice(self.cities)
        street = f"{self.rng.randint(10, 9999)} {self.rng.choice(STREETS)}"
        return {"street": street, "city": city, "state": st, "zip": zip_,
                "line2": f"{city}, {st} {zip_}"}

    def person(self):
        if self.me is not None:
            return dict(self.me)
        a = self.address()
        return {"first": self.rng.choice(FIRST), "middle": self.rng.choice(MIDDLE) if self.rng.random() < 0.3 else None,
                "last": self.rng.choice(LAST), "ssn": self.ssn(), **{f"addr_{k}": v for k, v in a.items()}}

    def org(self, names):
        a = self.address()
        return {"name": self.rng.choice(names), "ein": self.ein(), "phone": f"({self.rng.randint(201, 989)}) 555-{self.rng.randint(100, 199):03d}{self.rng.randint(0, 9)}",
                **{f"addr_{k}": v for k, v in a.items()}}

    def account(self) -> str:
        return f"{self.rng.randint(10, 99)}-{self.rng.randint(100000, 999999)}"
