"""Structured Debate Prompts

Provides structured output templates for debate agents.
Enforces "conclusion-first" format with clear argument structure.
"""

import re
from typing import Any, Dict, Optional

MAX_STRUCTURED_RESPONSE_CHARS = 1_048_576
MAX_STRUCTURED_NESTING = 64

# Structured debate prompt template - TOML format
STRUCTURED_DEBATE_PROMPT_TOML = """
Please make your debate statement in the following TOML format. **Important: Strictly follow the format, do not add extra text.**

```toml
[conclusion]
statement = "Your core viewpoint (1-2 sentences, clearly state your stance)"
confidence = 0.8  # Confidence 0-1

[[arguments]]
point = "Argument 1: Clearly state your first main argument"
evidence = ["evidence1", "evidence2"]  # Evidence supporting this argument
strength = "strong"  # strong | moderate | weak

[[arguments]]
point = "Argument 2: Clearly state your second main argument"
evidence = ["evidence1"]
strength = "moderate"

[[counterarguments]]
point = "Expected counterargument"
response = "Your response to the counterargument"

[[summary]]
key_takeaways = ["point1", "point2"]  # Summary of your core viewpoints
next_focus = "Your focus for the next round"
```

**Requirements:**
1. **Conclusion First** - State clear stance in the first part
2. **Clear Structure** - Strictly follow TOML format
3. **Evidence Support** - Each argument needs specific evidence
4. **Anticipate Rebuttal** - Proactively address possible counterarguments
5. **Summary & Outlook** - Clarify next focus

**Format Instructions:**
- Use `=` to assign strings
- Use `[]` for arrays
- Use `[[ ]]` for tables (array elements)
- Strings can be enclosed in double quotes
- Numbers written directly, no quotes needed
"""

# Structured debate prompt template - YAML format (more concise)
STRUCTURED_DEBATE_PROMPT_YAML = """
Please make your debate statement in the following YAML format. **Important: Strictly follow the format, do not add extra text.**

```yaml
conclusion:
  statement: "Your core viewpoint (1-2 sentences, clearly state your stance)"
  confidence: 0.8

arguments:
  - point: "Argument 1: Clearly state your first main argument"
    evidence:
      - "evidence1"
      - "evidence2"
    strength: strong

  - point: "Argument 2: Clearly state your second main argument"
    evidence:
      - "evidence1"
    strength: moderate

counterarguments:
  - point: "Expected counterargument"
    response: "Your response to the counterargument"

summary:
  key_takeaways:
    - "point1"
    - "point2"
  next_focus: "Your focus for the next round"
```

**Requirements:**
1. **Conclusion First** - State clear stance in the first part
2. **Clear Structure** - Strictly follow YAML format
3. **Evidence Support** - Each argument needs specific evidence
4. **Anticipate Rebuttal** - Proactively address possible counterarguments
5. **Summary & Outlook** - Clarify next focus
"""

# Structured debate prompt template - Simplified JSON format
STRUCTURED_DEBATE_PROMPT_JSON = """
Please make your debate statement in the following JSON format. **Important: Strictly follow the format, do not add extra text.**

```json
{
  "conclusion": {
    "statement": "Your core viewpoint (1-2 sentences, clearly state your stance)",
    "confidence": 0.8
  },
  "arguments": [
    {
      "point": "Argument 1: Clearly state your first main argument",
      "evidence": ["evidence1", "evidence2"],
      "strength": "strong"
    },
    {
      "point": "Argument 2: Clearly state your second main argument",
      "evidence": ["evidence1"],
      "strength": "moderate"
    }
  ],
  "counterarguments": [
    {
      "point": "Expected counterargument",
      "response": "Your response to the counterargument"
    }
  ],
  "summary": {
    "key_takeaways": ["point1", "point2"],
    "next_focus": "Your focus for the next round"
  }
}
```

**Requirements:**
1. **Conclusion First** - State clear stance in the first part
2. **Clear Structure** - Strictly follow JSON format
3. **Evidence Support** - Each argument needs specific evidence
4. **Anticipate Rebuttal** - Proactively address possible counterarguments
5. **Summary & Outlook** - Clarify next focus
"""

