# Human-in-the-Loop & Feishu Integration Implementation Plan

**Created:** 2026-07-29
**Status:** DRAFT (Pending Review)
**Meeting Reference:** Multi-Agent Debate System Architecture and Feishu Integration Review

> **Historical proposal, not an operational setup guide.** Some examples and
> requirements below were superseded by the implementation. Follow the current
> [Feishu setup guide](../feishu_setup_guide.md) and
> [permissions/security notes](../../FEISHU_PERMISSIONS.md) for real deployments;
> never copy example credential values into a live configuration.

---

## Executive Summary

This plan implements four key features based on the meeting feedback:
1. **Shuffle Speaker Order** - Randomize speaker order per round
2. **Enhanced Memory** - Shared memory for citations and fact-checking
3. **Human-in-the-Loop** - Pause/resume debate with human intervention
4. **Feishu Integration** - Multi-agent bot integration with Feishu groups

---

## 1. Shuffle Speaker Order

### Current State
- In `state.py:create_initial_state()`, `agent_order` is fixed by stance: supporters → neutrals → opposers
- In `moderator_node.py:_select_next_speaker()`, speakers are selected sequentially from `agent_order`
- No mechanism exists to randomize order between rounds

### Proposed Changes

#### 1.1 Add Configuration Parameter
**File:** `agents_debate/core/config.py`

```python
class DebateConfig(BaseModel):
    # ... existing fields ...
    shuffle_speakers: bool = Field(
        default=False,
        description="Randomize speaker order each round (reduces order bias)"
    )
    shuffle_seed: Optional[int] = Field(
        default=None,
        description="Random seed for reproducibility (None = truly random)"
    )
```

#### 1.2 Modify State Creation
**File:** `agents_debate/core/state.py`

Add new field to `DebateState`:
```python
class DebateState(TypedDict):
    # ... existing fields ...
    original_agent_order: List[str]  # Store initial order
    shuffle_history: List[Dict[str, Any]]  # Track order changes per round
```

#### 1.3 Implement Shuffle Logic
**File:** `agents_debate/nodes/moderator_node.py`

Add method to `ModeratorNode`:
```python
def _maybe_shuffle_order(self, state: DebateState) -> List[str]:
    """Shuffle agent order if config enabled and new round started"""
    config = state["config"]
    current_round = state["current_round"]

    if not config.get("shuffle_speakers", False):
        return state["agent_order"]

    # Only shuffle at round boundary (first speaker of new round)
    # Check if we're at round start
    messages = state["messages"]
    speakers_this_round = set(
        msg["agent_name"] for msg in messages
        if msg["round_number"] == current_round
    )

    if len(speakers_this_round) > 0:
        # Mid-round, don't shuffle
        return state["agent_order"]

    # New round - shuffle!
    import random
    import time

    # Use timestamp for better randomness when shuffle_seed is not set
    # If shuffle_seed is provided, use seed + current_round for reproducibility
    seed = config.get("shuffle_seed")
    if seed is not None:
        # Reproducible mode: use seed + round number
        random.seed(seed + current_round)
    else:
        # True random mode: use current timestamp (nanoseconds if available)
        random.seed(time.time_ns() if hasattr(time, 'time_ns') else time.time())

    agent_order = state["agent_order"].copy()
    random.shuffle(agent_order)

    # Record shuffle
    state["shuffle_history"].append({
        "round": current_round,
        "order": agent_order.copy(),
        "timestamp": datetime.utcnow().isoformat()
    })

    return agent_order
```

Modify `_select_next_speaker()` to use shuffled order.

### Files to Modify
1. `agents_debate/core/config.py` - Add `shuffle_speakers` and `shuffle_seed` fields
2. `agents_debate/core/state.py` - Add `original_agent_order` and `shuffle_history`
3. `agents_debate/nodes/moderator_node.py` - Implement shuffle logic
4. `agents_debate/core/state.py` - Update `create_initial_state()` to initialize new fields

### Testing
- Unit test: Verify shuffle with fixed seed produces same order
- Unit test: Verify shuffle without seed produces different orders
- Integration test: Run debate with `shuffle_speakers=True`

---

## 2. Enhanced Memory

### Current State
- `memory.py` provides `MemoryClient` for storing claims in `agents_memory` DB
- Only stores claim text, no structured citation support
- No mechanism for agents to query/retrieve past claims

### Proposed Changes

#### 2.1 Add Citation Structure
**File:** `agents_debate/utils/memory.py`

Add new method for structured citations:
```python
def record_citation(
    self,
    claim: str,
    agent_name: str,
    citation_source: str,
    citation_type: Literal["url", "document", "data", "expert"],
    citation_details: Dict[str, Any],
    confidence: float = 1.0
) -> bool:
    """Record a claim with structured citation for fact-checking"""
    # Store in claim_provenance table with structured details
```

