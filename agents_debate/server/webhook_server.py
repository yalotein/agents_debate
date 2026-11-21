"""Webhook Server for Feishu Integration

Provides HTTP endpoints for Feishu webhooks and debate control.
"""

from __future__ import annotations

import ipaddress
import hashlib
import json
import os
import threading
import time
from collections import OrderedDict
from datetime import datetime, timezone
from hmac import compare_digest
from typing import Any, Dict, Optional, cast

from pydantic import BaseModel

try:
    import uvicorn
    from fastapi import Depends, FastAPI, Header, HTTPException, Request
    from starlette.responses import JSONResponse
    from starlette.types import ASGIApp, Message, Receive, Scope, Send

    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False

from agents_debate.core.config import MAX_INTERRUPT_CHARS
from agents_debate.core.message_gateway import MessageGateway, get_message_gateway, live_gateways
from agents_debate.providers.feishu_provider import MAX_EVENT_AGE_SECONDS, MultiFeishuBotManager


class FeishuWebhookEvent(BaseModel):
    """Feishu webhook event model"""

    token: Optional[str] = None
    challenge: Optional[str] = None
    type: Optional[str] = None
    header: Optional[Dict[str, Any]] = None
    event: Optional[Dict[str, Any]] = None


DEFAULT_MAX_REQUEST_BODY_BYTES = 1_048_576


def _normalize_mention_name(value: Any) -> str:
    """Normalize whitespace and Latin case while retaining Unicode names."""
    if not isinstance(value, str):
        return ""
    return " ".join(value.split()).casefold()


def _resolve_mentioned_agents(
    mentioned_names: list[str], name_mapping: Dict[str, str]
) -> list[str]:
    """Resolve display/internal mention names to configured internal names.

    Unknown names are deliberately omitted: routing an arbitrary Feishu user
    name as a graph node can make the debate jump to a nonexistent agent.
    """
    display_to_internal = {
        _normalize_mention_name(display): internal
        for internal, display in name_mapping.items()
        if _normalize_mention_name(display)
    }
    internal_names = {_normalize_mention_name(internal): internal for internal in name_mapping}
    resolved = []
    seen = set()
    for mention in mentioned_names:
        key = _normalize_mention_name(mention)
        target = display_to_internal.get(key) or internal_names.get(key)
        if target and target not in seen:
            seen.add(target)
            resolved.append(target)
    return resolved


class RequestBoundaryGuard:
    """Enforce webhook media type and bounded request bodies."""

    def __init__(self, app: ASGIApp, max_body_bytes: int) -> None:
        if max_body_bytes <= 0:
            raise ValueError("max_request_body_bytes must be greater than zero")
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "")
        method = scope.get("method")
        is_webhook = method == "POST" and path.startswith("/webhook/feishu/")
        is_resume = method == "POST" and path == "/api/control/resume"
        if scope["type"] != "http" or not (is_webhook or is_resume):
            await self.app(scope, receive, send)
            return

        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        if is_webhook:
            content_type = headers.get(b"content-type", b"").decode("latin-1")
            media_type = content_type.split(";", 1)[0].strip().lower()
            if not (
                media_type == "application/json"
                or (media_type.startswith("application/") and media_type.endswith("+json"))
            ):
                response = JSONResponse(
                    {"detail": "Content-Type must be a JSON media type"}, status_code=415
                )
                await response(scope, receive, send)
                return

        content_length = headers.get(b"content-length")
        if content_length is not None:
            try:
                declared_length = int(content_length)
            except ValueError:
                response = JSONResponse({"detail": "Invalid Content-Length"}, status_code=400)
                await response(scope, receive, send)
                return
            if declared_length < 0:
                response = JSONResponse({"detail": "Invalid Content-Length"}, status_code=400)
                await response(scope, receive, send)
                return
            if declared_length > self.max_body_bytes:
                response = JSONResponse({"detail": "Request body too large"}, status_code=413)
                await response(scope, receive, send)
                return

        received_bytes = 0

        async def limited_receive() -> Message:
            nonlocal received_bytes
            message = await receive()
            if message["type"] == "http.request":
                body = message.get("body", b"")
                received_bytes += len(body)
                if received_bytes > self.max_body_bytes:
                    raise HTTPException(status_code=413, detail="Request body too large")
            return message

        await self.app(scope, limited_receive, send)


