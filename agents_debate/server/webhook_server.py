"""Webhook Server for Feishu Integration

Provides HTTP endpoints for Feishu webhooks and debate control.
"""

import json
import os
from typing import Dict, Any, Optional
from datetime import datetime

try:
    from fastapi import FastAPI, Request, HTTPException, BackgroundTasks
    from fastapi.responses import JSONResponse
    from pydantic import BaseModel
    import uvicorn
    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False

from agents_debate.providers.feishu_provider import MultiFeishuBotManager
from agents_debate.core.message_gateway import get_message_gateway


class FeishuWebhookEvent(BaseModel):
    """Feishu webhook event model"""
    token: Optional[str] = None
    challenge: Optional[str] = None
    type: Optional[str] = None
    event: Optional[Dict[str, Any]] = None


def create_app(
    bot_manager: Optional[MultiFeishuBotManager] = None,
    verification_tokens: Optional[Dict[str, str]] = None
) -> "FastAPI":
    """Create FastAPI application for Feishu webhooks

    Args:
        bot_manager: MultiFeishuBotManager instance
        verification_tokens: Dict of bot_id -> verification_token

    Returns:
        FastAPI application
    """
    if not FASTAPI_AVAILABLE:
        raise ImportError("Please install fastapi and uvicorn: pip install fastapi uvicorn")

    app = FastAPI(title="Debate Bot Webhook Server")
    app.bot_manager = bot_manager or MultiFeishuBotManager.from_env()
    app.verification_tokens = verification_tokens or {}

    @app.get("/")
    async def root():
        """Root endpoint"""
        return {
            "service": "agents_debate webhook server",
            "status": "running",
            "timestamp": datetime.utcnow().isoformat()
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
            expected_token = app.verification_tokens.get(bot_id, os.getenv(f"FEISHU_VERIFICATION_TOKEN_{bot_id}"))
            if expected_token and event.token != expected_token:
                raise HTTPException(status_code=401, detail="Invalid token")

        # Handle URL verification challenge
        if event.type == "url_verification":
            return {"challenge": event.challenge}

        # Parse message event
        if event.type == "im.message.receive_v1" and event.event:
            try:
                message_data = bot.receive_message(event.dict())

                if message_data:
                    # Check if it's a command
                    content = message_data.get("content", "")

                    if content.startswith("/"):
                        # Handle command
                        from agents_debate.commands import handle_command
                        handle_command(content)

                        # Optionally send response back
                        bot.send_message(
                            chat_id=message_data.get("chat_id"),
                            content="Command received"
                        )
                    else:
                        # Regular message - could be processed by message gateway
                        gateway = get_message_gateway()
                        gateway.request_interrupt(content)

            except Exception as e:
                print(f"Error processing message: {e}")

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
    verification_tokens: Optional[Dict[str, str]] = None
):
    """Run webhook server

    Args:
        host: Server host
        port: Server port
        bot_manager: MultiFeishuBotManager instance
        verification_tokens: Dict of bot_id -> verification_token
    """
    if not FASTAPI_AVAILABLE:
        print("Error: FastAPI not available. Please install: pip install fastapi uvicorn")
        return

    app = create_app(bot_manager, verification_tokens)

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
        verification_tokens=verification_tokens
    )
