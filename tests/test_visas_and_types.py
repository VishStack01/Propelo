"""Visa and job-type rules for Australia, Germany and Italy, and postings in five languages. The lines are real or close to real ones."""

import pytest

from propelo import countries, gates, sponsors, tags
from propelo.scan import remote_from


@pytest.mark.parametrize("line", [
    "We sponsor the Skills in Demand visa for the right person.", "482 visa sponsorship available for experienced nurses.", "Subclass 186 nomination may be considered after two years.",
    "We provide support with your EU Blue Card.", "We offer visa sponsorship.", "Unterstützung beim Visum, falls erforderlich", "Wir bieten Hilfe bei der Beantragung der Blauen Karte.",
    "Offriamo assistenza completa per il nulla osta e il permesso di soggiorno.", "Visumsponsoring mogelijk", "Nous proposons une prise en charge de votre visa."])
def test_a_posting_that_offers_a_visa_in_its_own_words(line):
    got = sponsors.sponsorship(f"About the role. {line} Apply today.")
    assert got.get("status") == "offers" and got["quote"]


@pytest.mark.parametrize("line", [
    "482 visa sponsorship is not available.", "Kein Visa-Sponsoring.", "Non offriamo sponsorizzazione per il visto.", "You must have full working rights in Australia; sponsorship is not available.",
    "Must be an Australian citizen or permanent resident.", "Only Australian citizens or permanent residents only"])
def test_a_posting_that_says_no(line):
    assert sponsors.sponsorship(f"About the role. {line} Apply today.").get("status") == "no"


@pytest.mark.parametrize("line", [
    "Applicants on a 482 visa are welcome to apply.", "Experience with Blue Card applications is a plus for this HR role.", "We offer relocation support.", "The fire drill is on floor 186.",
    "Knowledge of the nulla osta process."])
def test_a_visa_only_named_is_not_an_offer(line):
    """Nor is relocation help: the pasted plan asked for it to count as sponsorship, but it says nothing about a visa."""
    assert sponsors.sponsorship(f"About the role. {line} Apply today.") == {}


def test_pay_against_the_2027_minimums():
    de = lambda t: sponsors.visa_facts("X", "Berlin, Germany", t).get("deSalary", {})  # noqa: E731
    assert de("Salary €53,100 a year")["status"] == "blue-card" and de("Salary €53,099 a year")["status"] == "lower" and de("Salary €48,108 a year")["status"] == "below"
    assert de("€4,500 gross per month")["amount"] == 54_000
    it = lambda t: sponsors.visa_facts("X", "Milan, Italy", t).get("itSalary", {})  # noqa: E731
    assert it("RAL €36.500")["status"] == "blue-card" and it("RAL €30.000")["status"] == "below"
    au = lambda t: sponsors.visa_facts("X", "Sydney, Australia", t).get("auSalary", {})  # noqa: E731
    assert au("Salary AUD 79,423 plus super")["status"] == "core" and au("Package $150k - $160k a year + super")["status"] == "specialist"
    assert au("Salary: AUD 50,000–65,000 per year")["status"] == "below" and au("We gave $50,000 in grants last year to local charities and schools") == {}
    assert au("USA-based roles only: the annual base salary is $124,000 USD") == {} and "A$" not in sponsors.label({"auSalary": au("Base salary $95,000 a year")})
    assert au("Base salary $65,000 a year") == {}                # US dollars perhaps: no ground to call it too low
    assert "deSalary" not in sponsors.visa_facts("X", "Paris, France", "Salary €60,000")
    for v in (sponsors.visa_facts("X", "Berlin, Germany", "Salary €60,000"), sponsors.visa_facts("X", "Milan, Italy", "€60.000"), sponsors.visa_facts("X", "Sydney, Australia", "AUD 90,000 salary")):
        assert "minimum" in sponsors.label(v)


