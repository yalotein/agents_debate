"""Resources cited in a speech: DOI and URL checks, extraction, parsing, formatting."""

import re
from typing import List

from agents_debate.core.state import Resource, ResourceType


def validate_doi(doi: str) -> bool:
    """Validate DOI format"""
    if not doi:
        return False
    # DOI pattern: starts with 10. followed by publisher ID and content
    doi_pattern = r"^10\.\d{4,9}/[^\s]+$"
    return bool(re.match(doi_pattern, doi.strip()))


def validate_url(url: str) -> bool:
    """Validate URL format"""
    if not url:
        return False
    url_pattern = r"^https?://[^\s]+$"
    return bool(re.match(url_pattern, url.strip()))


def extract_resources_from_text(text: str) -> List[Resource]:
    """Extract resource citations from text content

    Looks for patterns like:
    - [Author et al., Year, Journal]
    - (DOI: 10.xxx/xxx)
    - https://arxiv.org/abs/xxx
    - PMID: xxxxxxx

    Args:
        text: Text content to parse

    Returns:
        List of Resource objects
    """
    resources = []

    # Pattern 1: DOI pattern
    doi_pattern = r"(?:DOI|doi):\s*(10\.\d{4,9}/[^\s,;\)]+)"
    for match in re.finditer(doi_pattern, text):
        doi = match.group(1)
        resources.append(
            Resource(
                type=ResourceType.PAPER,
                title="Paper with DOI",
                url=f"https://doi.org/{doi}",
                doi=doi,
                verified=False,  # extraction claims no existence; the M5.2 checker may set it later
                format_valid=validate_doi(doi),
                confidence=0.8,
            )
        )

    # Pattern 2: ArXiv preprint
    arxiv_pattern = r"(?:https?://)?arxiv\.org/abs/(\d+\.\d+)"
    for match in re.finditer(arxiv_pattern, text):
        arxiv_id = match.group(1)
        resources.append(
            Resource(
                type=ResourceType.PREPRINT,
                title=f"arXiv preprint {arxiv_id}",
                url=f"https://arxiv.org/abs/{arxiv_id}",
                verified=False,
                format_valid=True,
                confidence=0.7,
            )
        )

    # Pattern 3: PMID
    pmid_pattern = r"(?:PMID|pmid):\s*(\d+)"
    for match in re.finditer(pmid_pattern, text):
        pmid = match.group(1)
        resources.append(
            Resource(
                type=ResourceType.ARTICLE,
                title=f"PubMed article {pmid}",
                url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}",
                verified=False,
                format_valid=True,
                confidence=0.8,
            )
        )

    # Pattern 4: Clinical trial (NCT number)
    trial_pattern = r"(?:NCT|nct)(\d{8})"
    for match in re.finditer(trial_pattern, text):
        nct_id = f"NCT{match.group(1)}"
        resources.append(
            Resource(
                type=ResourceType.CLINICAL_TRIAL,
                title=f"Clinical Trial {nct_id}",
                url=f"https://clinicaltrials.gov/ct2/show/{nct_id}",
                verified=False,
                format_valid=True,
                confidence=0.8,
            )
        )

    # Pattern 5: HTTP/HTTPS URLs (general)
    # ASCII link characters only (RFC 3986, without , ; ( ) that end a link in
    # prose), so a Chinese full stop or the next clause never joins the link.
    link_chars = r"[A-Za-z0-9\-._~:/?#\[\]@!$&'*+=%]"
    url_pattern = rf"https?://{link_chars}+(?:\.[a-z]{{2,}})(?:/{link_chars}*)?"
    for match in re.finditer(url_pattern, text):
        url = match.group(0).rstrip(".,;:!?*")
        # Skip if already captured by other patterns
        if any(r.get("url") == url for r in resources):
            continue
        resources.append(
            Resource(
                type=ResourceType.URL,
                title=url,
                url=url,
                verified=False,
                format_valid=validate_url(url),
                confidence=0.6,
            )
        )

    return resources


def parse_resource_block(block: str) -> Resource:
    """Parse a structured resource block

    Expected format:
    ```
    Type: paper
    Title: IL11 inhibition reverses aging
    Authors: Cook et al.
    Year: 2024
    Journal: Nature
    DOI: 10.1038/s41586-024-12345-6
    Relevance: Core evidence
    ```

    Args:
        block: Resource block text

    Returns:
        Resource object
    """
    lines = block.strip().split("\n")
    data = {}

    for line in lines:
        if ":" in line:
            key, value = line.split(":", 1)
            data[key.strip().lower()] = value.strip()

    # Determine resource type
    type_str = data.get("type", "paper").lower()
    type_map = {
        "paper": ResourceType.PAPER,
        "article": ResourceType.ARTICLE,
        "book": ResourceType.BOOK,
        "url": ResourceType.URL,
        "data": ResourceType.DATA,
        "report": ResourceType.REPORT,
        "preprint": ResourceType.PREPRINT,
        "patent": ResourceType.PATENT,
        "clinical_trial": ResourceType.CLINICAL_TRIAL,
        "clinical trial": ResourceType.CLINICAL_TRIAL,
        "clinical": ResourceType.CLINICAL_TRIAL,
        "trial": ResourceType.CLINICAL_TRIAL,
    }
    resource_type = type_map.get(type_str, ResourceType.OTHER)

    # Parse authors if present
    authors = None
    if "authors" in data:
        authors = [a.strip() for a in data["authors"].split(",")]

    # Parse year
    year = None
    if "year" in data:
        try:
            year = int(data["year"])
        except ValueError:
            pass

    # Get DOI or URL
    doi = data.get("doi")
    url = data.get("url") or data.get("link")
    if doi and not url:
        url = f"https://doi.org/{doi}"

    # Shape-check only; existence is never claimed without a fetch. DOI is
    # the stronger identifier: when present it decides, so a malformed DOI is
    # not laundered by the fallback https://doi.org/ URL being well-formed.
    if doi:
        format_valid = validate_doi(doi)
    elif url:
        format_valid = validate_url(url)
    else:
        format_valid = False

    return Resource(
        type=resource_type,
        title=data.get("title", "Untitled"),
        authors=authors,
        year=year,
        journal=data.get("journal") or data.get("publication"),
        url=url,
        doi=doi,
        relevance=data.get("relevance") or data.get("description") or data.get("snippet"),
        verified=False,
        format_valid=format_valid,
        confidence=0.8,  # Default confidence for explicitly provided resources
    )


def format_resource_citation(resource: Resource) -> str:
    """Format resource as citation text

    Args:
        resource: Resource object

    Returns:
        Formatted citation string
    """
    parts = []

    # Authors
    authors = resource.get("authors")
    if authors:
        authors_str = ", ".join(authors[:3])  # Limit to 3 authors
        if len(authors) > 3:
            authors_str += " et al."
        parts.append(authors_str)

    # Year
    if resource.get("year"):
        parts.append(f"({resource['year']})")

    # Title
    if resource.get("title"):
        parts.append(f'"{resource["title"]}"')

    # Journal for papers
    journal = resource.get("journal")
    if journal and resource.get("type") == ResourceType.PAPER:
        parts.append(journal)

    # URL or DOI
    if resource.get("doi"):
        parts.append(f"DOI: {resource['doi']}")
    elif resource.get("url"):
        parts.append(f"URL: {resource['url']}")

    return ". ".join(parts) if parts else "Unknown resource"
