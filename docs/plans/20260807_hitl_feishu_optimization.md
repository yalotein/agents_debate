# Human-in-the-Loop Feishu Interaction Optimization Plan

**Created:** 2026-08-07
**Status:** ✅ COMPLETED & VALIDATED (2026-08-13)
**Completed:** 2026-08-13
**Meeting Reference:** AI Debate System Feature Iteration and Interaction Optimization Seminar

---

## 📋 Executive Summary

Based on meeting notes, this week's core task is to implement "Human-in-the-Loop" Feishu interaction functionality while optimizing content output format. This plan consists of two main modules:

1. **Content & Interaction Optimization** - Streamline output, remove redundancy
2. **Human-in-the-Loop Feishu Interaction** - @mention triggers, reply handling, interrupt mechanism

**Key Milestones (2026-08-13):**
- ✅ @mention interrupt mechanism validated in real Feishu environment
- ✅ User sent `@反对者 你先` successfully triggered Bot_2 response
- ✅ LongPoll polling optimized to 1-second interval, significantly reduced detection latency
- ✅ **Reply interrupt functionality validated** - User using Feishu "reply" feature with @mention successfully triggered interrupt

---

## 🎯 Command List

| ID | Command | Description | Priority | Est. Hours | Status |
|----|---------|-------------|----------|------------|--------|
| C1 | `redesign_prompts` | Redesign prompts, remove debate flavor | P1 | 3h | ✅ Complete |
| C2 | `implement_at_trigger` | Implement @mention trigger mechanism | P0 | 4h | ✅ Complete |
| C3 | `implement_reply_handler` | Support Feishu "reply" function parsing | P0 | 3h | ✅ Complete |
| C4 | `enhance_interrupt_logic` | Optimize forced interrupt logic | P0 | 3h | ✅ Complete |
| C5 | `add_error_tolerance` | Add error tolerance mechanism | P1 | 2h | ✅ Complete |
| C6 | `integration_test` | Two-person parallel testing in Feishu group | P0 | 4h | ✅ Complete |

**Total Estimated Hours:** 19 hours

---

## 📂 Current Status Analysis

### Existing Features
- ✅ `DebateOrchestrator` - Debate orchestrator
- ✅ `FeishuProvider` / `FeishuAgent` - Feishu integration foundation
- ✅ `MessageGateway` - Interrupt handling
- ✅ Structured output (Statement-Evidence-References)
- ✅ Full process JSON recording
- ✅ **@mention interrupt mechanism** (Added 2026-08-13)

### Features to Implement
- ❌ Fact Check mechanism (future iteration)
- ❌ Agent team collaboration (future iteration)

---

## 🔧 Core Technical Implementation

### Module 1: @mention Interrupt Mechanism (C2, C4)

#### 1.1 Problem Diagnosis (2026-08-13)

**Original Problem:**
- After user sends `@反对者`, current AI still completes speech before switching
- LongPoll polling interval (3 seconds) causes detection delay
- Interrupt check timing after generation completion, user @mention ignored

**Root Cause:**
1. Interrupt check executed after `agent.generate_response()` completes
2. AI generation takes 5-10 seconds, user @mention cannot be detected during this period
3. LongPoll worst-case delay 3 seconds, compounded with detection timing issue causes response delay

#### 1.2 Solution

**File:** `agents_debate/agents/feishu_agent.py`

**Core Changes:**
```python
class InterruptException(Exception):
    """Exception raised when agent's speech should be interrupted due to @mention"""
    pass

def generate_response(self, state, memory_context=None):
    # ... generate response ...

    # CRITICAL: Check @mention before sending to Feishu
    from agents_debate.core.message_gateway import get_message_gateway
    gateway = get_message_gateway()
    if gateway:
        # Check for pending messages for other agents
        for agent_name in ["Bot_1", "Bot_2", "Bot_3"]:
            if agent_name != self.name and gateway.has_pending_messages(agent_name):
                print(f"[{self.name}] ⚠️ Pending @mention for {agent_name}, aborting")
                gateway.request_interrupt(
                    message=f"@{agent_name} was mentioned, their turn to speak",
                    source="at_trigger",
                    target_agent=agent_name
                )
                raise InterruptException(f"pending mention for {agent_name}")

        # Check interrupt flag
        interrupt = gateway.check_interrupt()
        if interrupt and interrupt.get("requested"):
            target_agent = interrupt.get("target_agent")
            if target_agent and target_agent != self.name:
                gateway.clear_interrupt()
                raise InterruptException(f"@mention for {target_agent}")

    # Send to Feishu
    self.feishu.send_message(chat_id=self.chat_id, content=response)
```

**File:** `agents_debate/nodes/agent_node.py`

**Exception Handling:**
```python
def agent_node(state: DebateState):
    try:
        result = agent.generate_response(state, memory_context=memory_context)
    except InterruptException as e:
        # @mention detected, switch speaker
        interrupt = message_gateway.check_interrupt()
        if interrupt and interrupt.get("target_agent"):
            target_agent = interrupt.get("target_agent")
            return Command(
                update={"current_speaker": target_agent},
                goto="moderator"
            )
        return Command(goto="moderator")
```

