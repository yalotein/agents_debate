"""Feishu Bot Provider

Integrates with Feishu (Lark) platform for multi-agent bot functionality.
"""

import json
import base64
import hashlib
import hmac
import time
from typing import TYPE_CHECKING, Any, Dict, List, Optional

if TYPE_CHECKING:
    from agents_debate.agents.feishu_agent import FeishuAgent

from agents_debate.providers.feishu_message_content import parse_post_content

#: A signed request or message event older than this is a replay, not news.
MAX_EVENT_AGE_SECONDS = 300


def is_stale_message(create_time: Any) -> bool:
    """True for a message created more than MAX_EVENT_AGE_SECONDS ago.

    Feishu sends ``create_time`` in milliseconds; a replayed event keeps it.
    A missing or unparseable time counts as stale (fail closed).
    """
    try:
        return time.time() - int(create_time) / 1000 > MAX_EVENT_AGE_SECONDS
    except (TypeError, ValueError):
        return True


def is_debate_group_message(chat_id: Any, create_time: Any, group_chat_id: str) -> bool:
    """Only a fresh message from the configured group may steer the debate.

    No configured group means no chat is trusted (fail closed). Shared by the
    webhook and the long-poll transport (review RC-21, row 1.9).
    """
    return bool(group_chat_id) and chat_id == group_chat_id and not is_stale_message(create_time)


def _response_json_object(response: Any) -> Dict[str, Any]:
    """Decode a Feishu response and reject non-object JSON payloads."""
    data = response.json()
    if not isinstance(data, dict):
        raise ValueError("Feishu API returned a non-object JSON response")
    return data


_FEISHU_MESSAGE_SAFE_BYTES = 28_000