Add retrieval method:
```python
def get_relevant_claims(
    self,
    topic: str,
    max_claims: int = 10
) -> List[Dict[str, Any]]:
    """Retrieve relevant past claims for context"""
    # Query findings table for related claims
```

#### 2.2 Inject Memory into Agent Prompts
**File:** `agents_debate/agents/debate_agent.py`

Modify `generate_response()` to include relevant memory:
```python
def generate_response(self, state: DebateState) -> str:
    # ... existing code ...

    # If memory client exists, fetch relevant claims
    context_claims = []
    if hasattr(self, 'memory_client') and self.memory_client:
        context_claims = self.memory_client.get_relevant_claims(
            topic=state["topic"],
            max_claims=5
        )

    # Add to system prompt
    memory_context = self._format_memory_context(context_claims)
    enhanced_prompt = self._build_prompt(state, memory_context)

    # ... rest of method ...
```

#### 2.3 Workspace Initialization
**File:** `agents_debate/core/config.py` (new)

Add `WorkspaceConfig`:
```python
class WorkspaceConfig(BaseModel):
    """Pre-debate background information"""
    background_docs: List[str] = Field(default_factory=list)
    reference_links: List[str] = Field(default_factory=list)
    initial_facts: List[str] = Field(default_factory=list)
```

Integrate into `DebateConfig`:
```python
class DebateConfig(BaseModel):
    # ... existing ...
    workspace: Optional[WorkspaceConfig] = None
```

### Files to Modify
1. `agents_debate/utils/memory.py` - Add citation and retrieval methods
2. `agents_debate/agents/debate_agent.py` - Inject memory into prompts
3. `agents_debate/core/config.py` - Add `WorkspaceConfig`
4. `agents_debate/core/state.py` - Add workspace to state
5. `agents_debate/orchestrator.py` - Initialize workspace with memory

### Testing
- Unit test: Verify citation storage format
- Integration test: Agents can retrieve and reference past claims

---

## 3. Human-in-the-Loop

### Current State
- `HumanAgent` exists for human participants in the debate
- No mechanism to **pause** ongoing AI agent streaming
- No global "stop" command during debate

### Proposed Changes

#### 3.1 Add Interrupt Flag to State
**File:** `agents_debate/core/state.py`

```python
class DebateState(TypedDict):
    # ... existing ...
    human_interrupt_requested: bool  # Flag for pause request
    human_interrupt_message: Optional[str]  # Message from human
```

#### 3.2 Create Message Gateway
**File:** `agents_debate/core/message_gateway.py` (new)

```python
class MessageGateway:
    """Handles external messages (human input, commands) during debate"""

    def __init__(self):
        self.interrupt_requested = False
        self.interrupt_message = None
        self._lock = threading.Lock()

    def request_interrupt(self, message: str) -> bool:
        """Request debate interrupt"""
        with self._lock:
            self.interrupt_requested = True
            self.interrupt_message = message
            return True

    def check_and_clear_interrupt(self) -> Optional[Dict[str, Any]]:
        """Check for interrupt and clear flag (called by coordinator)"""
        with self._lock:
            if self.interrupt_requested:
                result = {
                    "requested": True,
                    "message": self.interrupt_message,
                    "timestamp": datetime.utcnow().isoformat()
                }
                self.interrupt_requested = False
                self.interrupt_message = None
                return result
            return {"requested": False}
```

#### 3.3 Modify Coordinator/Orchestrator
**File:** `agents_debate/orchestrator.py`

Add pause/resume handling:
```python
def run_debate(self, config: Optional[DebateConfig] = None) -> Dict[str, Any]:
    # ... existing setup ...

    self.message_gateway = MessageGateway()

    # Run in loop with interrupt checking
    while not should_terminate:
        # Check for interrupt
        interrupt = self.message_gateway.check_and_clear_interrupt()
        if interrupt["requested"]:
            # Pause and get human input
            self._handle_human_interrupt(state, interrupt["message"])

        # Continue debate...
```

#### 3.4 CLI Command Integration
**File:** `agents_debate/cli.py` (or create `agents_debate/commands.py`)

Add commands:
- `/pause` - Pause debate
- `/resume <message>` - Resume with message
- `/stop` - Terminate debate

### Files to Modify/Create
1. `agents_debate/core/state.py` - Add interrupt fields
2. `agents_debate/core/message_gateway.py` (new) - Message handling
3. `agents_debate/orchestrator.py` - Pause/resume logic
4. `agents_debate/commands.py` (new) - CLI commands
5. `agents_debate/nodes/agent_node.py` - Check interrupt before streaming