# Stage-specific structured prompts
STRUCTURED_PROMPT_BY_STAGE = {
    "opening": """
Please make a structured opening statement, focusing on:
1. Your core stance on the topic
2. Main arguments supporting your stance (2-3 points)
3. Your basic framework for this debate

Format requirement: Use structured format (TOML/YAML), conclusion first.
""",
    "rebuttal": """
Please make a structured rebuttal statement:
1. Response to opposing viewpoints
2. Reinforce your own arguments
3. Point out deficiencies in opposing arguments

Format requirement: Use structured format (TOML/YAML), address opponents in counterarguments section.
""",
    "counter": """
Please make a structured counter/rebuttal statement:
1. Rebuttal to opposing viewpoints
2. New arguments supporting your stance
3. Analyze differences between both viewpoints

Format requirement: Use structured format (TOML/YAML), specific rebuttals in counterarguments section.
""",
    "additional": """
Please make a structured additional arguments statement:
1. New arguments or perspectives
2. Analysis of current debate progress
3. Clarify your points not fully addressed

Format requirement: Use structured format (TOML/YAML), add new arguments in arguments section.
""",
    "closing": """
Please make a structured closing statement:
1. Summarize your core stance and arguments
2. Address key controversies in this debate
3. Reiterate your final conclusion

Format requirement: Use structured format (TOML/YAML), summary section is your closing focus.
""",
}


def get_structured_prompt(stage: str = "opening", format_type: str = "yaml") -> str:
    """Get structured debate prompt

    Args:
        stage: Debate stage (opening, rebuttal, counter, additional, closing)
        format_type: Format type (yaml, toml, json)

    Returns:
        Complete structured prompt
    """
    # Select base template
    if format_type == "yaml":
        base_prompt = STRUCTURED_DEBATE_PROMPT_YAML
    elif format_type == "toml":
        base_prompt = STRUCTURED_DEBATE_PROMPT_TOML
    elif format_type == "json":
        base_prompt = STRUCTURED_DEBATE_PROMPT_JSON
    else:
        base_prompt = STRUCTURED_DEBATE_PROMPT_YAML  # Default YAML

    # Add stage-specific guidance
    stage_prompt = STRUCTURED_PROMPT_BY_STAGE.get(stage, "")

    return base_prompt + "\n" + stage_prompt


def _as_object(value: Any) -> Optional[Dict[str, Any]]:
    """Accept only object roots for the structured debate contract."""
    if not isinstance(value, dict) or not _within_nesting_limit(value):
        return None
    return value


def _within_nesting_limit(value: Any) -> bool:
    """Reject excessively deep or cyclic parsed container graphs."""
    heights: Dict[int, int] = {}
    active: set[int] = set()

    def measure(node: Any, depth: int) -> Optional[int]:
        if not isinstance(node, (dict, list)):
            return 0
        if depth > MAX_STRUCTURED_NESTING:
            return None

        identity = id(node)
        if identity in active:
            return None
        if identity in heights:
            height = heights[identity]
            return height if depth + height - 1 <= MAX_STRUCTURED_NESTING else None

        active.add(identity)
        children = node.values() if isinstance(node, dict) else node
        child_heights = [measure(child, depth + 1) for child in children]
        active.remove(identity)
        if any(height is None for height in child_heights):
            return None

        height = 1 + max((height for height in child_heights if height is not None), default=0)
        heights[identity] = height
        return height if depth + height - 1 <= MAX_STRUCTURED_NESTING else None

    return measure(value, 1) is not None


def _parse_structured_candidate(content: str, format_type: str) -> Optional[Dict[str, Any]]:
    """Parse one candidate without allowing YAML object constructors."""
    import json

    content = content.strip()
    try:
        if format_type == "json":
            return _as_object(json.loads(content))
        if format_type == "yaml":
            import yaml

            return _as_object(yaml.safe_load(content))
        if format_type == "toml":
            import toml

            return _as_object(toml.loads(content))
    except Exception:
        return None
    return None