def token_matches(provided: str, expected: str) -> bool:
    """Constant-time comparison that treats arbitrary Unicode as invalid data.

    ``hmac.compare_digest`` rejects non-ASCII ``str`` values with TypeError;
    encoding both sides avoids turning an invalid credential into a 500.
    """
    provided_bytes = provided.encode("utf-8", errors="surrogatepass")
    expected_bytes = expected.encode("utf-8", errors="surrogatepass")
    return compare_digest(provided_bytes, expected_bytes)


def _is_stale_message(create_time: Any) -> bool:
    """True for a message created more than MAX_EVENT_AGE_SECONDS ago.

    Feishu sends ``create_time`` in milliseconds; a replayed event keeps it.
    A missing or unparseable time counts as stale (fail closed).
    """
    try:
        return time.time() - int(create_time) / 1000 > MAX_EVENT_AGE_SECONDS
    except (TypeError, ValueError):
        return True


def _is_wildcard_host(host: str) -> bool:
    try:
        return ipaddress.ip_address(host.strip().split("%", 1)[0]).is_unspecified
    except ValueError:
        return False


def expected_token_for(app: "FastAPI", bot_id: str) -> Optional[str]:
    """Verification token configured for a bot, or None when unset.

    Looks in the explicit map, then the bot object loaded by
    ``MultiFeishuBotManager.from_env`` (``FEISHU_VERIFICATION_TOKEN_{i}``),
    then a matching environment variable.
    """
    tokens = cast(Dict[str, str], app.state.verification_tokens)
    token = tokens.get(bot_id)
    if token:
        return token

    bot_manager = cast(MultiFeishuBotManager, app.state.bot_manager)
    bot = bot_manager.get_bot(bot_id)
    token = getattr(bot, "verification_token", None) if bot else None
    if token:
        return cast(str, token)

    # bot_0 is configured as FEISHU_VERIFICATION_TOKEN_1
    if bot_id.startswith("bot_"):
        try:
            return os.getenv(f"FEISHU_VERIFICATION_TOKEN_{int(bot_id[4:]) + 1}") or None
        except ValueError:
            return None
    return None


