"""Webhook Server for Feishu Integration

Provides HTTP endpoints for Feishu webhooks and debate control.
"""

import os
from datetime import datetime
from typing import Any, Dict, Optional

try:
    import uvicorn
    from fastapi import FastAPI, HTTPException, Request
    from pydantic import BaseModel

    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False

from agents_debate.core.message_gateway import get_message_gateway
from agents_debate.providers.feishu_provider import MultiFeishuBotManager


class FeishuWebhookEvent(BaseModel):
    """Feishu webhook event model"""

    token: Optional[str] = None
    challenge: Optional[str] = None
    type: Optional[str] = None
    event: Optional[Dict[str, Any]] = None


def create_app(
    bot_manager: Optional[MultiFeishuBotManager] = None,
    verification_tokens: Optional[Dict[str, str]] = None,
    bot_name_mapping: Optional[Dict[str, str]] = None,
) -> "FastAPI":
    """Create FastAPI application for Feishu webhooks

    Args:
        bot_manager: MultiFeishuBotManager instance
        verification_tokens: Dict of bot_id -> verification_token
        bot_name_mapping: Dict mapping internal bot names to display names
                         e.g., {"Bot_1": "支持者", "Bot_2": "反对者", "Bot_3": "中立者"}

    Returns:
        FastAPI application
    """
    if not FASTAPI_AVAILABLE:
        raise ImportError("Please install fastapi and uvicorn: pip install fastapi uvicorn")

    app = FastAPI(title="Debate Bot Webhook Server")
    app.bot_manager = bot_manager or MultiFeishuBotManager.from_env()
    app.verification_tokens = verification_tokens or {}
    app.bot_name_mapping = bot_name_mapping or {}

    @app.get("/")
    async def root():
        """Root endpoint"""
        return {
            "service": "agents_debate webhook server",
            "status": "running",
            "timestamp": datetime.utcnow().isoformat(),
        }

    @app.get("/health")
    async def health():
        """Health check endpoint"""
        return {"status": "healthy"}

    @app.post("/webhook/feishu/{bot_id}")
    async def feishu_webhook(bot_id: str, event: FeishuWebhookEvent):
        """Handle Feishu webhook event

        Args:
            bot_id: Bot identifier (e.g., "bot_0", "bot_1")
            event: Feishu webhook event

        Returns:
            Response for Feishu
        """
        # Get bot
        bot = app.bot_manager.get_bot(bot_id)
        if not bot:
            raise HTTPException(status_code=404, detail=f"Bot {bot_id} not found")

        # Verify token if configured
        if event.token:
            expected_token = app.verification_tokens.get(
                bot_id, os.getenv(f"FEISHU_VERIFICATION_TOKEN_{bot_id}")
            )
            if expected_token and event.token != expected_token:
                raise HTTPException(status_code=401, detail="Invalid token")

        # Handle URL verification challenge
        if event.type == "url_verification":
            return {"challenge": event.challenge}

        # Parse message event
        if event.type == "im.message.receive_v1" and event.event:
            try:
                print(f"[@mention] Received message event for bot {bot_id}")
                message_data = bot.receive_message(event.dict())

                if message_data:
                    content = message_data.get("content", "")
                    mentions = message_data.get("mentions", [])
                    reply_to = message_data.get("reply_to")
                    sender_type = message_data.get("sender_type", "")
                    print(f"[@mention] Content: {content[:100]}")
                    print(f"[@mention] Mentions: {mentions}")
                    print(f"[@mention] Reply context: {reply_to}")
                    print(f"[@mention] Sender type: {sender_type}")

                    # Ignore messages from bots (they shouldn't trigger interrupts)
                    if sender_type == "app":
                        print("[@mention] Ignoring message from bot/app")
                        return {"code": 0, "msg": "success"}

                    if content.startswith("/"):
                        # Handle command
                        from agents_debate.commands import handle_command

                        handle_command(content)

                        # Optionally send response back
                        bot.send_message(
                            chat_id=message_data.get("chat_id"), content="Command received"
                        )
                    else:
                        # Check for @ mentions
                        gateway = get_message_gateway()

                        # Get current speaker if debate is running
                        current_speaker = getattr(gateway, "current_speaker", None)
                        print(f"[@mention] Current speaker: {current_speaker}")

                        # Get reverse mapping (display name -> internal name)
                        reverse_mapping = {v: k for k, v in app.bot_name_mapping.items()}
                        print(f"[@mention] Bot name mapping: {app.bot_name_mapping}")
                        print(f"[@mention] Reverse mapping: {reverse_mapping}")

                        # Check if anyone was @mentioned
                        if mentions:
                            mentioned_names = [m.get("user_name", "") for m in mentions]
                            print(f"[@mention] Mentioned names: {mentioned_names}")

                            # Convert mentioned names to internal names using reverse mapping
                            mentioned_internal_names = [
                                reverse_mapping.get(name, name) for name in mentioned_names
                            ]

                            # Also convert current_speaker from internal to display for comparison
                            current_speaker_display = (
                                app.bot_name_mapping.get(current_speaker, current_speaker)
                                if current_speaker
                                else None
                            )

                            # Check if current speaker was mentioned (either by internal or display name)
                            was_mentioned = (
                                current_speaker in mentioned_names
                                or current_speaker in mentioned_internal_names
                                or current_speaker_display in mentioned_names
                            )

                            if current_speaker and was_mentioned:
                                print(
                                    f"[@mention] @{current_speaker} ({current_speaker_display}) was mentioned - interrupting"
                                )
                                gateway.request_interrupt(
                                    message=f"@{current_speaker_display or current_speaker} 被艾特 - {content}",
                                    source="at_trigger",
                                    target_agent=current_speaker,  # Pass target agent
                                )
                            else:
                                # Someone else was mentioned, queue the message for them
                                # Use internal name if found in mapping
                                target_agent = (
                                    mentioned_internal_names[0]
                                    if mentioned_internal_names
                                    else mentioned_names[0]
                                )
                                target_display = mentioned_names[0]

                                print(
                                    f"[@mention] Queuing message for {target_agent} (display: {target_display})"
                                )
                                gateway.queue_message_for_agent(target_agent, message_data)

                                # Also interrupt to let the mentioned agent speak
                                print(
                                    f"[@mention] Requesting interrupt for @{target_display} -> {target_agent}"
                                )
                                gateway.request_interrupt(
                                    message=f"@{target_display} 被艾特，轮到他们发言",
                                    source="at_trigger",
                                    target_agent=target_agent,  # Pass target agent
                                )
                        else:
                            # Regular message without @ - standard interrupt
                            print("[@mention] Regular message, requesting interrupt")
                            gateway.request_interrupt(content)

            except Exception as e:
                import traceback

                print(f"Error processing message: {e}")
                print(f"Traceback: {traceback.format_exc()}")
                # Don't raise - ensure Feishu gets success response
                # Log error for monitoring

        return {"code": 0, "msg": "success"}

    @app.post("/api/control/pause")
    async def control_pause():
        """Pause the debate"""
        gateway = get_message_gateway()
        gateway.request_pause()
        return {"status": "pause_requested"}

    @app.post("/api/control/resume")
    async def control_resume(request: Request):
        """Resume debate with message"""
        data = await request.json()
        message = data.get("message", "")

        gateway = get_message_gateway()
        gateway.request_interrupt(message)

        return {"status": "resume_requested", "message": message}

    @app.post("/api/control/stop")
    async def control_stop():
        """Stop the debate"""
        gateway = get_message_gateway()
        gateway.request_stop()
        return {"status": "stop_requested"}

    @app.get("/api/status")
    async def api_status():
        """Get current status"""
        gateway = get_message_gateway()
        return gateway.get_status()

    return app


