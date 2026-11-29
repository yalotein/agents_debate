# Common Pitfalls & Solutions

This document captures common mistakes made during development and their solutions.

---

## Agent Selection

### ✅ Correct Architecture

**Debate Participants (Debating Agents):**
- **Must use**: `ProviderAgent`
- **Provider**: Claude Code CLI; Codex CLI is offered only where `AD_ENABLE_CODEX=1` is set and a Codex read canary prints REFUSED on the host (ruling F35). Its read-only sandbox blocks writes, not reads, so the runner asks that canary when it starts and offers the kind only then, the service refuses a `codex` seat (`NO_RUNNER_FOR_KIND`) while no such runner is live, and the in-process `CodexProvider` asks it too, as `agents-debate seat --provider codex` does in its own process, before its first turn, refused while the canary prints other than REFUSED; a Codex CLI that is not logged in gives INCONCLUSIVE and no Codex seat runs
- **Why**: CLI-backed participants can generate a complete turn; available research tools depend on the selected CLI and its configuration

**Controller Nodes:**
- **Can use**: LLM API (via `LLMClient`)
- **Nodes**: `ModeratorNode`, `JudgeNode`
- **Why**: Simple decision-making, no tool access needed

### ❌ Incorrect Usage

**DO NOT USE for debate participants:**
- `DebateAgent` - Uses direct LLM API calls, insufficient for debate
- `FeishuDebateAgent` - Uses DebateAgent internally

**Why these are wrong:**
- No tool access during generation
- Cannot search/verify citations in real-time
- Produces hallucinated or unverified references

### Correct Configuration Example

```python
from agents_debate.agents import create_provider_agent

# ✅ CORRECT - Using Claude Code CLI (tools and permissions come from the operator, never a config)
agent = create_provider_agent(
    name="Bot_1",
    persona="AI Supporter",
    stance="support",
    provider_type="claude_code",
    provider_config={"web_search": True},
)
```

---

## Tool Permissions in Subprocess Mode

### ❌ The Problem

When calling `claude -p` (non-interactive subprocess mode), tool calls get denied:

```json
{
  "permission_denials": [
    {"tool_name": "WebSearch", "tool_use_id": "..."},
    {"tool_name": "mcp__firecrawl-mcp__*", "tool_use_id": "..."}
  ]
}
```

Claude responds with:
> "I see that search tools require permission. Let me provide my opening statement..."

### ✅ The Solution

Turn on web search, the one tool a debater gets (`--allowedTools WebSearch`):

```python
provider_config = {"web_search": True}  # the default
```

A config takes only `model`, `web_search` and `timeout`. `permission_mode`,
`allowed_tools`, `disallowed_tools` and binary paths are refused with
`ValueError` on every path (`DebateConfig`, `create_provider_agent`,
`create_provider`): tools and permissions are the operator's, never a caller's
(ruling F11). Never give a debater `Bash` or `bypassPermissions`.

---

## Interrupt Logic Timing

### ❌ The Problem

Checking for interrupts **before** calling the Provider:

```python
# WRONG - Check too early
gateway.check_interrupt()
self.provider.call_agent(...)  # 30-40 seconds pass
# New @mentions arrive during generation!
self.feishu.send_message(...)  # Sends without checking again
```

**Result**: Agent sends message even though someone else was @mentioned during generation.

### ✅ The Solution

Check for interrupts **after** generation, **before** sending to Feishu:

```python
# CORRECT - Check right before sending
result = self.provider.call_agent(...)  # Generation happens
response = result.result

# Check NOW, before sending
interrupt = gateway.check_interrupt()
if interrupt and interrupt.get("target_agent") != self.name:
    raise InterruptException(f"@mention for {target_agent}")

# Only send if no interrupt
self.feishu.send_message(...)
```

This matches the logic in `FeishuDebateAgent` and ensures:
- Messages are only sent when it's truly this agent's turn
- @mentions during generation are respected
- Ghost mode works correctly (response discarded if interrupted)