def create_app(
    bot_manager: Optional[MultiFeishuBotManager] = None,
    verification_tokens: Optional[Dict[str, str]] = None,
    bot_name_mapping: Optional[Dict[str, str]] = None,
    control_token: Optional[str] = None,
    strict_bot_tokens: bool = True,
    max_request_body_bytes: int = DEFAULT_MAX_REQUEST_BODY_BYTES,
) -> "FastAPI":
    """Create FastAPI application for Feishu webhooks

    Args:
        bot_manager: MultiFeishuBotManager instance
        verification_tokens: Dict of bot_id -> verification_token
        bot_name_mapping: Dict mapping internal bot names to display names
                         e.g., {"Bot_1": "支持者", "Bot_2": "反对者", "Bot_3": "中立者"}
        control_token: Shared secret for /api/* routes. Falls back to
                       DEBATE_CONTROL_TOKEN. When unset the control API is
                       disabled rather than left open.
        strict_bot_tokens: Fail closed for bots without a verification token
                       (all webhook event types get 503). On for every bind;
                       only tests turn it off.

    Returns:
        FastAPI application
    """
    if not FASTAPI_AVAILABLE:
        raise ImportError("Please install fastapi and uvicorn: pip install fastapi uvicorn")
    if max_request_body_bytes <= 0:
        raise ValueError("max_request_body_bytes must be greater than zero")

    # This co-hosted receiver has a deliberately small documented surface.
    # FastAPI's default Swagger/OpenAPI/Redoc endpoints would otherwise become
    # additional public routes that are outside the auth and route inventory.
    app = FastAPI(
        title="Debate Bot Webhook Server",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.add_middleware(RequestBoundaryGuard, max_body_bytes=max_request_body_bytes)
    app.state.bot_manager = bot_manager or MultiFeishuBotManager.from_env()
    app.state.verification_tokens = verification_tokens or {}
    app.state.bot_name_mapping = bot_name_mapping or {}
    app.state.strict_bot_tokens = strict_bot_tokens
    # Only the debate's own group may steer it (review RC-21).
    app.state.group_chat_id = (os.getenv("FEISHU_GROUP_CHAT_ID") or "").strip()
    app.state.control_token = (control_token or os.getenv("DEBATE_CONTROL_TOKEN") or "").strip()
    app.state.webhook_seen_lock = threading.Lock()
    app.state.webhook_seen_events = OrderedDict()
    app.state.webhook_seen_capacity = 1000

    def require_control_token(
        x_debate_token: str = Header(default=""), authorization: str = Header(default="")
    ) -> None:
        """Guard every /api/* route.

        These endpoints stop a debate and inject text that the next
        tool-enabled agent reads, so an unset secret closes the door instead
        of opening it.
        """
        configured_control_token = cast(str, app.state.control_token)
        if not configured_control_token:
            raise HTTPException(
                status_code=503,
                detail="Control API disabled: set DEBATE_CONTROL_TOKEN to enable it",
            )
        bearer = authorization[7:] if authorization[:7].lower() == "bearer " else ""
        if not token_matches(x_debate_token or bearer, configured_control_token):
            raise HTTPException(status_code=401, detail="Invalid control token")

    @app.get("/")
    async def root():
        """Root endpoint"""
        return {
            "service": "agents_debate webhook server",
            "status": "running",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    @app.get("/health")
    async def health():
        """Health check endpoint"""
        return {"status": "healthy"}

    @app.post("/webhook/feishu/{bot_id}")
    async def feishu_webhook(bot_id: str, request: Request):
        """Handle Feishu webhook event

        Args:
            bot_id: Bot identifier (e.g., "bot_0", "bot_1")
            request: Original Feishu request, retained for signature verification

        Returns:
            Response for Feishu
        """
        # Get bot
        bot_manager = cast(MultiFeishuBotManager, app.state.bot_manager)
        bot = bot_manager.get_bot(bot_id)
        if not bot:
            raise HTTPException(status_code=404, detail=f"Bot {bot_id} not found")

        try:
            raw_body = await request.body()
            payload = json.loads(raw_body)
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise HTTPException(status_code=400, detail="Invalid Feishu JSON payload") from None
        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail="Feishu payload must be a JSON object")

        encrypt_key = getattr(bot, "encrypt_key", None)
        encrypted_payload = payload.get("encrypt")
        if encrypted_payload is not None:
            if not isinstance(encrypted_payload, str) or not encrypt_key:
                raise HTTPException(status_code=401, detail="Invalid encrypted Feishu payload")
            try:
                payload = bot.decrypt_event(encrypted_payload)
            except ValueError:
                raise HTTPException(
                    status_code=400, detail="Invalid encrypted Feishu payload"
                ) from None

        try:
            event = FeishuWebhookEvent.model_validate(payload)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="Invalid Feishu event structure") from None
        if not event.type and event.header:
            event.type = event.header.get("event_type")

        # Feishu's SDK handles URL verification after decrypting and token
        # validation; other encrypted-key requests must pass raw-body signing.
        if encrypt_key and event.type != "url_verification":
            if not bot.verify_event_signature(
                raw_body,
                request.headers.get("X-Lark-Signature", ""),
                request.headers.get("X-Lark-Request-Timestamp", ""),
                request.headers.get("X-Lark-Request-Nonce", ""),
            ):
                raise HTTPException(status_code=401, detail="Invalid Feishu signature")

        # Verify the token whenever one is configured. Gating this on
        # `if event.token:` meant a caller could skip verification entirely by
        # omitting the field.
        expected_token = expected_token_for(app, bot_id)
        supplied_token = event.token or (event.header or {}).get("token")
        if expected_token and (
            not isinstance(supplied_token, str) or not token_matches(supplied_token, expected_token)
        ):
            raise HTTPException(status_code=401, detail="Invalid token")
        if expected_token is None and cast(bool, app.state.strict_bot_tokens):
            # Mirrors the control plane: exposed without a secret means
            # disabled, not open (review 2026-10-04 H-06). URL verification
            # is not exempt: without a configured expected token it cannot be
            # authenticated and must not establish a public webhook endpoint.
            raise HTTPException(
                status_code=503,
                detail="webhook disabled: this bot has no verification token "
                "(set FEISHU_VERIFICATION_TOKEN_n)",
            )

        # Handle URL verification challenge
        if event.type == "url_verification":
            return {"challenge": event.challenge}

        # Parse message event
        if event.type == "im.message.receive_v1" and event.event:
            message = event.event.get("message")
            message_id = message.get("message_id") if isinstance(message, dict) else None
            event_id = (event.header or {}).get("event_id") or event.event.get("event_id")
            replay_id = event_id or message_id
            if replay_id:
                # Keep only a fixed-size digest in process memory; atomically
                # reserve before dispatch so simultaneous retries cannot race.
                cache_key = hashlib.sha256(f"{bot_id}:{replay_id}".encode()).hexdigest()
                seen = cast(OrderedDict[str, None], app.state.webhook_seen_events)
                seen_lock = cast(threading.Lock, app.state.webhook_seen_lock)
                with seen_lock:
                    if cache_key in seen:
                        return {"code": 0, "msg": "success"}
                    seen[cache_key] = None
                    while len(seen) > cast(int, app.state.webhook_seen_capacity):
                        seen.popitem(last=False)
            try:
                message_data = bot.receive_message(event.model_dump())

                group_chat_id = cast(str, app.state.group_chat_id)
                if message_data and (
                    # No configured group means no chat is trusted (fail closed).
                    not group_chat_id
                    or message_data.get("chat_id") != group_chat_id
                    or _is_stale_message(message_data.get("create_time"))
                ):
                    return {"code": 0, "msg": "success"}

                if message_data:
                    content = message_data.get("content", "")
                    mentions = message_data.get("mentions", [])
                    sender_type = message_data.get("sender_type", "")

                    # Ignore messages from bots (they shouldn't trigger interrupts)
                    if sender_type == "app":
                        return {"code": 0, "msg": "success"}

                    # Same 409 as the control routes; never a throwaway gateway.
                    gateway = live_gateway()

                    if content.startswith("/"):
                        # Handle command
                        from agents_debate.commands import handle_command

                        handle_command(content)

                        # Optionally send response back
                        chat_id = message_data.get("chat_id")
                        if chat_id:
                            bot.send_message(chat_id=chat_id, content="Command received")
                    else:
                        # Get current speaker if debate is running
                        current_speaker = getattr(gateway, "current_speaker", None)

                        # Get reverse mapping (display name -> internal name)
                        name_mapping = cast(Dict[str, str], app.state.bot_name_mapping)

                        # Check if anyone was @mentioned
                        if mentions:
                            mentioned_names = [m.get("user_name", "") for m in mentions]

                            # Resolve only known participants. Normalize Latin case and
                            # whitespace around configured names; preserve exact CJK names.
                            mentioned_internal_names = _resolve_mentioned_agents(
                                mentioned_names, name_mapping
                            )

                            # Also convert current_speaker from internal to display for comparison
                            current_speaker_display = (
                                name_mapping.get(current_speaker, current_speaker)
                                if current_speaker
                                else None
                            )

                            # Check if current speaker was mentioned (either by internal or display name)
                            was_mentioned = current_speaker in mentioned_internal_names

                            if current_speaker and was_mentioned:
                                # Keep any additional recognized targets queued so the
                                # moderator can route them in configured speaker order.
                                for target in mentioned_internal_names:
                                    if target != current_speaker:
                                        gateway.queue_message_for_agent(target, message_data)
                                gateway.request_interrupt(
                                    message=f"@{current_speaker_display or current_speaker} 被艾特 - {content}",
                                    source="at_trigger",
                                    target_agent=current_speaker,  # Pass target agent
                                )
                            elif mentioned_internal_names:
                                for target_agent in mentioned_internal_names:
                                    gateway.queue_message_for_agent(target_agent, message_data)
                                target_agent = mentioned_internal_names[0]
                                target_display = name_mapping.get(target_agent, target_agent)
                                gateway.request_interrupt(
                                    message=f"@{target_display} 被艾特，轮到他们发言",
                                    source="at_trigger",
                                    target_agent=target_agent,  # Pass target agent
                                )
                            else:
                                # Ignore unknown names as routing targets; retain the
                                # content as a normal untargeted human interrupt.
                                gateway.request_interrupt(content, source="at_trigger")
                        else:
                            # Regular message without @ - standard interrupt
                            gateway.request_interrupt(content)

            except HTTPException:
                raise
            except Exception:
                # Exception text and traceback can include webhook payloads.
                print("Error processing Feishu webhook message")
                # Don't raise - ensure Feishu gets success response
                # Log error for monitoring

        return {"code": 0, "msg": "success"}

    def live_gateway() -> MessageGateway:
        """Gateway of the one debate running in this process, else 409."""
        gateways = live_gateways()
        if not gateways:
            raise HTTPException(status_code=409, detail="no_active_debate")
        if len(gateways) > 1:
            # Which debate a bare control call means is ambiguous; act on none.
            raise HTTPException(status_code=409, detail="multiple_active_debates")
        return gateways[0]

    @app.post("/api/control/pause", dependencies=[Depends(require_control_token)])
    async def control_pause():
        """Pause the debate (same co-hosted-gateway scope as /api/control/stop)."""
        gateway = live_gateway()
        if not gateway.request_pause():
            raise HTTPException(status_code=409, detail="Debate has already been stopped")
        return {"status": "pause_requested"}

    @app.post("/api/control/resume", dependencies=[Depends(require_control_token)])
    async def control_resume(request: Request):
        """Resume debate with an optional message.

        The body is optional: an empty POST just resumes. A body that is not
        a JSON object is 422 and a message over MAX_INTERRUPT_CHARS is 413,
        never silently dropped or cut (review DIFC-11).
        """
        raw = await request.body()
        try:
            data = json.loads(raw) if raw.strip() else {}
        except ValueError:
            data = None
        if not isinstance(data, dict) or not isinstance(data.get("message") or "", str):
            raise HTTPException(status_code=422, detail="Body must be a JSON object")
        message = data.get("message") or ""
        if len(message) > MAX_INTERRUPT_CHARS:
            raise HTTPException(status_code=413, detail="message is too long")

        gateway = live_gateway()
        status = gateway.resume_with_message(message, source="control_resume")
        if status == "stopped":
            raise HTTPException(status_code=409, detail="Debate has already been stopped")
        if status == "message_refused":
            # Resumed, but the message was not added: the cap is used up.
            return {"status": "resume_requested", "message_refused": "intervention_cap"}

        return {"status": "resume_requested", "message": message}

    @app.post("/api/control/stop", dependencies=[Depends(require_control_token)])
    async def control_stop():
        """Stop the debate.

        Scope (review 2026-10-04 M-31): every control route acts on the
        debate that ``run_debate`` is running in this process and answers
        409 when none (or more than one) is live. They cannot reach a debate
        in another process or on another machine; this server hosts no
        cross-process control plane.
        """
        gateway = live_gateway()
        gateway.request_stop()
        return {"status": "stop_requested"}

    @app.get("/api/status", dependencies=[Depends(require_control_token)])
    async def api_status():
        """Get current status"""
        gateway = get_message_gateway()
        return gateway.get_status()

    return app


