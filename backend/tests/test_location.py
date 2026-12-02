import pytest

from app.services.collect import filter_by_location
from app.services.location import matches_location
from app.sources import JobIn, SearchQuery


@pytest.mark.parametrize(
    "job_location, job_remote, wanted, remote, expected",
    [
        # no location typed: everything, or only remote jobs when remote is ticked
        ("Berlin, Germany", False, None, False, True),
        ("Berlin, Germany", False, "", True, False),
        ("Worldwide", True, None, True, True),
        # country matches its own name, Greek spelling, and its cities
        ("Athens, Greece", False, "Greece", False, True),
        ("Αθήνα", False, "greece", False, True),
        ("Thessaloniki", False, "Ελλάδα", False, True),
        ("Berlin, Germany", False, "Greece", False, False),
        ("San Francisco, CA", False, "Greece", False, False),
        # remote jobs: only when remote is ticked and the job is open to that place
        ("Worldwide", True, "Greece", False, False),
        ("Worldwide", True, "Greece", True, True),
        ("Europe", True, "Greece", True, True),
        ("USA only", True, "Greece", True, False),
        ("", True, "Greece", True, True),
        # a remote job stating the place itself always counts
        ("Greece", True, "Greece", False, True),
        # first place typed is the one used; whole words only
        ("Athens, Greece", False, "Athens, Greece", False, True),
        ("Thessaloniki, Greece", False, "Athens, Greece", False, False),
        ("Bruges", False, "us", False, False),
        # unknown places fall back to their own name
        ("Lisbon, Portugal", False, "Portugal", False, True),
    ],
)
def test_matches_location(job_location, job_remote, wanted, remote, expected):
    assert matches_location(job_location, job_remote, wanted, remote) is expected


def test_sources_that_search_by_place_are_trusted():
    job = JobIn(source="adzuna", external_id="1", title="Dev", company="C", url="u", location="Kentrikos Tomeas Athinon")
    q = SearchQuery(role="dev", location="Greece")
    assert filter_by_location([job], q) == []
    assert filter_by_location([job], q, source_filters=True) == [job]
