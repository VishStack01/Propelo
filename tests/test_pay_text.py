"""Pay on the app's job card: the posting's own words and currency, except for a search inside India (lakhs)."""
from propelo.feed import settings_from_dashboard
from propelo.gates import gate_pay
from propelo.models import Job

US = dict(company="HeyGen", title="AI Video Artist", location="Los Angeles", url="https://x.test/1", source="greenhouse")
ABROAD = settings_from_dashboard({"homeCountry": "GB", "places": "United Kingdom, United States", "targetRoles": ["Artist"]})
INDIA = settings_from_dashboard({"homeCountry": "IN", "workAbroad": False, "targetRoles": ["Artist"]})


def _pay(s, salary):
    return gate_pay(Job(**US, salary_text=salary), s)[0].value


def test_someone_outside_india_never_sees_lakhs():
    assert _pay(ABROAD, "$60,000 - $120,000") == "$60,000–$120,000 a year"
    assert _pay(ABROAD, "") == "Not stated"


def test_a_search_inside_india_still_reads_in_lakhs():
    assert _pay(INDIA, "$60,000 - $120,000").endswith("LPA")


def test_the_floor_is_explained_in_dollars_abroad():
    s = settings_from_dashboard({"homeCountry": "GB", "places": "United States", "targetRoles": ["Artist"], "salaryFloorUsd": 90000, "salaryFloorLpa": 90000 * 88 / 1e5})
    c = gate_pay(Job(**US, salary_text="$40,000 - $50,000"), s)[0]
    assert not c.passed and "LPA" not in c.value and "$90,000 a year" in c.value, c.value