def run_server(
    host: Optional[str] = None,
    port: int = 8080,
    bot_manager: Optional[MultiFeishuBotManager] = None,
    verification_tokens: Optional[Dict[str, str]] = None,
    bot_name_mapping: Optional[Dict[str, str]] = None,
):
    """Run webhook server

    Args:
        host: Bind address. Defaults to WEBHOOK_HOST, else 127.0.0.1. Feishu
              needs a public URL, so put a tunnel or reverse proxy in front
              rather than binding 0.0.0.0 by default.
        port: Server port
        bot_manager: MultiFeishuBotManager instance
        verification_tokens: Dict of bot_id -> verification_token
        bot_name_mapping: Dict mapping internal bot names to display names
    """
    if not FASTAPI_AVAILABLE:
        print("Error: FastAPI not available. Please install: pip install fastapi uvicorn")
        return

    if not (os.getenv("FEISHU_GROUP_CHAT_ID") or "").strip():
        print("Error: set FEISHU_GROUP_CHAT_ID; without it every Feishu message is refused")
        return

    host = (host or os.getenv("WEBHOOK_HOST") or "127.0.0.1").strip()
    host = host or "127.0.0.1"
    # Bots without verification tokens fail closed on every bind, loopback
    # included: a tunnel makes a loopback bind public (review RC-21).
    app = create_app(bot_manager, verification_tokens, bot_name_mapping, strict_bot_tokens=True)

    display_host = f"[{host}]" if ":" in host else host
    print(f"Starting webhook server on {host}:{port}")
    print(f"Webhook endpoint: http://{display_host}:{port}/webhook/feishu/<bot_id>")
    print(f"Control API: http://{display_host}:{port}/api/control/")
    if not cast(str, app.state.control_token):
        print("Control API disabled: set DEBATE_CONTROL_TOKEN to enable /api/* routes")
    if _is_wildcard_host(host):
        print("WARNING: bound to all interfaces; ensure a proxy authenticates traffic")

    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    # Load verification tokens from environment
    verification_tokens = {}
    for i in range(1, 5):
        token = os.getenv(f"FEISHU_VERIFICATION_TOKEN_{i}")
        if token:
            verification_tokens[f"bot_{i-1}"] = token

    run_server(
        port=int(os.getenv("WEBHOOK_PORT", "8080")),
        verification_tokens=verification_tokens,
    )
