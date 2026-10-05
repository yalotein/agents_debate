# Resource Citation System

## Overview

The resource citation system enables debate agents to provide explicit, structured references to sources including academic papers, clinical trials, datasets, and other resources.

## Features

- **Automatic Resource Extraction**: Parses citations from agent responses
- **Bounded Existence Checks**: Shared per-debate HEAD probes (one-byte ranged-GET fallback, 5s timeout, at most 8 requests per debate) set `verified` when the URL resolves; `AGENTS_DEBATE_CITATION_CHECK=0` disables them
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

### Inline Citations

```
According to Cook et al., 2024, Nature, DOI: 10.1038/s41586-024-12345-6, IL11 inhibition shows promise.
See also arXiv:2401.12345 for additional evidence.
```

### Structured Resource List (Preferred)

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
    "verified": false,            # True only when a fetch confirmed existence (HTTP < 400)
    "format_valid": true,         # The URL/DOI/ID matches its expected shape
    "confidence": 0.8              # Source reliability (0-1)
}
```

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
from agents_debate.core.state import (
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
from agents_debate.agents.debate_agent import DebateAgent

# DebateAgent.generate_response() now returns:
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