def run_server(
    host: str = "0.0.0.0",
    port: int = 8080,
    bot_manager: Optional[MultiFeishuBotManager] = None,
    verification_tokens: Optional[Dict[str, str]] = None,
    bot_name_mapping: Optional[Dict[str, str]] = None,
):
    """Run webhook server

    Args:
        host: Server host
        port: Server port
        bot_manager: MultiFeishuBotManager instance
        verification_tokens: Dict of bot_id -> verification_token
        bot_name_mapping: Dict mapping internal bot names to display names
    """
    if not FASTAPI_AVAILABLE:
        print("Error: FastAPI not available. Please install: pip install fastapi uvicorn")
        return

    app = create_app(bot_manager, verification_tokens, bot_name_mapping)

    print(f"Starting webhook server on {host}:{port}")
    print(f"Webhook endpoint: http://{host}:{port}/webhook/feishu/<bot_id>")
    print(f"Control API: http://{host}:{port}/api/control/")

    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    # Load verification tokens from environment
    verification_tokens = {}
    for i in range(1, 5):
        token = os.getenv(f"FEISHU_VERIFICATION_TOKEN_{i}")
        if token:
            verification_tokens[f"bot_{i-1}"] = token

    run_server(
        host="0.0.0.0",
        port=int(os.getenv("WEBHOOK_PORT", "8080")),
        verification_tokens=verification_tokens,
    )
