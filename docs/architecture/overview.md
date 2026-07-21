# System Architecture Overview

## Overview

agents_debate is a LangGraph-based multi-agent debate platform that enables multiple AI agents to discuss topics in a virtual conference room and reach consensus or conclusions.

## Core Components

### 1. DebateOrchestrator
The main controller that manages the debate flow, coordinates agents, and handles state transitions.

### 2. Agents
Multiple agent implementations:
- **DebateAgent**: Stance-based agent (legacy)
- **PersonaAgent**: Persona-based agent (recommended)
- **ProviderAgent**: Uses Claude Code / Codex Provider
- **HumanAgent**: Human participant

### 3. Nodes (LangGraph)
- **AgentNode**: Handles individual agent responses
- **ModeratorNode**: Controls debate flow
- **TerminationNode**: Handles debate termination
- **JudgeNode**: Generates final conclusions

### 4. Providers
- **ClaudeCodeProvider**: Integration with Claude Code CLI
- **CodexProvider**: Integration with OpenAI Codex (reserved)

### 5. Core State Management
- **DebateState**: Central state object
- **DebateMessage**: Message format
- **DebateStage**: Stage tracking

## Data Flow

```
User Input → DebateOrchestrator → LangGraph StateGraph
    ↓
Agent Node (sequential speaking) → Moderator Node (flow control)
    ↓
Termination Node (termination check) → Judge Node (generate conclusion)
    ↓
Final Result
```

## Configuration

The system supports multiple AI providers:
- OpenRouter (recommended)
- Anthropic Claude
- OpenAI
- MiniMax

## Key Features

1. **Multi-Agent Participation**: Support N agents participating simultaneously
2. **Clear Roles**: Each agent has a defined identity, stance, and responsibilities
3. **Smart Moderator**: Automatically manages speaking order and debate termination
4. **Shared Memory**: Integration with agents_memory for storing arguments and evidence
5. **Multiple Termination Conditions**: Consensus detection, max rounds, viewpoint convergence
