"""Structured Debate Prompts

Provides structured output templates for debate agents.
Enforces "conclusion-first" format with clear argument structure.
"""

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


def parse_structured_response(response: str, format_type: str = "yaml") -> dict:
    """Parse structured response

    Args:
        response: Agent response text
        format_type: Format type (yaml, toml, json)

    Returns:
        Parsed dictionary, None if parsing fails
    """
    import json

    # Extract code block content
    if "```" in response:
        # Find code block start and end
        start = response.find("```") + 3
        end = response.rfind("```")
        content = response[start:end].strip()

        # Remove format identifier (like "yaml", "toml", "json")
        if content.startswith(("yaml", "toml", "json")):
            content = content.split("\n", 1)[1].strip()
    else:
        content = response.strip()

    try:
        if format_type == "json":
            return json.loads(content)
        elif format_type == "yaml":
            import yaml

            return yaml.safe_load(content)
        elif format_type == "toml":
            import toml

            return toml.loads(content)
    except Exception as e:
        print(f"Warning: Failed to parse structured response: {e}")
        return None

    return None


def format_structured_output(parsed: dict, format_type: str = "readable") -> str:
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

        return yaml.dump(parsed, allow_unicode=True, default_flow_style=False)

    elif format_type == "toml":
        import toml

        return toml.dumps(parsed)

    elif format_type == "json":
        import json

        return json.dumps(parsed, ensure_ascii=False, indent=2)

    return str(parsed)