---

## Citation Verification

### ❌ Hallucinated Citations

Without tool access, agents generate fake citations:

> **Reference**: "Smith et al., 2023, Journal of Productivity"
> (This paper doesn't exist)

### ✅ Verified Citations with WebSearch

With proper tool configuration, agents search first:

```python
# Agent behavior:
1. Receive topic
2. Use WebSearch to find real sources
3. Verify sources exist
4. Format proper citations with real URLs
```

**Result**: Real citations with verifiable URLs

---

## Configuration Best Practices

### 1. Always Specify Provider Config

```python
# ✅ GOOD: model, web_search and timeout (a DebateConfig's provider_config may set no other key)
provider_config = {"web_search": True, "timeout": 180}
agent = create_provider_agent(..., provider_config=provider_config)
```

### 2. Use Structured Citation Prompts

Ensure the prompt explicitly requires:
- Real sources only
- Verification before citing
- Proper formatting (Type, Title, Authors, Year, DOI/URL, Relevance)

### 3. Test Tool Access First

```bash
# Test if tools work in subprocess mode
echo "Search for 'test'" | claude -p --permission-mode bypassPermissions --allowedTools WebSearch
```

---

## Debugging Tips

### Check if Claude Code CLI is Being Used

Look for these indicators in logs:
- Subprocess execution (`subprocess.run`)
- Provider call timing (30-40 seconds vs 3-5 seconds for API)
- Tool usage in output (`WebSearch`, `WebFetch`)

### Check for Permission Issues

Look for:
- `"permission_denials"` in JSON output
- "search tools require permission" in agent responses
- Missing citations despite instruction to use them

### Verify Interrupt Logic

Look for:
- `⚠️ @mention detected for X, aborting my speech`
- `GHOST MODE: Response completely discarded`
- Priority speaker selection (pending @mention)

---

## Task Completion Verification

### ⚠️ CRITICAL: Verify Task Completion Before Marking

**NEVER mark a task as completed until:**

1. **All code changes are implemented and tested**
   - Verify the actual code matches what was requested
   - Run tests to confirm functionality
   - Check for edge cases

2. **Expected outcomes are achieved**
   - Results match the original requirements
   - Behavior is consistent across different scenarios
   - No regressions in existing functionality

3. **Documentation is updated** (if applicable)
   - README, CLAUDE.md, or relevant docs reflect changes
   - No stale references or outdated information

### ❌ Common Mistakes

```python
# WRONG - Marking complete based on assumption
agent = create_agent(name="test")
# ❌ "Task completed!" - But agent was never tested
```

### ✅ Correct Approach

```python
# CORRECT - Full verification before marking
agent = create_agent(name="test")

# 1. Verify creation succeeded
assert agent is not None
assert agent.name == "test"

# 2. Test basic functionality
response = agent.respond("hello")
assert response is not None

# 3. Check edge cases
response_empty = agent.respond("")
# Handle appropriately...

# NOW mark as complete
```

### User Review Required

For some tasks, completion verification requires user inspection:
- UI/UX changes (visual verification needed)
- Complex integrations (end-to-end testing by user)
- Performance benchmarks (user environment verification)

**When in doubt, ask the user to verify before marking complete.**

---

## Related Files

- `agents/provider_agent.py` - Correct agent implementation
- `providers/claude_code_provider.py` - Provider with tool configuration
- `examples/run_provider_debate.py` - Working example
- `core/message_gateway.py` - The GUI's interrupt and message handling

Related: [[apps/agents_debate/docs/plans/20260807_hitl_feishu_optimization|hitl-feishu optimization plan]], [[apps/agents_debate/docs/plans/progress_summary_20260814|2026-08-14 provider migration summary]], [[apps/agents_debate/docs/learning/feishu_bot_message_issue_fix|feishu bot message fix]]
