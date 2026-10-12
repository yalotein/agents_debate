# Multi-Agent Debate System - Post-Meeting Implementation Plan

**Meeting Date:** 2026-07-31
**Status:** DRAFT (Pending Confirmation)
**Owner:** Zhou Xiao

---

## 📋 Meeting Summary

This meeting confirmed the completion of core multi-agent system functionality, defined the technical approach for Feishu integration and historical data export standards, and established testing plans based on real technical reports and biomedical topics.

---

## ✅ Completed Features

| Feature | Status | Description |
|---------|--------|-------------|
| Speaker Order Randomization | ✅ Complete | Supports seed reproduction, uses timestamp when no seed |
| Memory & Citation Enhancement | ✅ Complete | "Citation" feature, preserves citation information |
| Human-in-the-Loop | ✅ Complete | Other agents auto-stop when human intervenes |
| Feishu Integration | ✅ Complete | Moderator and judge messages sent to Feishu |

---

## 🎯 Features to Implement

### Priority P0 (Core Blocking)

#### 1. Fix Message Gateway Issue
**Current Status:** Needs Verification
**Problem:** Server exception when connecting to Feishu

**Verification Steps:**
- Run complete debate test
- Confirm all messages (moderator, agents, judge) are sent to Feishu
- Confirm message format is correct

**Required Changes:**
```python
# Files modified, need test verification
- agents_debate/nodes/moderator_node.py
- agents_debate/nodes/judge_node.py
- agents_debate/orchestrator.py
- examples/feishu_debate.py
```

**Acceptance Criteria:**
- [ ] Run `python examples/feishu_debate.py` successfully
- [ ] See complete debate flow in Feishu group (moderator + agents + judge)
- [ ] All bots speak normally

---

#### 2. Export Historical Data to JSON
**Current Status:** Not Implemented
**Requirement:** Export chat history to JSON file instead of directly transmitting large text

**Design Proposal:**

```python
# New file: agents_debate/utils/export.py

class DebateExporter:
    """Debate result exporter"""

    @staticmethod
    def export_to_json(state: DebateState, output_path: str) -> str:
        """Export debate record to JSON

        Args:
            state: Debate state
            output_path: Output file path

        Returns:
            Exported file path
        """
        export_data = {
            "metadata": {
                "topic": state["topic"],
                "start_time": state.get("start_time"),
                "end_time": datetime.utcnow().isoformat(),
                "total_rounds": state["current_round"],
                "total_messages": len(state["messages"])
            },
            "agents": [
                {
                    "name": name,
                    "stance": info["stance"].value,
                    "role": info["role"],
                    "speak_count": info["speaks_count"]
                }
                for name, info in state["agents"].items()
            ],
            "messages": [
                {
                    "id": msg["id"],
                    "agent": msg["agent_name"],
                    "stance": msg.get("agent_stance"),
                    "content": msg["content"],
                    "timestamp": msg["timestamp"],
                    "round": msg["round_number"],
                    "stage": msg["stage"].value
                }
                for msg in state["messages"]
            ],
            "conclusion": {
                "content": next(
                    (msg["content"] for msg in reversed(state["messages"])
                     if msg.get("agent_name") == "Judge"),
                    None
                ),
                "consensus_level": state["termination_status"].get("consensus_level"),
                "reason": state["termination_status"].get("reason")
            }
        }

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, ensure_ascii=False, indent=2)

        return output_path
```

**Modified Files:**
- Add `agents_debate/utils/export.py`
- Modify `agents_debate/orchestrator.py` - Add export functionality
- Modify `examples/feishu_debate.py` - Auto-export results

**Acceptance Criteria:**
- [ ] JSON file auto-generated after debate ends
- [ ] JSON contains complete metadata, agent info, message history
- [ ] JSON can be parsed by other programs

---

### Priority P1 (Core Features)

#### 3. Research Report Storage Feature
**Current Status:** Partially Implemented (agents_memory exists)
**Requirement:** Agent researches and generates report before answering, ensuring intermediate process is traceable

**Design Proposal:**

```python
# New file: agents_debate/utils/research.py

class ResearchReport(BaseModel):
    """Research report structure"""
    topic: str
    researcher: str
    timestamp: str
    findings: List[str]  # Research findings
    sources: List[str]  # Citation sources
    confidence: float  # Confidence level
    raw_notes: Optional[str] = None  # Raw notes

# Modified process:
# 1. Agent receives topic
# 2. Agent conducts research first (calls tools or queries database)
# 3. Generate ResearchReport and store
# 4. Generate debate speech based on report
# 5. Cite report sources when speaking
```