def test_a_range_is_read_to_its_top_whatever_the_dash_and_extras_are_not_pay():
    assert sponsors.euro_salary("€28.000—€35.000 EUR")["amount"] == 35_000 and sponsors.uk_salary_line("£35,000—£45,000")["amount"] == 45_000
    assert sponsors.euro_salary("You'll receive €965 annual learning & development and €580 annual fitness budget") == {}
    assert sponsors.euro_salary("A €1,000 home office budget. Salary: €60,000 a year")["amount"] == 60_000


def test_pay_under_the_australian_minimum_rules_a_role_out_and_under_a_blue_card_does_not():
    from propelo import feed
    from propelo.models import Job
    s = feed.settings_from_dashboard({"targetRoles": ["Nurse"], "homeCountry": "US", "needsSponsorship": True, "places": ["Australia", "Germany"], "workAbroad": True})
    ask = lambda place, text: gates.gate_sponsorship(Job(company="X", title="Nurse", url="https://x.test", source="t", location=place, work_mode="onsite", description=text), "local", s)  # noqa: E731
    low, blue = ask("Sydney, Australia", "Salary AUD 60,000 a year"), ask("Berlin, Germany", "Salary €40,000 a year")
    assert not low.passed and "Skills in Demand" in low.value and blue.passed and "other work visas may still fit" in blue.value


@pytest.mark.parametrize("title, text, field, want", [
    ("Stage - Strategy & Operations (H/F)", "", "", "Internship"), ("Tirocinio Marketing", "", "", "Internship"), ("Praktikant (m/w/d) Vertrieb", "", "", "Internship"),
    ("Stage Manager", "", "", "Full-time"), ("Werkstudent (m/w/d) Einkauf", "", "", "Part-time"), ("Addetto vendite - tempo parziale", "", "", "Part-time"),
    ("Cashier", "", "PART_TIME", "Part-time"), ("Engineer", "", "FullTime", "Full-time"), ("Engineer", "", "Contractor", "Contract"), ("Contabile", "", "Tempo determinato", "Contract"),
    ("Contabile", "", "Tempo indeterminato", "Full-time"), ("Nurse", "20 hrs/week at our clinic", "", "Part-time"), ("Nurse", "40 hours per week", "", "Full-time"),
    ("Verkäufer (m/w/d) Vollzeit/Teilzeit", "", "", "Full-time"), ("Analyst", "We offer part-time study support", "Full-time", "Full-time"), ("Kaufmann", "", "Contractual", "Full-time")])
def test_the_job_type(title, text, field, want):
    assert tags.job_type(title, text, field) == want


def test_relocation_is_its_own_tag():
    assert tags.perks("We offer a relocation allowance.") == ["Relocation"] and tags.perks("Relocation is provided.") == ["Relocation"] and tags.perks("Umzugshilfe") == ["Relocation"]
    assert tags.perks("We cannot offer relocation assistance.") == [] and tags.perks("Relocation is not available.") == []


def test_who_a_remote_role_is_open_to():
    assert remote_from({"scope": "worldwide"}, "Remote") == {"kind": "anywhere"}
    assert remote_from({"scope": "us"}, "Remote - US Only") == {"kind": "countries", "countries": ["US"]}
    assert remote_from({"scope": "country"}, "Remote - Italy")["countries"] == ["IT"] and remote_from({"scope": "europe"}, "Remote - Europe") == {"kind": "region", "region": "europe"}
    assert remote_from({"scope": ""}, "Remote") == {"kind": "not stated"}


def test_a_country_code_before_the_town():
    assert countries.resolve("NL - Boxmeer") == {"NL"} and countries.resolve("GB Gloucester") == {"GB"} and countries.resolve("POL - Wrocław") == {"PL"}
    assert countries.resolve("GBR-Remote; USA-NC-Remote") == {"GB", "US"} and countries.resolve("SG - Singapore, UK - London") >= {"SG", "GB"}
    assert countries.resolve("CO Greenwood Village") == set() and "IT" not in countries.resolve("IT - Helpdesk")
