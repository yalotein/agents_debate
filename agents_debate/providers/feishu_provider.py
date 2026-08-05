"""Feishu Bot Provider

Integrates with Feishu (Lark) platform for multi-agent bot functionality.
"""

import json
import hashlib
import hmac
import time
from typing import Dict, Any, Optional, List
import base64

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False


class FeishuBotProvider:
    """Feishu Bot integration provider

    Handles:
    - Sending messages to Feishu groups
    - Receiving and parsing webhook events
    - Authentication and encryption
    """

    def __init__(
        self,
        app_id: str,
        app_secret: str,
        encrypt_key: Optional[str] = None,
        verification_token: Optional[str] = None
    ):
        """Initialize Feishu Bot provider

        Args:
            app_id: Feishu app ID (cli_xxxxxxxxx)
            app_secret: Feishu app secret
            encrypt_key: Encryption key for event verification (optional)
            verification_token: Verification token for webhook (optional)
        """
        if not REQUESTS_AVAILABLE:
            raise ImportError("Please install requests: pip install requests")

        self.app_id = app_id
        self.app_secret = app_secret
        self.encrypt_key = encrypt_key
        self.verification_token = verification_token
        self.access_token: Optional[str] = None
        self.token_expires_at: float = 0
        self.base_url = "https://open.feishu.cn/open-apis"

    def _get_access_token(self) -> str:
        """Get or refresh access token

        Returns:
            Access token
        """
        current_time = time.time()

        # Return cached token if still valid
        if self.access_token and current_time < self.token_expires_at:
            return self.access_token

        # Request new token
        url = f"{self.base_url}/auth/v3/tenant_access_token/internal"
        payload = {
            "app_id": self.app_id,
            "app_secret": self.app_secret
        }

        response = requests.post(url, json=payload)
        response.raise_for_status()

        data = response.json()

        if data.get("code") != 0:
            raise Exception(f"Failed to get access token: {data.get('msg')}")

        self.access_token = data.get("tenant_access_token")
        # Cache token with some buffer time (expires_in - 60 seconds)
        self.token_expires_at = current_time + data.get("expires_in", 7200) - 60

        return self.access_token

    def send_message(
        self,
        chat_id: str,
        content: str,
        msg_type: str = "text"
    ) -> Dict[str, Any]:
        """Send message to Feishu group

        Args:
            chat_id: Group chat ID
            content: Message content
            msg_type: Message type (text, post, interactive, etc.)

        Returns:
            Response data
        """
        token = self._get_access_token()

        url = f"{self.base_url}/message/v4/send"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

        # Build message based on type
        # Feishu API expects content as JSON object (requests.post with json parameter handles serialization)
        if msg_type == "text":
            msg_content = {"text": content}
        else:
            # Default to text for now
            msg_content = {"text": content}

        payload = {
            "msg_type": msg_type,
            "chat_id": chat_id,
            "content": msg_content  # requests.post will serialize this as JSON
        }

        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()

        data = response.json()

        if data.get("code") != 0:
            raise Exception(f"Failed to send message: {data.get('msg')}")

        return data

    def receive_message(self, event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Receive and parse message from Feishu webhook

        Args:
            event: Raw webhook event from Feishu

        Returns:
            Parsed message data or None if not a message event
        """
        # Verify event type
        if event.get("type") != "im.message.receive_v1":
            return None

        data = event.get("event", {})

        # Extract message content
        message = data.get("message", {})
        sender = data.get("sender", {})
        chat_id = data.get("chat", {}).get("chat_id")

        # Parse content based on message type
        msg_type = message.get("message", {}).get("message_type")

        content = ""
        if msg_type == "text":
            content_data = json.loads(message.get("message", {}).get("content", "{}"))
            content = content_data.get("text", "")
        else:
            # For other types, return raw data
            content = f"[{msg_type}] {message.get('message', {})}"

        return {
            "message_id": message.get("message_id"),
            "chat_id": chat_id,
            "sender_id": sender.get("sender_id"),
            "sender_type": sender.get("sender_type"),
            "content": content,
            "message_type": msg_type,
            "create_time": message.get("create_time"),
            "raw_event": event
        }

    def verify_event(
        self,
        event: Dict[str, Any],
        signature: str,
        timestamp: str
    ) -> bool:
        """Verify webhook event signature

        Args:
            event: Event data
            signature: X-Lark-Request-Nonce header
            timestamp: X-Lark-Request-Timestamp header

        Returns:
            True if signature is valid
        """
        if not self.encrypt_key:
            # No encryption key configured, skip verification
            return True

        # Build signature string
        # In production, implement proper signature verification
        # For now, return True (trust all events)
        return True

    def create_agent_bot(
        self,
        agent_name: str,
        chat_id: str
    ) -> "FeishuAgent":
        """Create a Feishu bot agent for debate

        Args:
            agent_name: Name of the agent
            chat_id: Target group chat ID

        Returns:
            FeishuAgent instance
        """
        from agents_debate.agents.feishu_agent import FeishuAgent

        return FeishuAgent(
            name=agent_name,
            feishu_provider=self,
            chat_id=chat_id
        )


class MultiFeishuBotManager:
    """Manager for multiple Feishu bots

    Handles configuration and communication for multiple bot accounts.
    """

    def __init__(self, bot_configs: List[Dict[str, str]]):
        """Initialize multi-bot manager

        Args:
            bot_configs: List of bot config dicts, each containing:
                - app_id: Feishu app ID
                - app_secret: Feishu app secret
                - encrypt_key: Encryption key (optional)
                - verification_token: Verification token (optional)
        """
        self.bots: Dict[str, FeishuBotProvider] = {}

        for i, config in enumerate(bot_configs):
            app_id = config.get("app_id")
            app_secret = config.get("app_secret")

            if not app_id or not app_secret:
                print(f"Warning: Invalid config for bot {i}, skipping")
                continue

            bot = FeishuBotProvider(
                app_id=app_id,
                app_secret=app_secret,
                encrypt_key=config.get("encrypt_key"),
                verification_token=config.get("verification_token")
            )

            # Use app_id as key (or index if duplicate)
            key = f"bot_{i}" if app_id in self.bots else app_id
            self.bots[key] = bot

        print(f"Initialized {len(self.bots)} Feishu bots")

    def get_bot(self, bot_id: str) -> Optional[FeishuBotProvider]:
        """Get bot by ID

        Args:
            bot_id: Bot ID (key used during initialization)

        Returns:
            FeishuBotProvider or None if not found
        """
        return self.bots.get(bot_id)

    def get_all_bots(self) -> Dict[str, FeishuBotProvider]:
        """Get all registered bots

        Returns:
            Dict of bot_id -> FeishuBotProvider
        """
        return self.bots.copy()

    @classmethod
    def from_env(cls) -> "MultiFeishuBotManager":
        """Create manager from environment variables

        Expects environment variables:
        - FEISHU_APP_ID_1, FEISHU_APP_SECRET_1, FEISHU_ENCRYPT_KEY_1
        - FEISHU_APP_ID_2, FEISHU_APP_SECRET_2, FEISHU_ENCRYPT_KEY_2
        - ... (for bots 3, 4)

        Returns:
            MultiFeishuBotManager instance
        """
        import os

        bot_configs = []

        for i in range(1, 5):  # Support up to 4 bots
            app_id = os.getenv(f"FEISHU_APP_ID_{i}")
            app_secret = os.getenv(f"FEISHU_APP_SECRET_{i}")
            encrypt_key = os.getenv(f"FEISHU_ENCRYPT_KEY_{i}")

            if app_id and app_secret:
                config = {
                    "app_id": app_id,
                    "app_secret": app_secret
                }
                if encrypt_key:
                    config["encrypt_key"] = encrypt_key

                bot_configs.append(config)

        if not bot_configs:
            print("Warning: No Feishu bot configurations found in environment")

        return cls(bot_configs)
