# Resource Citation System

## Overview

The resource citation system enables debate agents to provide explicit, structured references to sources including academic papers, clinical trials, datasets, and other resources.

## Features

- **Automatic Resource Extraction**: Parses citations from agent responses
- **Bounded URL Response Checks**: HEAD probes (one-byte ranged-GET fallback, 5s timeout, at most 4 requests per speech, the sources of the speech footer's claims and replies first) set `verified` to `true` when the locator's URL answers below 400 and `false` when it answers 400 or more; it stays `null` ("not checked") when the speech's budget was spent or the probe hit a network error. `AGENTS_DEBATE_CITATION_CHECK=0` disables them. The footer sources' own states (`cited`, `reachable`, `grounded`, `contradicted`) are described in [api.md](api.md). This is not a check of the cited content, source quality, or factual claim.
- **Destination Safety**: Probes reject non-public IP destinations, validate each redirect manually (maximum five), and ignore ambient proxy environment variables. DNS results are checked before each request but are not pinned to the socket connection; deployments where DNS can be adversarial should disable probes with `AGENTS_DEBATE_CITATION_CHECK=0` until a pinned-resolution transport is used.
- **DOI Validation**: Validates DOI format (10.xxxx/xxxxx)
- **URL Validation**: Checks URL format
- **Structured Export**: Resources are included in JSON exports with full metadata
- **Resource Aggregation**: Collects and categorizes all resources across the debate
- **Agent Attribution**: Tracks which agents cited which resources

## Resource Types

| Type | Description | Example |
|------|-------------|---------|
| `paper` | Academic journal article | Nature, Science, Cell |
| `article` | News or magazine article | NYT, The Atlantic |
| `book` | Book publication | Academic texts |
| `preprint` | Preprint server | arXiv, bioRxiv |
| `clinical_trial` | Clinical trial registration | NCTxxxxxxxx |
| `data` | Dataset | Kaggle, UCI |
| `report` | Report | Government, industry |
| `patent` | Patent filing | USPTO, WIPO |
| `url` | Generic web resource | Any URL |

## How Agents Should Cite Resources

A debater lists every source it cites in the `sources` of its speech footer (speech contract v2, `agents_debate/protocol/footer.py`): `{"url": "https://...", "title": "..."}`, with a claim or reply pointing at them by position. Resources are extracted from the speech as the seat sent it, prose and footer, so a DOI, arXiv id, PMID, NCT number or URL in either is found. The formats below are what the extractor reads; debaters are no longer asked for a references list.

### Inline Citations

```
According to Cook et al., 2024, Nature, DOI: 10.1038/s41586-024-12345-6, IL11 inhibition shows promise.
See also arXiv:2401.12345 for additional evidence.
```

### Structured Resource List

```
**References:**
1. Type: paper
   Title: IL11 inhibition reverses aging
   Authors: Cook, J., Smith, A.
   Year: 2024
   Journal: Nature
   DOI: 10.1038/s41586-024-12345-6
   Relevance: Core evidence for IL11 effects

2. Type: clinical_trial
   Title: IL11 Inhibition in Age-Related Diseases
   URL: https://clinicaltrials.gov/ct2/show/NCT12345678
   Relevance: Ongoing phase 2 trial
```

Structured resource blocks accept the canonical Type values in the resource
data model, including clinical_trial. A Snippet field is retained as the
resource's relevance text; it is not treated as proof that the source exists.

## Resource Data Structure

```python
{
    "type": "paper",              # Resource type
    "title": "Paper title",       # Title
    "authors": ["Author One"],    # Author list
    "year": 2024,                 # Publication year
    "journal": "Nature",          # Journal (for papers)
    "url": "https://...",         # URL link
    "doi": "10.xxx/xxx",          # DOI (for papers)
    "relevance": "How used",      # Relevance description
    "verified": false,            # true: the URL answered below 400; false: 400 or more; null: not checked
    "format_valid": true,         # The URL/DOI/ID matches its expected shape
    "confidence": 0.8              # Source reliability (0-1)
}
```

The checker does not send a locator marked format-invalid to the existence
probe, and an HTTP success response cannot promote it to verified. A
well-formed DOI can still be unresolved (format-valid but unverified) until a
probe confirms existence.

### Status semantics

| UI status | Meaning | Does not mean |
|---|---|---|
| Green / `verified: true` | The HTTP URL check received a successful response | The page supports the citation, the DOI metadata matches, or the cited claim is true |
| Amber / `format_valid: true`, `verified` false or null | The locator passed a shape check, but was not confirmed by the bounded URL check: it answered 400 or more (`false`), or was not checked (`null`: over the speech's budget or a network error; `false` also when checks are disabled) | That the URL is reachable |
| Red / `format_valid: false` | The locator failed the supported format check | A network probe was attempted |

These fields are exported as machine-readable values without localized
display strings. Consumers should preserve this distinction and must not
present `verified` as factual verification. See the [Chinese status reference](resource_citations_zh.md).

### Search activity in the live view

For CLI-backed agents, the live view separately reports whether web search was
disabled, could not be confirmed, failed, returned no source links, or returned
source links. These statuses are based on provider tool events. An observed
search call does not mean its results were cited, and returned links do not mean
the source content supports a claim. Citation URL checks remain separate from
search activity and do not verify factual accuracy.

## JSON Export Structure

```json
{
  "metadata": { ... },
  "agents": [ ... ],
  "messages": [
    {
      "id": "...",
      "agent": "Agent Name",
      "content": "...",
      "resources": [
        {
          "type": "paper",
          "title": "...",
          "authors": [...],
          "year": 2024,
          "url": "https://...",
          "verified": true,
          "format_valid": true,
          "confidence": 0.8
        }
      ]
    }
  ],
  "resources": {
    "total_count": 5,
    "by_type": {
      "paper": [...],
      "clinical_trial": [...]
    },
    "all_resources": [...]
  }
}
```

## API Reference

### Core Functions

```python
from agents_debate.citations.resources import (
    validate_doi,
    validate_url,
    extract_resources_from_text,
    parse_resource_block,
    format_resource_citation
)

# Validate formats
validate_doi("10.1038/s41586-024-12345-6")  # True
validate_url("https://doi.org/...")  # True

# Extract from text
resources = extract_resources_from_text(text)

# Parse structured block
resource = parse_resource_block(block_text)

# Format as citation
citation = format_resource_citation(resource)
```

### Agent Implementation

```python
from agents_debate.agents.provider_agent import ProviderAgent

# ProviderAgent.generate_response() returns:
# (response_text: str, resources: List[Resource])

response, resources = agent.generate_response(state)
```

## Best Practices

1. **Always cite sources** for factual claims, studies, and data
2. **Use DOIs** for academic papers when available
3. **Include relevance** to explain how the source supports the argument
4. **Verify URLs** before including them
5. **Use structured format** for better parsing and display
6. **Distinguish evidence types** (preliminary vs. peer-reviewed)

## Examples

### Scientific Debate Example

```
**References:**
1. Type: paper
   Title: IL11 inhibition reverses aging
   Authors: Cook, J. et al.
   Year: 2024
   Journal: Nature
   DOI: 10.1038/s41586-024-12345-6
   Relevance: Primary evidence showing IL11 knockout extends lifespan in mice

2. Type: clinical_trial
   Title: Anti-IL11 Antibody in Age-Related Fibrosis
   URL: https://clinicaltrials.gov/ct2/show/NCT12345678
   Relevance: Phase 1 safety data supporting translational potential
```

### Policy Debate Example

```
**References:**
1. Type: report
   Title: AI Safety and Governance
   Authors: Government Policy Office
   Year: 2023
   URL: https://policy.gov/ai-safety-report.pdf
   Relevance: Regulatory framework analysis

2. Type: data
   Title: AI Incidents Database
   URL: https://ai-incidents.org/data
   Relevance: Empirical evidence of AI-related harms
```
