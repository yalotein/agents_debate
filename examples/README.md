# examples

Runnable debate and Feishu examples. Most scripts named `demo_*` and
`check_*` are live probes against real services (Feishu apps, a logged-in
provider CLI) — they are not part of the pytest suite; that lives in `tests/`.
The local-only harnesses `demo_hitl_integration.py`,
`demo_feishu_mention_parsing.py`, and `demo_mention_interrupt.py` use fixtures
and simulations and do not contact Feishu.

Feishu read-only diagnostics and pollers require an explicit `--confirm-live`
before loading `.env` credentials or making requests. This includes
`check_feishu_api.py`, `check_feishu_setup.py`, `check_messages.py`,
`get_chat_id.py`, `quick_check.py`, `run_longpoll_debug.py`, `demo_longpoll.py`,
`demo_longpoll_hitl.py`, `run_with_logs.py`, and `simple_monitor.py`.
Message-reading tools can display private group content; the long-poll examples
can continue until stopped.

`feishu_debate.py` is the canonical Feishu path: debate agents use the selected
Claude Code or Codex CLI (`DEBATE_PROVIDER=claude_code|codex`, default
`claude_code`) and need no separate LLM API key; optional moderator/judge flow
control uses `MODERATOR_LLM_PROVIDER` plus that provider's key. The separate
`feishu_debate_config.py` and `debug_feishu_debate.py` examples retain the
legacy direct-LLM Feishu agent path and require `AI_PROVIDER` (default
`minimax`) with its matching API key. `run_feishu_hitl_test.py` is a legacy
MiniMax-only integration probe; the separate `demo_user_mention_interrupt.py`
also only implements its legacy MiniMax path. These paths are not
interchangeable.

| Feishu example mode | Scripts | Runtime/configuration |
| --- | --- | --- |
| Canonical CLI debate | `feishu_debate.py` | Uses the selected authenticated CLI; choose Codex with `DEBATE_PROVIDER=codex`. Optional moderator early-stop LLM is configured separately with `MODERATOR_LLM_PROVIDER`; the judge runs on the selected CLI. |
| Claude-specific Feishu demos | `demo_feishu_provider_agent.py`, `demo_mention_interrupt_live.py` | These examples instantiate Claude Code directly and also start long polling. |
| Legacy direct-LLM debate | `feishu_debate_config.py`, `debug_feishu_debate.py`, `demo_biotech_feishu.py`, `demo_debate_simple.py`, `demo_kimi_k3_feishu.py`, `run_feishu_hitl_test.py`, `demo_user_mention_interrupt.py` | `feishu_debate_config.py` and `debug_feishu_debate.py` support `AI_PROVIDER` plus its matching key; the remaining examples currently implement MiniMax only. These participant API calls are separate from the canonical CLI-backed path. |
| Read-only diagnostics / polling | `check_feishu_api.py`, `check_feishu_setup.py`, `check_messages.py`, `get_chat_id.py`, `quick_check.py`, `run_longpoll_debug.py`, `demo_longpoll.py`, `demo_longpoll_hitl.py`, `run_with_logs.py`, `simple_monitor.py` | Require `--confirm-live`; group-message readers may expose private content, and pollers may run until stopped. |
| Explicit test-message senders | `demo_all_bots.py`, `demo_moderator_feishu.py`, `feishu_simple_test.py` | Require `--confirm-send`; send only the script's stated test message(s). |
| Local-only fixtures/simulations | `demo_hitl_integration.py`, `demo_feishu_mention_parsing.py`, `demo_mention_interrupt.py` | Do not contact Feishu; they exercise local parsing, routing, or interruption behavior. |

Examples that start authenticated CLI sessions or paid model calls require
`--confirm-live`. This includes `quick_start.py`, `run_provider_debate.py`,
`run_provider_agents.py`, `demo_structured_output.py`,
`demo_user_mention_interrupt.py`, `demo_persona.py`, `demo_biotech_feishu.py`,
`demo_debate_simple.py`, `demo_feishu_provider_agent.py`, `demo_kimi_k3_debate.py`,
`demo_kimi_k3_feishu.py`, `demo_mention_interrupt_live.py`,
`run_feishu_hitl_test.py`, `feishu_debate.py`, `feishu_debate_config.py`,
`debug_feishu_debate.py`, and `verify_memory_integration.py`.