### Testing
- Integration test: Pause during agent speech, verify stops
- Integration test: Resume with human input

---

## 4. Feishu Integration

### Current State
- No Feishu integration exists
- System is CLI/Python only

### Proposed Architecture

#### 4.1 Feishu Bot Provider
**File:** `agents_debate/providers/feishu_provider.py` (new)

```python
class FeishuBotProvider:
    """Feishu Bot integration provider"""

    def __init__(self, app_id: str, app_secret: str, encrypt_key: str):
        self.app_id = app_id
        self.app_secret = app_secret
        self.encrypt_key = encrypt_key
        self.client = FeishuClient(app_id, app_secret)

    def send_message(self, chat_id: str, content: str) -> Dict[str, Any]:
        """Send message to Feishu group"""

    def receive_message(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """Receive and parse message from Feishu"""

    def create_agent_bot(self, agent_name: str, agent_config: AgentConfig) -> FeishuAgent:
        """Create a Feishu bot agent"""
```

#### 4.2 Feishu Agent Adapter
**File:** `agents_debate/agents/feishu_agent.py` (new)

```python
class FeishuAgent(DebateAgent):
    """Agent that communicates via Feishu bot"""

    def __init__(self, name: str, feishu_provider: FeishuBotProvider, ...):
        super().__init__(name, ...)
        self.feishu = feishu_provider
        self.chat_id = None  # Set when joining group

    def generate_response(self, state: DebateState) -> str:
        """Generate response and send via Feishu"""
        # Generate using LLM
        response = self._llm_generate(state)
        # Send to Feishu group
        self.feishu.send_message(self.chat_id, response)
        return response
```

#### 4.3 Multi-Bot Configuration
**File:** `.env.example`

```bash
# Feishu Bot Configuration (4 bots)
FEISHU_APP_ID_1=<replace-with-app-id>
FEISHU_APP_SECRET_1=<replace-with-app-secret>
# Encrypt Key is not currently used to verify event signatures.
FEISHU_ENCRYPT_KEY_1=<optional-unused-encrypt-key>
FEISHU_VERIFICATION_TOKEN_1=<replace-with-verification-token>

FEISHU_APP_ID_2=<replace-with-app-id>
FEISHU_APP_SECRET_2=<replace-with-app-secret>
# ... (repeat for bots 3, 4)

# Target Feishu Group
FEISHU_GROUP_CHAT_ID=<replace-with-group-chat-id>
```

#### 4.4 Webhook Server

The original proposal below was superseded: it omitted request authentication
and bound to every interface. Do not copy it as a deployment recipe. Use the
current guarded server entrypoint instead:

```bash
python -m agents_debate.server.webhook_server
```

It defaults to `127.0.0.1`. Public Feishu delivery requires an authenticated,
TLS-protected ingress and `FEISHU_VERIFICATION_TOKEN_n` for every exposed bot;
off-loopback startup fails closed for tokenless event delivery. The co-hosted
control API remains disabled unless `DEBATE_CONTROL_TOKEN` is configured.

### Files to Create
1. `agents_debate/providers/feishu_provider.py` - Feishu API client
2. `agents_debate/agents/feishu_agent.py` - Feishu bot agent
3. `agents_debate/server/webhook_server.py` - Webhook server
4. `examples/feishu_debate.py` - Example usage
5. `docs/feishu_setup.md` - Setup guide

### Setup Requirements
**User Manual Steps:**