**Modified Files:**
- Add `agents_debate/utils/research.py`
- Add `agents_debate/core/research_config.py`
- Modify `agents_debate/agents/debate_agent.py` - Add research step
- Modify `agents_debate/nodes/agent_node.py` - Call research process

**Acceptance Criteria:**
- [ ] Agent generates research report before speaking
- [ ] Report stored in database (agents_memory)
- [ ] Speech content cites report sources
- [ ] Intermediate research process queryable

---

#### 4. Structured Output Constraint
**Current Status:** Not Implemented
**Requirement:** Use TOML/YAML/JSON to constrain speech format, enforce "conclusion-first" structure

**Design Proposal:**

```python
# New file: agents_debate/prompts/structured.py

STRUCTURED_DEBATE_PROMPT = """
Please debate in the following structured format:

~~~toml
[[conclusion]]
statement = "Your core point (1-2 sentences)"
confidence = 0.8  # Confidence 0-1

[[arguments]]
point = "Argument 1"
evidence = ["Evidence 1", "Evidence 2"]
strength = "strong"  # strong | moderate | weak

[[arguments]]
point = "Argument 2"
evidence = ["Evidence 1"]
strength = "moderate"

[[counterarguments]]
point = "Expected rebuttal"
response = "Your response"

[[summary]]
key_takeaways = ["Key point 1", "Key point 2"]
next_focus = "Next round focus area"
~~~

Requirements:
1. **Conclusion First** - Give clear position first
2. **Clear Structure** - Use standard format to organize arguments
3. **Evidence Support** - Each argument needs evidence
4. **Anticipate Rebuttals** - Proactively respond to possible rebuttals
5. **Summary & Outlook** - Clear next step direction
"""

class StructuredDebateAgent(DebateAgent):
    """Debate agent supporting structured output"""

    def generate_response(self, state: DebateState, memory_context: str = None) -> str:
        # Use structured prompt
        response = super().generate_response(
            state,
            memory_context,
            system_prompt=STRUCTURED_DEBATE_PROMPT
        )

        # Parse and validate structure
        parsed = self._parse_structured_response(response)
        return self._format_readable_output(parsed)
```

**Modified Files:**
- Add `agents_debate/prompts/structured.py`
- Add `agents_debate/agents/structured_agent.py`
- Add configuration option `use_structured_output: bool`

**Acceptance Criteria:**
- [ ] Agent speeches follow structured format
- [ ] Can be parsed to TOML/YAML
- [ ] Conclusion first, arguments clear
- [ ] Final output has good readability

---

### Priority P2 (Testing & Documentation)

#### 5. Real Test Cases
**Current Status:** Not Prepared
**Requirement:** Kimi K3 architecture evaluation and biomedical cases

**Case 1: Kimi K3 Architecture Evaluation**

```python
# New file: examples/test_kimi_k3_debate.py

TOPIC = "Is Kimi K3 a world-class AI model architecture"

AGENTS = [
    {
        "name": "Algorithm Expert",
        "stance": "support",
        "role": "You are a model algorithm expert, focusing on Transformer architecture and MoE research",
        "focus": ["Algorithm breakthrough", "Architecture innovation", "Training efficiency"]
    },
    {
        "name": "Inference Expert",
        "stance": "neutral",
        "role": "You are an inference performance expert, concerned with model inference speed and cost",
        "focus": ["Inference performance", "Operator optimization", "Cost-effectiveness"]
    },
    {
        "name": "Product User",
        "stance": "neutral",
        "role": "You are a heavy user, concerned with long-text capability and actual experience",
        "focus": ["Long-text capability", "User experience", "Scenario adaptation"]
    },
    {
        "name": "Skeptic",
        "stance": "oppose",
        "role": "You are a conservative analyst, questioning over-marketing",
        "focus": ["Risk assessment", "Comparative analysis", "Limitations"]
    }
]

# Background: Kimi latest technical report
BACKGROUND_DOCS = [
    "https://.../kimi_k3_tech_report.pdf",  # Need to provide actual document
    "Kimi K3 uses 1.6M MoE architecture...",
    "Supports 200K context length..."
]
```

**Case 2: Biomedical Debate**

```python
# New file: examples/test_biotech_debate.py

TOPIC = "Can IL11 and IL6 pathway drug design solve human immune aging"

TEAMS = {
    "Pro": [
        {
            "name": "Immunologist",
            "role": "Focusing on IL11/IL6 pathway research",
            "stance": "support"
        },
        {
            "name": "Drug Development Expert",
            "role": "Concerned with antibody drug clinical prospects",
            "stance": "support"
        }
    ],
    "Con": [
        {
            "name": "Clinical Doctor",
            "role": "Concerned with side effects and clinical practicality",
            "stance": "oppose"
        },
        {
            "name": "Pathologist",
            "role": "Questions single-pathway solution",
            "stance": "oppose"
        }
    ]
}

BACKGROUND_DOCS = [
    "Nature: IL11 signalling...",
    "Cell: IL6 pathway...",
    "Clinical data: Immune aging related indicators..."
]
```