def _split_text_by_utf8_bytes(text: str, max_bytes: int = _FEISHU_MESSAGE_SAFE_BYTES) -> List[str]:
    """Split plain text on Unicode code-point boundaries under the API size limit."""
    if not text:
        return [""]
    chunks: List[str] = []
    chunk: List[str] = []
    chunk_bytes = 0
    for character in text:
        character_bytes = len(character.encode("utf-8"))
        if chunk and chunk_bytes + character_bytes > max_bytes:
            chunks.append("".join(chunk))
            chunk = []
            chunk_bytes = 0
        chunk.append(character)
        chunk_bytes += character_bytes
    if chunk:
        chunks.append("".join(chunk))
    return chunks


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

        data = _response_json_object(response)

        if data.get("code") != 0:
            raise Exception(f"Failed to get access token: {data.get('msg')}")

        access_token = data.get("tenant_access_token")
        if not isinstance(access_token, str) or not access_token:
            raise ValueError("Feishu API response did not include a tenant access token")
        self.access_token = access_token
        # Cache token with some buffer time (expires_in - 60 seconds)
        expires_in = data.get("expires_in", 7200)
        if not isinstance(expires_in, (int, float)):
            expires_in = 7200
        self.token_expires_at = current_time + expires_in - 60

        return access_token

    def get_bot_display_name(self) -> Optional[str]:
        """Return the Feishu app's configured bot name, when available.

        Debate roles and @mention routing must follow the actual app bound to
        each credential pair. Environment variable order alone is not a safe
        source of the display name.
        """
        response = requests.get(
            f"{self.base_url}/bot/v3/info",
            headers={"Authorization": f"Bearer {self._get_access_token()}"},
            timeout=(5, 15),
        )
        response.raise_for_status()
        data = _response_json_object(response)
        if data.get("code") != 0:
            raise RuntimeError(f"Feishu bot identity lookup failed (code {data.get('code')})")
        bot = data.get("bot")
        if not isinstance(bot, dict):
            return None
        name = bot.get("app_name") or bot.get("name")
        return name.strip() if isinstance(name, str) and name.strip() else None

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
        if max_retries < 1:
            raise ValueError("max_retries must be at least 1")

        if msg_type == "text":
            message_contents = [
                {"content": {"text": chunk}} for chunk in _split_text_by_utf8_bytes(content)
            ]
        elif msg_type == "interactive":
            try:
                card = json.loads(content)
            except (TypeError, json.JSONDecodeError) as exc:
                raise ValueError("interactive message content must be valid card JSON") from exc
            if not isinstance(card, dict):
                raise ValueError("interactive message card must be a JSON object")
            compact_card = json.dumps(card, ensure_ascii=False, separators=(",", ":"))
            if len(compact_card.encode("utf-8")) > _FEISHU_MESSAGE_SAFE_BYTES:
                raise ValueError("interactive message card exceeds the safe Feishu message size")
            # The legacy /message/v4/send endpoint requires the `card` field.
            message_contents = [{"card": card}]
        else:
            message_contents = [{"content": {"text": content}}]

        result: Dict[str, Any] = {}
        for message_content in message_contents:
            for attempt in range(max_retries):
                try:
                    token = self._get_access_token()
                    url = f"{self.base_url}/message/v4/send"
                    headers = {
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                    }
                    payload: Dict[str, Any] = {
                        "msg_type": msg_type,
                        "chat_id": chat_id,
                        **message_content,
                    }
                    response = requests.post(url, headers=headers, json=payload, timeout=10)
                    data = _response_json_object(response)
                    if data.get("code") == 99991663:
                        self.access_token = None
                        self.token_expires_at = 0
                    response.raise_for_status()
                    if data.get("code") != 0:
                        raise RuntimeError("Feishu rejected the message")
                    result = data
                    break
                except Exception:
                    if attempt < max_retries - 1:
                        print(f"Feishu send failed; retrying (attempt {attempt + 1})")
                        time.sleep(2**attempt)
                    else:
                        print("Feishu send failed after retries")
                        raise RuntimeError("Feishu send failed after retries") from None

        return result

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
        # v2 events carry chat_id on the message; "chat" is the legacy shape.
        chat_id = message.get("chat_id") or data.get("chat", {}).get("chat_id")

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
            except json.JSONDecodeError:
                print("Failed to parse Feishu text message JSON")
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
            except json.JSONDecodeError:
                print("Failed to parse Feishu interactive message JSON")
                content = content_str

        elif msg_type == "post":
            content_str = message.get("content", "{}")
            content, post_mentions = parse_post_content(content_str, message.get("mentions", []))
            mentions = self._parse_at_mentions({}, message)
            if not mentions:
                mentions = post_mentions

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

    def verify_event_signature(
        self, raw_body: bytes, signature: str, timestamp: str, nonce: str
    ) -> bool:
        """Verify Feishu's SHA-256 signature over the original request body."""
        if not self.encrypt_key or not all((signature, timestamp, nonce)):
            return False
        try:
            if abs(time.time() - int(timestamp)) > MAX_EVENT_AGE_SECONDS:
                return False
        except ValueError:
            return False
        signed = (timestamp + nonce + self.encrypt_key).encode("utf-8") + raw_body
        expected = hashlib.sha256(signed).hexdigest()
        return hmac.compare_digest(expected, signature)

    def decrypt_event(self, ciphertext: str) -> Dict[str, Any]:
        """Decrypt and parse an encrypted Feishu event envelope."""
        if not self.encrypt_key:
            raise ValueError("Feishu event encryption key is not configured")
        try:
            encrypted = base64.b64decode(ciphertext, validate=True)
            if len(encrypted) < 32 or (len(encrypted) - 16) % 16:
                raise ValueError("invalid encrypted event length")
            from cryptography.hazmat.primitives import padding
            from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

            key = hashlib.sha256(self.encrypt_key.encode("utf-8")).digest()
            decryptor = Cipher(algorithms.AES(key), modes.CBC(encrypted[:16])).decryptor()
            padded = decryptor.update(encrypted[16:]) + decryptor.finalize()
            unpadder = padding.PKCS7(algorithms.AES.block_size).unpadder()
            plaintext = unpadder.update(padded) + unpadder.finalize()
            result = json.loads(plaintext)
        except Exception as exc:
            raise ValueError("invalid encrypted Feishu event") from exc
        if not isinstance(result, dict):
            raise ValueError("decrypted Feishu event must be a JSON object")
        return result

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