Examples that send externally visible Feishu messages require
`--confirm-send`: `demo_all_bots.py`, `demo_moderator_feishu.py`, and
`feishu_simple_test.py`. `--confirm-live` and `--confirm-send` are explicit
authorization, not dry-run modes. Each guarded command checks required
credentials/configuration before starting its provider, API request, or poller;
message-sending examples send only the test message described by the script.

| Path | What it is |
| --- | --- |
| [HOW_TO_DEBATE.md](HOW_TO_DEBATE.md) | HOW_TO_DEBATE.md |
| [README.md](README.md) | README.md |
| [check_feishu_api.py](check_feishu_api.py) | check_feishu_api.py |
| [check_feishu_setup.py](check_feishu_setup.py) | check_feishu_setup.py |
| [check_messages.py](check_messages.py) | check_messages.py |
| [debug_feishu_debate.py](debug_feishu_debate.py) | debug_feishu_debate.py |
| [demo_all_bots.py](demo_all_bots.py) | demo_all_bots.py |
| [demo_biotech_feishu.py](demo_biotech_feishu.py) | demo_biotech_feishu.py |
| [demo_debate_simple.py](demo_debate_simple.py) | demo_debate_simple.py |
| [demo_feishu_mention_parsing.py](demo_feishu_mention_parsing.py) | demo_feishu_mention_parsing.py |
| [demo_feishu_provider_agent.py](demo_feishu_provider_agent.py) | demo_feishu_provider_agent.py |
| [demo_ghost_mode.py](demo_ghost_mode.py) | demo_ghost_mode.py |
| [demo_hitl_integration.py](demo_hitl_integration.py) | demo_hitl_integration.py |
| [demo_kimi_k3_debate.py](demo_kimi_k3_debate.py) | demo_kimi_k3_debate.py |
| [demo_kimi_k3_feishu.py](demo_kimi_k3_feishu.py) | demo_kimi_k3_feishu.py |
| [demo_longpoll.py](demo_longpoll.py) | demo_longpoll.py |
| [demo_longpoll_hitl.py](demo_longpoll_hitl.py) | demo_longpoll_hitl.py |
| [demo_mention_detection.py](demo_mention_detection.py) | demo_mention_detection.py |
| [demo_mention_interrupt.py](demo_mention_interrupt.py) | demo_mention_interrupt.py |
| [demo_mention_interrupt_live.py](demo_mention_interrupt_live.py) | demo_mention_interrupt_live.py |
| [demo_moderator_feishu.py](demo_moderator_feishu.py) | demo_moderator_feishu.py |
| [demo_persona.py](demo_persona.py) | demo_persona.py |
| [demo_prompt_style.py](demo_prompt_style.py) | demo_prompt_style.py |
| [demo_structured_output.py](demo_structured_output.py) | demo_structured_output.py |
| [demo_user_mention_interrupt.py](demo_user_mention_interrupt.py) | demo_user_mention_interrupt.py |
| [feishu_debate.py](feishu_debate.py) | feishu_debate.py |
| [feishu_debate_config.py](feishu_debate_config.py) | feishu_debate_config.py |
| [feishu_simple_test.py](feishu_simple_test.py) | feishu_simple_test.py |
| [get_chat_id.py](get_chat_id.py) | get_chat_id.py |
| [quick_check.py](quick_check.py) | quick_check.py |
| [quick_start.py](quick_start.py) | quick_start.py |
| [run_feishu_hitl_test.py](run_feishu_hitl_test.py) | run_feishu_hitl_test.py |
| [run_longpoll_debug.py](run_longpoll_debug.py) | run_longpoll_debug.py |
| [run_provider_agents.py](run_provider_agents.py) | run_provider_agents.py |
| [run_provider_debate.py](run_provider_debate.py) | run_provider_debate.py |
| [run_with_logs.py](run_with_logs.py) | run_with_logs.py |
| [simple_monitor.py](simple_monitor.py) | simple_monitor.py |
| [verify_memory_integration.py](verify_memory_integration.py) | verify_memory_integration.py |
