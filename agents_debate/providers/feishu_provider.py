"""Feishu Bot Provider

Integrates with Feishu (Lark) platform for multi-agent bot functionality.
"""

import json
import time
from typing import TYPE_CHECKING, Any, Dict, List, Optional

if TYPE_CHECKING:
    from agents_debate.agents.feishu_agent import FeishuAgent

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
        verification_token: Optional[str] = None,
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

        # Request new token (with a timeout: no default exists in requests)
        url = f"{self.base_url}/auth/v3/tenant_access_token/internal"
        payload = {"app_id": self.app_id, "app_secret": self.app_secret}

        response = requests.post(url, json=payload, timeout=(5, 30))
        response.raise_for_status()

        data = response.json()

        if data.get("code") != 0:
            raise Exception(f"Failed to get access token: {data.get('msg')}")

        self.access_token = data.get("tenant_access_token")
        # Cache token with some buffer time (expires_in - 60 seconds)
        self.token_expires_at = current_time + data.get("expires_in", 7200) - 60

        return self.access_token

    def send_message(
        self, chat_id: str, content: str, msg_type: str = "text", max_retries: int = 3
    ) -> Dict[str, Any]:
        """Send message to Feishu group with retry logic

        Args:
            chat_id: Group chat ID
            content: Message content
            msg_type: Message type (text, post, interactive, etc.)
            max_retries: Maximum retry attempts (default 3)

        Returns:
            Response data
        """
        for attempt in range(max_retries):
            try:
                token = self._get_access_token()

                url = f"{self.base_url}/message/v4/send"
                headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

                # Build message based on type
                if msg_type == "text":
                    msg_content = {"text": content}
                else:
                    # Default to text for now
                    msg_content = {"text": content}

                payload = {"msg_type": msg_type, "chat_id": chat_id, "content": msg_content}

                response = requests.post(url, headers=headers, json=payload, timeout=10)
                response.raise_for_status()

                data = response.json()

                if data.get("code") != 0:
                    raise Exception(f"Failed to send message: {data.get('msg')}")

                return data

            except Exception as e:
                # RequestException (network) and API error codes (HTTP 200
                # with code != 0) are both transient Feishu behavior: retry
                # both with backoff instead of letting the latter escape.
                if attempt < max_retries - 1:
                    wait_time = 2**attempt
                    print(
                        f"Send message failed (attempt {attempt + 1}), retrying in {wait_time}s... Error: {e}"
                    )
                    time.sleep(wait_time)
                else:
                    print(f"Send message failed after {max_retries} attempts: {e}")
                    raise

        # Should not reach here
        raise Exception("Failed to send message after retries")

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
        # Feishu API: message object directly contains message_type and content
        msg_type = message.get("message_type")

        content = ""
        mentions = []

        if msg_type == "text":
            # Parse text content (content is a JSON string)
            content_str = message.get("content", "{}")
            try:
                content_data = json.loads(content_str)
                content = content_data.get("text", "")

                # Parse mentions from text content
                # Feishu @ mentions format: @user_name or AT user_id in content
                mentions = self._parse_at_mentions(content_data, message)
            except json.JSONDecodeError as e:
                print(f"Failed to parse content JSON: {e}, content: {content_str[:200]}")
                content = content_str

        elif msg_type == "interactive":
            # Rich text/interactive message
            content_str = message.get("content", "{}")
            try:
                content_data = json.loads(content_str)
                content = content_data.get("text", "")

                # Parse mentions from elements
                elements = content_data.get("elements", [])
                for elem in elements:
                    if elem.get("tag") == "mention":
                        mentions.append(
                            {
                                "type": "user",
                                "user_id": elem.get("user_id"),
                                "user_name": elem.get("text", "").replace("@", ""),
                            }
                        )
            except json.JSONDecodeError as e:
                print(f"Failed to parse interactive content JSON: {e}")
                content = content_str

        return {
            "message_id": message.get("message_id"),
            "chat_id": chat_id,
            "sender_id": sender.get("sender_id"),
            "sender_type": sender.get("sender_type"),
            "content": content,
            "message_type": msg_type,
            "create_time": message.get("create_time"),
            "mentions": mentions,
            "parent_id": message.get("parent_id"),  # For reply messages
            "reply_to": self._parse_reply_context(message),
            "raw_event": event,
        }

    def _parse_reply_context(self, message: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Parse reply context from message

        Args:
            message: Message object from Feishu

        Returns:
            Reply context dict or None
        """
        parent_id = message.get("parent_id")

        if not parent_id:
            return None

        # Try to get parent message content if available
        parent_message = message.get("parent_message", {})

        return {
            "parent_id": parent_id,
            "parent_message_id": parent_message.get("message_id"),
            "parent_content": parent_message.get("content", ""),
            "reply_type": "thread_reply" if message.get("msg_type") == "text" else "direct_reply",
        }

    def _parse_at_mentions(
        self, content_data: Dict[str, Any], message: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Parse @ mentions from message content

        Args:
            content_data: Parsed message content
            message: Raw message object

        Returns:
            List of mention dicts with keys: type, user_id, user_name
        """
        mentions = []

        # Method 1: Parse from mentions field in message
        # Feishu API provides mentions in a separate field when users @mention actual users
        if "mentions" in message:
            for mention in message.get("mentions", []):
                mentions.append(
                    {
                        "type": mention.get("type", "user"),
                        "user_id": mention.get("id"),
                        "user_name": mention.get("name", ""),
                    }
                )

        # Method 2: Parse from text content (fallback for bots that aren't actual Feishu users)
        # Look for @user_name patterns - supports both English and Chinese names
        import re

        text = content_data.get("text", "")
        # Match @supporters, @反对者, @Bot_1, @中立者, etc.
        # \w matches word characters (a-z, A-Z, 0-9, _)
        # [一-鿿] matches Chinese characters
        at_pattern = r"@(\w+|[一-鿿]+)"
        at_matches = re.findall(at_pattern, text)

        for match in at_matches:
            # Check if this user is already in mentions (avoid duplicates)
            if not any(m.get("user_name") == match for m in mentions):
                mentions.append(
                    {
                        "type": "text_mention",
                        "user_id": None,  # ID not available from text
                        "user_name": match,
                    }
                )

        # Method 3: Parse from content_data.mentions (if available in the JSON content)
        # Some Feishu message formats include mentions in the content JSON
        if "mentions" in content_data:
            for mention in content_data.get("mentions", []):
                mention_name = mention.get("name", "") or mention.get("key", "")
                # Avoid duplicates
                if mention_name and not any(m.get("user_name") == mention_name for m in mentions):
                    mentions.append(
                        {
                            "type": mention.get("type", "user"),
                            "user_id": mention.get("id"),
                            "user_name": mention_name,
                        }
                    )

        return mentions

    def parse_at_mentions(self, event: Dict[str, Any]) -> List[str]:
        """Parse @ mentions from Feishu event (public interface)

        Args:
            event: Raw webhook event from Feishu

        Returns:
            List of mentioned user names
        """
        parsed = self.receive_message(event)
        if not parsed:
            return []

        mentions = parsed.get("mentions", [])
        return [m.get("user_name", "") for m in mentions if m.get("user_name")]

    def verify_event(self, event: Dict[str, Any], signature: str, timestamp: str) -> bool:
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

    def create_agent_bot(self, agent_name: str, chat_id: str) -> "FeishuAgent":
        """Create a Feishu bot agent for debate

        Args:
            agent_name: Name of the agent
            chat_id: Target group chat ID

        Returns:
            FeishuAgent instance
        """
        from agents_debate.agents.feishu_agent import FeishuAgent

        return FeishuAgent(name=agent_name, feishu_provider=self, chat_id=chat_id)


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
        self.app_id_to_index: Dict[str, str] = {}  # app_id -> bot_0, bot_1, etc.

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
                verification_token=config.get("verification_token"),
            )

            # Use both app_id and bot_X as keys
            index_key = f"bot_{i}"
            self.bots[index_key] = bot
            self.bots[app_id] = bot  # Also store by app_id for direct lookup
            self.app_id_to_index[app_id] = index_key

        print(f"Initialized {len(self.bots)//2} Feishu bots (stored by both app_id and index)")

    def get_bot(self, bot_id: str) -> Optional[FeishuBotProvider]:
        """Get bot by ID

        Args:
            bot_id: Bot ID (can be app_id like "cli_..." or index like "bot_0")

        Returns:
            FeishuBotProvider or None if not found
        """
        # Direct lookup (works for both app_id and bot_X)
        return self.bots.get(bot_id)

    def get_all_bots(self) -> Dict[str, FeishuBotProvider]:
        """Get all registered bots

        Returns:
            Dict of bot_id -> FeishuBotProvider (only returns index keys like bot_0, bot_1, etc.)
        """
        # Only return index keys to avoid duplicates
        return {k: v for k, v in self.bots.items() if k.startswith("bot_")}

    @classmethod
    def from_env(cls) -> "MultiFeishuBotManager":
        """Create manager from environment variables

        Expects environment variables:
        - FEISHU_APP_ID_1, FEISHU_APP_SECRET_1, FEISHU_ENCRYPT_KEY_1,
          FEISHU_VERIFICATION_TOKEN_1
        - ... (for bots 2, 3, 4)

        The verification token is loaded here so the webhook server can
        require it; without this the server had no token to compare against
        and every event passed.

        Returns:
            MultiFeishuBotManager instance
        """
        import os

        bot_configs = []

        for i in range(1, 5):  # Support up to 4 bots
            app_id = os.getenv(f"FEISHU_APP_ID_{i}")
            app_secret = os.getenv(f"FEISHU_APP_SECRET_{i}")
            encrypt_key = os.getenv(f"FEISHU_ENCRYPT_KEY_{i}")
            verification_token = os.getenv(f"FEISHU_VERIFICATION_TOKEN_{i}")

            if app_id and app_secret:
                config = {"app_id": app_id, "app_secret": app_secret}
                if encrypt_key:
                    config["encrypt_key"] = encrypt_key
                if verification_token:
                    config["verification_token"] = verification_token

                bot_configs.append(config)

        if not bot_configs:
            print("Warning: No Feishu bot configurations found in environment")

        return cls(bot_configs)