1. **Create 4 Feishu Apps**
   - Go to [Feishu Open Platform](https://open.feishu.cn/)
   - Create 4 separate "Self-built Apps"
   - For each app, note:
     - App ID (`cli_...`)
     - App Secret
     - Encrypt Key (not currently used by this application for signature verification)
     - Verification Token (required for every off-loopback bot)

2. **Configure Bot Permissions**
   For each app, enable:
   - `im:message` (Send messages)
   - `im:message:group_at_msg` (Receive group messages)
   - `im:chat` (Access chat info)

3. **Subscribe to Events**
   For each app, subscribe to:
   - `im.message.receive_v1` (Receive messages)

4. **Set Webhook URLs**
   - Use the current setup guide's TLS-terminating, access-controlled ingress; do not expose a raw server or unauthenticated tunnel.
   - Configure each app's event callback URL:
     - `https://your-server.com/webhook/feishu/bot_0`
     - `https://your-server.com/webhook/feishu/bot_1`
     - etc.

5. **Add Bots to Group**
   - Create a Feishu group
   - Add all 4 bot apps to the group
   - Note the `chat_id` (open_id of the group)

6. **Configure Environment**
   ```bash
   # .env file
   FEISHU_APP_ID_1=<replace-with-app-id>
   FEISHU_APP_SECRET_1=<replace-with-app-secret>
   FEISHU_ENCRYPT_KEY_1=<optional-unused-encrypt-key>
   FEISHU_VERIFICATION_TOKEN_1=<replace-with-verification-token>
   # ... for bots 2-4

   FEISHU_GROUP_CHAT_ID=<replace-with-group-chat-id>
   ```

### Testing
- Unit test: Feishu message send/receive
- Integration test: 4 bots in group, observe automated debate
- Manual test: Human posts in group, bots respond

---

## Implementation Phases

### Phase 1: Core Enhancements (Priority: High)
**Duration:** 2-3 days
**Owner:** Zhou

1. Shuffle speaker order implementation
2. Enhanced memory with citations
3. Basic Human-in-the-loop (pause/resume)

**Deliverables:**
- Config parameters added
- Unit tests passing
- CLI commands working

### Phase 2: Feishu Integration (Priority: High)
**Duration:** 3-4 days
**Owner:** Zhou

1. Feishu provider implementation
2. Webhook server setup
3. Feishu agent adapter
4. Multi-bot testing

**Deliverables:**
- 4 bots connected
- Webhook server running
- Group debate observable

### Phase 3: Integration & Polish (Priority: Medium)
**Duration:** 1-2 days
**Owner:** Zhou

1. Full system integration
2. Documentation updates
3. Example scripts
4. Bug fixes

**Deliverables:**
- Complete system working end-to-end
- Documentation updated
- Examples working

---

## Dependencies

### New Requirements
```
# Feishu integration
fastapi>=0.100.0
uvicorn>=0.23.0
pydantic>=2.0
cryptography>=41.0  # For Feishu encryption

# Webhook testing (development)
pyngrok>=7.0.0  # For exposing localhost during testing
```

### Existing Requirements (Verify)
```
langgraph>=0.0.20
langchain>=0.1.0
anthropic>=0.18.0
psycopg2-binary>=2.9.0  # For memory
pydantic>=2.0
```

---

## Risk Assessment

| Risk | Impact | Mitigation |
|------|--------|------------|
| Feishu API changes | Medium | Abstract API layer, version pinning |
| Webhook latency | Low | Async handling, queueing |
| Memory DB dependency | Low | Fallback to in-memory if DB unavailable |
| Human interrupt race conditions | Medium | Proper locking, state validation |
| Multi-bot rate limiting | Low | Rate limit handling, retry logic |

---

## Acceptance Criteria

### Feature 1: Shuffle
- [ ] Config parameter `shuffle_speakers` works
- [ ] Order randomized each round (when enabled)
- [ ] Shuffle history recorded
- [ ] Reproducible with seed

### Feature 2: Enhanced Memory
- [ ] Citations stored with source details
- [ ] Agents can retrieve relevant past claims
- [ ] Workspace initialization supports pre-loading context
- [ ] Memory integration tested end-to-end

### Feature 3: Human-in-the-Loop
- [ ] `/pause` command stops debate immediately
- [ ] Human can provide input during pause
- [ ] `/resume` continues debate
- [ ] `/stop` terminates debate gracefully
- [ ] Streaming agents respect interrupt

### Feature 4: Feishu Integration
- [ ] 4 bots connect to Feishu successfully
- [ ] Bots send messages to group
- [ ] Bots receive and parse group messages
- [ ] Webhook server handles multiple bot events
- [ ] Human messages in group trigger bot responses
- [ ] Debate runs fully in Feishu group

---

## Rollout Plan

1. **Week 1**: Phase 1 (Core Enhancements)
2. **Week 1-2**: Phase 2 (Feishu Integration) - Parallel with Phase 1 completion
3. **Week 2**: Phase 3 (Integration & Polish)
4. **Week 2**: Review and Demo with Frank

---

## Notes

- Keep CLI/ToB form - No frontend development needed yet
- Prioritize core logic stability over feature completeness
- All changes should maintain backward compatibility where possible
- Document all new configuration options

---

## References

- [Feishu Bot Development Guide](https://open.feishu.cn/document/ukTMukTMukTM/uUTNz4SN1MjLU1zM)
- [LangGraph Documentation](https://langchain-ai.github.io/langgraph/)
- [agents_memory Schema](https://github.com/yalotein/agents_memory)

Related: [[apps/agents_debate/docs/plans/implementation_summary|same-day implementation summary]], [[apps/agents_debate/docs/plans/meeting_requirements_completion_report|2026-08-05 requirements report]], [[apps/agents_debate/docs/plans/20260807_hitl_feishu_optimization|HITL Feishu optimization plan]]