#### 1.3 LongPoll Optimization

**File:** `examples/test_mention_interrupt_live.py`

```python
# Polling interval reduced from 3 seconds to 1 second
poll_thread = threading.Thread(
    target=lambda: longpoll_client.start_polling_all(chat_id, poll_interval=1, ignore_history=False),
    daemon=True
)
```

#### 1.4 Testing Validation (2026-08-13)

**Test Scenario:**
1. Start debate, Bot_1 begins speaking
2. User sends `@反对者 你先`
3. Verify Bot_1 interrupted, Bot_2 responds

**Test Results:**
```
✅ User sent: @反对者 你先
✅ LongPoll detected @mention: [LongPoll] Mentions: ['反对者']
✅ Triggered interrupt: [MessageGateway] request_interrupt: message='@反对者 被艾特，轮到他们发言'
✅ Bot_2 started speaking
✅ Bot_2 successfully sent to Feishu: [Bot_2] ✅ Sent to Feishu successfully
```

---

## 📅 Implementation Plan

### Phase 1: Basic Optimization (Day 1) ✅
**Tasks:**
- C1: Prompt redesign (remove debate flavor)
- Basic testing validation

**Deliverables:**
- ✅ Redesigned prompts (discussion-oriented, not debate-oriented)
- ✅ Updated character settings
- ✅ Test output samples

### Phase 2: HITL Core (Day 2-3) ✅
**Tasks:**
- C2: @mention trigger mechanism
- C3: Reply message handling
- C4: Interrupt logic optimization

**Deliverables:**
- ✅ Complete @mention parsing
- ✅ Reply context passing
- ✅ Enhanced interrupt mechanism

### Phase 3: Error Tolerance & Testing (Day 4) ✅
**Tasks:**
- C5: Error tolerance mechanism
- C6: Integration testing

**Deliverables:**
- ✅ Message queue buffering
- ✅ Error recovery mechanism
- ✅ Test scripts and reports

### Phase 4: Real Environment Validation (2026-08-13) ✅
**Tasks:**
- @mention interrupt testing in Feishu group
- LongPoll polling optimization
- Response latency optimization

**Deliverables:**
- ✅ @mention real-time response validation passed
- ✅ Polling interval optimized to 1 second
- ✅ Interrupt mechanism checks before sending

---

## 🎯 Acceptance Criteria

### C1: Prompt Redesign (Remove Debate Flavor) ✅
- [x] No debate terms like "opponent", "proponent/pro-con" in output
- [x] Natural language expression, like real discussion not formal debate
- [x] Prompt itself doesn't guide debate rhetoric (design-level solution, not restriction-level)
- [x] Natural and fluid display in Feishu group

### C2: @mention Trigger ✅
- [x] @Agent correctly parsed
- [x] Current AI interrupted (detected before sending)
- [x] @mentioned Agent responds
- [x] Real Feishu environment validation passed

### C3: Reply Handling ✅
- [x] Feishu "reply" message correctly parsed
- [x] Reply context passed
- [x] Message routing correct

### C4: Interrupt Logic ✅
- [x] Human behavior immediately interrupts AI generation (detected before sending)
- [x] State correctly restored after interrupt
- [x] No state confusion
- [x] Uses InterruptException for graceful handling

### C5: Error Tolerance ✅
- [x] Message queue works normally
- [x] Timeout messages skipped
- [x] API calls with retry

### C6: Integration Testing ✅
- [x] Unit tests passed (6/6)
- [x] Flow tests passed
- [x] Feishu group interaction validation passed ✅ (2026-08-13)

---

## 📋 File Checklist

### Modified Files
1. `agents_debate/nodes/agent_node.py` - Interrupt handling optimization, added InterruptException catch
2. `agents_debate/agents/feishu_agent.py` - Check @mention before sending, added InterruptException
3. `agents_debate/prompts/moderator_prompt.py` - Streamlined prompts
4. `agents_debate/utils/display.py` - Streamlined output functions
5. `agents_debate/core/config.py` - Added OutputConfig
6. `agents_debate/providers/feishu_provider.py` - @mention and reply parsing
7. `agents_debate/server/webhook_server.py` - Message routing and queuing
8. `agents_debate/core/message_gateway.py` - Enhanced interrupt mechanism
9. `examples/test_mention_interrupt_live.py` - LongPoll polling interval optimization

### New Files
1. `examples/test_hitl_integration.py` - HITL test script
2. `tests/test_hitl_integration.py` - Integration tests

---

## ⚠️ Risks & Considerations

### Risks
| Risk | Impact | Mitigation | Status |
|------|--------|------------|--------|
| Feishu API changes | Medium | Abstract API layer, version locking | ✅ Mitigated |
| Interrupt timing issues | High | Check before sending, use lock protection | ✅ Resolved |
| Message queue overflow | Low | Monitor queue size, process timely | ✅ Mitigated |
| LongPoll delay | Medium | Optimize to 1-second polling, check before sending | ✅ Resolved |

