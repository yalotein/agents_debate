"""Citation extraction semantics.

`verified` must mean an existence check actually ran — nothing in this
codebase fetches a link yet, so no extractor may claim verified=True. Regex
shape-checking is reported separately as `format_valid`. (Review 2026-10-04,
H-04: a fabricated arXiv id or DOI came back verified=True.)
"""

import json
from pathlib import Path

import pytest

from agents_debate.core.state import (
    MessageRole,
    ResourceType,
    create_initial_state,
    create_message,
)
from agents_debate.citations.resources import extract_resources_from_text, parse_resource_block
from agents_debate.utils.export import DebateExporter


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


@pytest.mark.parametrize(
    ("type_label", "expected"),
    [
        ("paper", ResourceType.PAPER),
        ("article", ResourceType.ARTICLE),
        ("book", ResourceType.BOOK),
        ("url", ResourceType.URL),
        ("data", ResourceType.DATA),
        ("report", ResourceType.REPORT),
        ("preprint", ResourceType.PREPRINT),
        ("patent", ResourceType.PATENT),
        ("clinical_trial", ResourceType.CLINICAL_TRIAL),
        ("clinical trial", ResourceType.CLINICAL_TRIAL),
        ("clinical", ResourceType.CLINICAL_TRIAL),
        ("trial", ResourceType.CLINICAL_TRIAL),
        ("unrecognized", ResourceType.OTHER),
    ],
)
def test_resource_block_maps_source_type_labels(type_label, expected):
    parsed = parse_resource_block(f"Type: {type_label}\nTitle: Example\n")
    assert parsed["type"] == expected


def test_resource_block_extracts_title_snippet_and_doi_locator():
    parsed = parse_resource_block(
        "Type: clinical_trial\n"
        "Title: Trial of Example Therapy\n"
        "Snippet: Phase 2 study in adults\n"
        "DOI: 10.1234/trial.2026\n"
        "URL: https://example.test/trial\n"
    )

    assert parsed["type"] == ResourceType.CLINICAL_TRIAL
    assert parsed["title"] == "Trial of Example Therapy"
    assert parsed["relevance"] == "Phase 2 study in adults"
    assert parsed["doi"] == "10.1234/trial.2026"
    assert parsed["url"] == "https://example.test/trial"
    assert parsed["verified"] is False
    assert parsed["format_valid"] is True


def test_export_deduplicates_sources_and_preserves_agent_attribution(tmp_path):
    state = create_initial_state(
        topic="source attribution",
        agents=[
            {"name": "Pro", "stance": "support", "role": "proponent"},
            {"name": "Con", "stance": "oppose", "role": "reviewer"},
        ],
        config={},
    )
    shared_by_pro = {
        "type": "paper",
        "title": "Shared study",
        "authors": ["A. Author"],
        "year": 2024,
        "url": "https://example.test/shared",
        "doi": "10.1234/shared.1",
        "verified": False,
        "format_valid": True,
        "confidence": 0.7,
    }
    shared_by_con = {**shared_by_pro, "title": "A duplicate title for the same DOI"}
    unique_by_con = {
        **shared_by_pro,
        "title": "Reviewer report",
        "url": "https://example.test/reviewer-report",
        "doi": None,
    }
    state["messages"] = [
        create_message("Pro", "I cite the shared study.", state, resources=[shared_by_pro]),
        create_message(
            "Con",
            "I cite the same study and a report.",
            state,
            resources=[shared_by_con, unique_by_con],
        ),
        create_message("Judge", "Conclusion", state, role=MessageRole.MODERATOR),
    ]

    path = DebateExporter.export_to_json(state, output_path=str(tmp_path / "sources.json"))
    exported = json.loads(Path(path).read_text(encoding="utf-8"))
    resources = exported["resources"]
    shared = next(item for item in resources["all_resources"] if item.get("doi"))
    assert resources["total_count"] == 2
    assert set(shared["cited_by"]) == {"Pro", "Con"}
    assert len([item for item in resources["all_resources"] if item.get("doi")]) == 1
    assert len(exported["messages"]) == 3
    assert exported["conclusion"]["content"] == "Conclusion"
    assert len(exported["messages"][0]["resources"]) == 1
    assert len(exported["messages"][1]["resources"]) == 2