def parse_structured_response(response: str, format_type: str = "yaml") -> Optional[Dict[str, Any]]:
    """Parse structured response

    Args:
        response: Agent response text
        format_type: Format type (yaml, toml, json)

    Returns:
        Parsed dictionary, None if parsing fails
    """
    if format_type not in {"json", "yaml", "toml"}:
        return None
    if not isinstance(response, str) or len(response) > MAX_STRUCTURED_RESPONSE_CHARS:
        print("Warning: Failed to parse structured response")
        return None

    # A response can contain explanatory prose and more than one fenced block.
    # Parse individual blocks from last to first so a final answer wins over an
    # earlier example, and never concatenate unrelated fences into one document.
    fenced_blocks = re.findall(r"```([A-Za-z0-9_-]*)[^\S\r\n]*\r?\n?(.*?)```", response, re.DOTALL)
    candidates: list[str] = []
    if fenced_blocks:
        expected_labels = {format_type, "yml"} if format_type == "yaml" else {format_type}
        for label, body in reversed(fenced_blocks):
            normalized_label = label.lower()
            if normalized_label and normalized_label not in expected_labels:
                continue
            candidates.append(body)
    else:
        candidates.append(response)

    for candidate in candidates:
        parsed = _parse_structured_candidate(candidate, format_type)
        if parsed is not None:
            return parsed

    print("Warning: Failed to parse structured response")
    return None


def format_structured_output(parsed: Dict[str, Any], format_type: str = "readable") -> str:
    """Format parsed structured data into readable text

    Args:
        parsed: Parsed dictionary
        format_type: Output format (readable, yaml, toml, json)

    Returns:
        Formatted text
    """
    if format_type == "readable":
        # Convert to readable text
        lines = []

        # Conclusion section
        conclusion = parsed.get("conclusion", {})
        lines.append(f"**Core Stance**: {conclusion.get('statement', 'N/A')}")
        lines.append(f"**Confidence**: {conclusion.get('confidence', 0):.0%}")
        lines.append("")

        # Arguments section
        arguments = parsed.get("arguments", [])
        if arguments:
            lines.append("**Main Arguments:**")
            for i, arg in enumerate(arguments, 1):
                lines.append(f"{i}. {arg.get('point', 'N/A')}")
                evidence = arg.get("evidence", [])
                if evidence:
                    lines.append("   Evidence:")
                    for ev in evidence[:2]:  # Show only first two
                        lines.append(f"   - {ev}")
                lines.append(f"   Strength: {arg.get('strength', 'N/A')}")
            lines.append("")

        # Counterarguments section
        counterarguments = parsed.get("counterarguments", [])
        if counterarguments:
            lines.append("**Expected Rebuttals & Responses:**")
            for ca in counterarguments:
                lines.append(f"- Rebuttal: {ca.get('point', 'N/A')}")
                lines.append(f"  Response: {ca.get('response', 'N/A')}")
            lines.append("")

        # Summary section
        summary = parsed.get("summary", {})
        if summary:
            lines.append("**Summary Points:**")
            takeaways = summary.get("key_takeaways", [])
            for tk in takeaways:
                lines.append(f"- {tk}")
            next_focus = summary.get("next_focus")
            if next_focus:
                lines.append(f"\n**Next Focus**: {next_focus}")

        return "\n".join(lines)

    elif format_type == "yaml":
        import yaml

        output = yaml.dump(parsed, allow_unicode=True, default_flow_style=False)
        if not isinstance(output, str):
            raise TypeError("YAML serializer did not return text")
        return output

    elif format_type == "toml":
        import toml

        output = toml.dumps(parsed)
        if not isinstance(output, str):
            raise TypeError("TOML serializer did not return text")
        return output

    elif format_type == "json":
        import json

        return json.dumps(parsed, ensure_ascii=False, indent=2)

    return str(parsed)