### Considerations
1. ✅ All Feishu-related features tested in real environment
2. ✅ Interrupt mechanism checks before sending, resolved timing issues
3. ✅ Error tolerance should not mask real errors

---

## 📝 Future Planning

### Medium to Long-term Tasks (Not in scope this week)
1. **Fact Check Integration** (Week 2)
   - Integrate external fact-check API
   - Automatically verify argument authenticity
   - Solve current content fabrication issues

2. **Agent Team Collaboration** (Week 3)
   - Define roles (research retriever, first debater, second debater)
   - Implement team collaboration logic

---

## 🔗 References

- [Feishu Bot Development Documentation](https://open.feishu.cn/document/ukTMukTMukTM/uUTNz4SN1MjLU1zM)
- [LangGraph Interrupt Mechanism](https://langchain-ai.github.io/langgraph/how-tos/interruption/)
- [agents_debate Architecture Overview](../architecture.md)
- [Feishu Setup Guide](../feishu_setup_guide.md)

---

## 📊 Implementation Summary

**Completed:** 2026-08-13

### Completed Features

1. **C1: Prompt Optimization** ✅
   - Rewrote all system prompts, removed debate-oriented language
   - Adopted natural expressions like "discussion", "share perspectives"
   - Added persona-based prompt system

2. **C2: @mention Trigger Mechanism** ✅
   - `FeishuBotProvider.parse_at_mentions()` - Supports text and rich text parsing
   - `webhook_server.py` - @routing logic, supports bot_name_mapping
   - `MessageGateway` - Message queuing and interrupt requests

3. **C3: Reply Context Parsing** ✅
   - `_parse_reply_context()` - Parse parent_id and parent_message
   - Supports thread replies and direct replies
   - **2026-08-13: Feishu "reply" feature validation passed - @mention in reply successfully triggered interrupt**

4. **C4: Interrupt Logic Enhancement** ✅
   - `MessageGateway` interrupt source tracking
   - `agent_node.py` Priority speaker handling
   - `moderator_node.py` Priority speaker selection logic
   - **2026-08-13: Added pre-send detection mechanism**

5. **C5: Error Tolerance** ✅
   - Message queue with size limit (maxsize=50)
   - Timeout message filtering (max_age_seconds=3600)
   - API call exponential backoff retry (max_retries=3)

6. **C6: Integration Testing** ✅
   - `examples/test_hitl_integration.py` - All 6 unit tests passed
   - `examples/test_mention_interrupt.py` - Flow tests passed
   - **2026-08-13: Real Feishu environment validation passed**
   - **2026-08-13: Reply interrupt functionality validation passed**

### Technical Highlights

1. **Dual Mapping System**: Supports bidirectional mapping of internal names (Bot_1) and display names (支持者)
2. **Thread Safety**: Uses `threading.Lock` to protect shared state
3. **Modular Design**: @mention, reply, interrupt mechanisms independently testable
4. **2026-08-13 Added**: Pre-send detection mechanism ensures real-time @mention response
5. **2026-08-13 Added**: Reply interrupt functionality, @mention in Feishu "reply" successfully triggers interrupt

### Core Fixes (2026-08-13)

**Problem:** After user sends @mention, current AI still completes speech before switching

**Solution:**
1. Check @mention before sending to Feishu in `feishu_agent.py`'s `generate_response()`
2. Use `InterruptException` to gracefully abort current speech
3. Catch exception in `agent_node.py` and switch speaker
4. LongPoll polling interval optimized from 3 seconds to 1 second

**Validation Results:**

**Direct @mention:**
```
User sent: @反对者 你先
↓
LongPoll detected: [LongPoll] Mentions: ['反对者']
↓
Triggered interrupt: [MessageGateway] request_interrupt
↓
Bot_1 pre-send detection: [Bot_1] ⚠️ Pending @mention for Bot_2
↓
Bot_1 aborts speech, switches to Bot_2
↓
Bot_2 responds: [Bot_2] ✅ Sent to Feishu successfully
```

**Reply @mention:**
```
User uses Feishu "reply" feature, @反对者 in reply to continue
↓
LongPoll detects @mention in reply message
↓
Trigger interrupt and switch to Bot_2
↓
Bot_2 responds: ✅ Success
```

### Test Commands

```bash
# Unit tests
python examples/test_hitl_integration.py

# Flow tests
python examples/test_mention_interrupt.py

# Feishu group live test
python examples/test_mention_interrupt_live.py
```

---

**Last Updated:** 2026-08-13
**Completed By:** Zhou Xiao
**Reviewed By:** Ji Ding
**Status:** ✅ COMPLETED & VALIDATED

Related: [[apps/agents_debate/docs/learning/common_pitfalls|common pitfalls]], [[apps/agents_debate/docs/learning/feishu_bot_message_issue_fix|feishu bot message fix]], [[apps/agents_debate/docs/plans/20260818_weekly_plan_frontend_rag_open_source|2026-08-18 weekly plan]]
