"""Citation extraction semantics.

`verified` must mean an existence check actually ran — nothing in this
codebase fetches a link yet, so no extractor may claim verified=True. Regex
shape-checking is reported separately as `format_valid`. (Review 2026-10-04,
H-04: a fabricated arXiv id or DOI came back verified=True.)
"""

from agents_debate.core.state import (
    extract_resources_from_text,
    parse_resource_block,
)


def _by_title(resources, fragment):
    return next(r for r in resources if fragment in r["title"])


def test_doi_match_is_not_verified_but_format_valid():
    resources = extract_resources_from_text("See DOI: 10.1038/s41586-024-99999-x for details.")
    paper = _by_title(resources, "DOI")
    assert paper["doi"] == "10.1038/s41586-024-99999-x"
    assert paper["verified"] is False
    assert paper["format_valid"] is True


def test_fabricated_but_well_formed_doi_claims_nothing():
    # Shape-checking cannot detect fabrication — that is exactly why
    # verified stays False: 10.9999/fake.999 is regex-valid but unfetched.
    resources = extract_resources_from_text("Best paper ever (DOI: 10.9999/fake.999).")
    paper = _by_title(resources, "DOI")
    assert paper["verified"] is False
    assert paper["format_valid"] is True


def test_malformed_doi_is_not_extracted_at_all():
    # The extractor's DOI regex needs 4-9 registrant digits, so a malformed
    # DOI yields no resource rather than a flagged one.
    resources = extract_resources_from_text("Bad ref (DOI: 10.99/short).")
    assert resources == []


def test_arxiv_match_is_not_verified_but_format_valid():
    resources = extract_resources_from_text("Preprint at https://arxiv.org/abs/9999.99999.")
    preprint = _by_title(resources, "arXiv")
    assert preprint["verified"] is False
    assert preprint["format_valid"] is True


def test_pmid_and_nct_matches_are_not_verified():
    resources = extract_resources_from_text("Evidence: PMID: 99999999 and NCT99999999.")
    assert _by_title(resources, "PubMed")["verified"] is False
    assert _by_title(resources, "PubMed")["format_valid"] is True
    assert _by_title(resources, "Clinical Trial")["verified"] is False
    assert _by_title(resources, "Clinical Trial")["format_valid"] is True


def test_plain_url_is_not_verified_but_format_valid():
    resources = extract_resources_from_text("Read https://example.com/report now.")
    url_resource = _by_title(resources, "example.com")
    assert url_resource["verified"] is False
    assert url_resource["format_valid"] is True


def test_resource_block_reports_format_not_existence():
    block = "Type: paper\nTitle: t\nDOI: 10.99/short\n"
    parsed = parse_resource_block(block)
    assert parsed["verified"] is False
    assert parsed["format_valid"] is False