**Modified Files:**
- Add `examples/test_kimi_k3_debate.py`
- Add `examples/test_biotech_debate.py`
- Prepare background documents (need user to provide)

**Acceptance Criteria:**
- [ ] Both cases can run successfully
- [ ] Generate structured output
- [ ] Generate JSON export file
- [ ] Research reports correctly stored

---

#### 6. README Documentation
**Current Status:** Basic README exists
**Requirement:** Hot topic research examples and screenshots

**Document Structure:**

```markdown
# Agents Debate - Multi-Agent Debate System

## Introduction
...

## Quick Start
...

## 🎯 Hot Topic Research Examples

### Example 1: Kimi K3 Architecture Evaluation
[Screenshot: Debate process]
[Screenshot: Structured output]
[JSON export example]

### Example 2: Biomedical Debate
[Screenshot: Debate process]
...

## Features
...

## Configuration Guide
...

## API Documentation
...
```

**Modified Files:**
- Update `README.md`
- Add `docs/examples/kimi_k3_case.md`
- Add `docs/examples/biotech_case.md`
- Prepare screenshots

**Acceptance Criteria:**
- [ ] README includes hot topic examples
- [ ] Clear screenshot displays
- [ ] Code examples directly runnable
- [ ] Installation steps clear

---

## 📅 Implementation Timeline

| Phase | Task | Estimated Time | Owner |
|-------|------|----------------|-------|
| **Week 1** | | | |
| Day 1-2 | Verify Feishu integration, fix Gateway issue | 2 days | Zhou Xiao |
| Day 3-4 | Implement JSON export feature | 2 days | Zhou Xiao |
| Day 5 | Research report storage feature design | 1 day | Zhou Xiao |
| **Week 2** | | | |
| Day 1-3 | Research report storage implementation | 3 days | Zhou Xiao |
| Day 4-5 | Structured output implementation | 2 days | Zhou Xiao |
| **Week 3** | | | |
| Day 1-2 | Real case testing | 2 days | Zhou Xiao |
| Day 3-4 | README documentation | 2 days | Zhou Xiao |
| Day 5 | Code review (Frank) | 1 day | Frank |

---

## 🔧 Technical Solution Description

### Data Persistence Architecture

```
┌─────────────────────────────────────────────────────┐
│                   Debate Orchestrator                │
└────────────┬────────────────────────────────────────┘
             │
    ┌────────┴────────┐
    │                 │
    ▼                 ▼
┌─────────┐      ┌──────────┐
│ Export  │      │ Research │
│   JSON  │      │   DB     │
└─────────┘      └──────────┘
```

### Message Flow

```
1. Agent Receive Topic
       │
       ▼
2. Generate Research Report (Store to DB)
       │
       ▼
3. Generate Structured Response
       │
       ▼
4. Send to Feishu (if configured)
       │
       ▼
5. Store in Debate History
       │
       ▼
6. Export to JSON (end of debate)
```

---

## ❓ Questions to Confirm

1. **Research Report Data Source**: Does agents_memory need to extend existing schema?
2. **Background Document Input**: Is Kimi K3 technical report ready? What format is needed?
3. **Screenshot Tool**: What tool to use for generating debate process screenshots?
4. **Code Review Time**: When will Frank do code review?

---

## ✅ Acceptance Checklist

### Functionality Acceptance
- [ ] Feishu integration fully working
- [ ] JSON export feature working
- [ ] Research reports correctly stored
- [ ] Structured output meets requirements
- [ ] Two real cases run successfully

### Documentation Acceptance
- [ ] README includes examples
- [ ] Code comments complete
- [ ] API documentation updated
- [ ] Screenshots clearly displayed

### Quality Acceptance
- [ ] Code review passed
- [ ] Test coverage adequate
- [ ] No known bugs
- [ ] Performance meets requirements

---

## 📝 Change Log

| Date | Change | Owner |
|------|--------|-------|
| 2026-07-31 | Create implementation plan | Zhou Xiao |

---

**Next Step:** Please confirm if this plan meets expectations, then begin item-by-item implementation after confirmation.

Related: [[apps/agents_debate/docs/plans/post_meeting_completion_report|post-meeting completion report]], [[apps/agents_debate/docs/plans/feat_hitl_feishu_integration|HITL and Feishu integration plan]]
