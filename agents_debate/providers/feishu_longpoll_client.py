"""Feishu Long Poll Client

Implements long polling to receive Feishu events without needing a public webhook URL.
"""

import json
import logging
import threading
import time
from typing import Any, Dict, List, Optional

try:
    import requests

    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

from agents_debate.core.message_gateway import get_message_gateway

logger = logging.getLogger(__name__)

# (connect, read) budget for every Feishu HTTP call. `requests` has no default
# timeout: without this, one half-open socket wedges the poll thread forever
# and interrupts die silently (review 2026-10-04 H-08).
REQUEST_TIMEOUT = (5, 30)


class FeishuLongPollClient:
    """Feishu long poll client for receiving events

    Uses HTTP long polling to receive events from Feishu without requiring
    a public webhook URL.
    """

    def __init__(
        self,
        app_id: str,
        app_secret: str,
        encrypt_key: Optional[str] = None,
        verification_token: Optional[str] = None,
        bot_name_mapping: Optional[Dict[str, str]] = None,
    ):
        """Initialize Feishu long poll client

        Args:
            app_id: Feishu app ID
            app_secret: Feishu app secret
            encrypt_key: Encryption key (optional)
            verification_token: Verification token (optional)
            bot_name_mapping: Dict mapping bot names to display names
        """
        if not REQUESTS_AVAILABLE:
            raise ImportError("requests is required. Install with: pip install requests")

        self.app_id = app_id
        self.app_secret = app_secret
        self.encrypt_key = encrypt_key
        self.verification_token = verification_token
        self.bot_name_mapping = bot_name_mapping or {}

        self.access_token = None
        self.token_expires_at = 0
        self.running = False
        self.message_gateway = get_message_gateway()

        # 去重：记录已处理的消息ID
        # insertion-ordered (OrderedDict semantics) for oldest-first eviction
        self.processed_message_ids: Dict[str, bool] = {}
        self.consecutive_poll_failures = 0

    def _get_access_token(self) -> str:
        """Get or refresh access token"""
        current_time = time.time()

        if self.access_token and current_time < self.token_expires_at:
            return self.access_token

        url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        payload = {"app_id": self.app_id, "app_secret": self.app_secret}

        response = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()

        data = response.json()

        if data.get("code") != 0:
            raise Exception(f"Failed to get access token: {data.get('msg')}")

        self.access_token = data.get("tenant_access_token")
        self.token_expires_at = current_time + data.get("expires_in", 7200) - 60

        return self.access_token

    def _get_message_history(self, chat_id: str, start_time: Optional[str] = None) -> List[Dict]:
        """Get message history from a chat

        Args:
            chat_id: Chat ID
            start_time: Optional start time for filtering

        Returns:
            List of messages
        """
        token = self._get_access_token()

        url = "https://open.feishu.cn/open-apis/im/v1/messages"
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

        all_messages = []
        page_token = None
        max_pages = 10  # 最多翻10页，防止无限循环
        page_count = 0

        while page_count < max_pages:
            params = {
                "container_id_type": "chat",
                "container_id": chat_id,
                "page_size": 50,  # 增加每页大小到50
            }

            if start_time:
                params["start_time"] = start_time

            if page_token:
                params["page_token"] = page_token

            response = requests.get(url, headers=headers, params=params, timeout=REQUEST_TIMEOUT)
            data = response.json()

            logger.debug(
                "API response code: %s, items: %s",
                data.get("code"),
                len(data.get("data", {}).get("items", [])),
            )

            if start_time:
                logger.debug("Fetching messages with start_time=%s", start_time)

            if data.get("code") != 0:
                # Check for permission errors
                if data.get("code") == 230027:
                    logger.error("❌ Permission Error: Missing required scope")
                    logger.error("Please add 'im:message:group_msg' permission to your Feishu app")
                    logger.error(
                        "Go to: https://open.feishu.cn/app/%s/app/config/permission",
                        self.app_id,
                    )
                break

            items = data.get("data", {}).get("items", [])
            if not items:
                break

            all_messages.extend(items)
            page_count += 1

            # 检查是否还有更多页
            has_more = data.get("data", {}).get("has_more", False)
            page_token = data.get("data", {}).get("page_token")

            if not has_more or not page_token:
                break

        return all_messages

    def _parse_at_mentions(self, content: str, message_data: Dict[str, Any]) -> List[Dict]:
        """Parse @ mentions from message content"""
        mentions = []

        if "mentions" in message_data:
            for mention in message_data.get("mentions", []):
                mentions.append(
                    {
                        "type": mention.get("type", "user"),
                        "user_id": mention.get("id"),
                        "user_name": mention.get("name", ""),
                    }
                )

        import re

        at_pattern = r"@(\w+)"
        at_matches = re.findall(at_pattern, content)

        for match in at_matches:
            if not any(m.get("user_name") == match for m in mentions):
                mentions.append({"type": "user", "user_id": None, "user_name": match})

        return mentions

    def _handle_message(self, message: Dict[str, Any]):
        """Handle a received message"""
        try:
            # 消息去重：检查是否已处理过
            message_id = message.get("message_id")
            if message_id and message_id in self.processed_message_ids:
                return  # Skip silently for duplicate messages

            # 标记消息为已处理
            if message_id:
                self.processed_message_ids[message_id] = True
                # 限制大小，避免内存无限增长。必须按插入顺序淘汰最旧的：
                # 之前用 set(list(...)[]) 淘汰的是哈希序的任意元素，刚处理
                # 过的消息可能被误删，导致重复投递（重复打断）。
                if len(self.processed_message_ids) > 1000:
                    while len(self.processed_message_ids) > 500:
                        oldest = next(iter(self.processed_message_ids))
                        del self.processed_message_ids[oldest]

            # Ignore anything a bot said. The webhook path already does this;
            # without it here the debaters' own replies come back through the
            # poll and interrupt the debate they are having.
            sender = message.get("sender") or {}
            sender_type = sender.get("sender_type") or sender.get("id_type") or ""
            if sender_type == "app":
                logger.info("Ignoring message from bot/app")
                return

            # Raw message dumps live at DEBUG (DEBATE_DEBUG=1): they carry
            # user content and full payloads.
            logger.debug("Raw message keys: %s", message.keys())
            logger.debug("msg_type: %s", message.get("msg_type"))

            # Check if this is a reply message
            parent_id = message.get("parent_id")
            if parent_id:
                logger.debug("This is a REPLY message, parent_id: %s", parent_id)

            msg_type = message.get("msg_type", "")
            content = ""
            mentions = []

            if msg_type == "text":
                body = message.get("body", {})
                logger.debug("body keys: %s", body.keys())

                content_str = body.get("content", "")
                logger.debug("content raw: %s", content_str[:200])

                # Parse content JSON
                try:
                    if isinstance(content_str, str):
                        content_data = json.loads(content_str)
                    else:
                        content_data = content_str

                    content = content_data.get("text", "")
                    logger.debug("text content: %s", content[:200])

                    # Check for mentions in content_data
                    if "mentions" in content_data:
                        for mention in content_data.get("mentions", []):
                            mentions.append(
                                {
                                    "type": "user",
                                    "user_id": mention.get("id"),
                                    "user_name": mention.get("name", ""),
                                }
                            )
                            logger.debug("Found mention: %s", mention)

                    # Also check for mention elements in rich text
                    if "elements" in content_data:
                        for elem in content_data.get("elements", []):
                            if elem.get("tag") == "mention":
                                user_name = elem.get("text", "").replace("@", "")
                                mentions.append(
                                    {
                                        "type": "user",
                                        "user_id": elem.get("user_id"),
                                        "user_name": user_name,
                                    }
                                )
                                logger.debug("Found element mention: %s", elem)

                except Exception as e:
                    logger.debug("Error parsing content: %s", e)
                    content = content_str

            # Check root level mentions
            if "mentions" in message:
                for mention in message.get("mentions", []):
                    mentions.append(
                        {
                            "type": "user",
                            "user_id": mention.get("id"),
                            "user_name": mention.get("name", ""),
                        }
                    )
                logger.debug("Found root level mentions: %s", message.get("mentions"))

            # IMPORTANT: Fallback to text-based @ detection
            # This allows @mentions to work even for non-Feishu-members
            if not mentions and content:
                import re

                # Match @支持者, @反对者, @中立者, @Bot_1, @Bot_2, @Bot_3, etc.
                text_at_pattern = r"@(支持者|反对者|中立者|Bot_\d+|[\w一-鿿]+)"
                text_matches = re.findall(text_at_pattern, content)

                for match in text_matches:
                    # Map display names to internal names
                    display_to_internal = {"支持者": "Bot_1", "反对者": "Bot_2", "中立者": "Bot_3"}
                    internal_name = display_to_internal.get(match, match)
                    display_name = match

                    mentions.append(
                        {
                            "type": "text_mention",
                            "user_id": None,
                            "user_name": display_name,
                            "internal_name": internal_name,
                        }
                    )
                    logger.debug(
                        "Found text-based @mention: @%s -> %s", display_name, internal_name
                    )

            # Fallback: parse @mentions from text (original regex)
            if not mentions:
                mentions = self._parse_at_mentions(content, message)

            logger.debug("New message: %s", content[:100])
            logger.debug("Mentions: %s", [m.get("user_name") for m in mentions])

            gateway = get_message_gateway()
            current_speaker = getattr(gateway, "current_speaker", None)
            logger.debug(
                "Current speaker from gateway: %s, gateway ID: %s", current_speaker, id(gateway)
            )

            reverse_mapping = {v: k for k, v in self.bot_name_mapping.items()}

            if mentions:
                mentioned_names = [m.get("user_name", "") for m in mentions]
                mentioned_internal_names = [
                    reverse_mapping.get(name, name) for name in mentioned_names
                ]

                current_speaker_display = (
                    self.bot_name_mapping.get(current_speaker, current_speaker)
                    if current_speaker
                    else None
                )

                was_mentioned = (
                    current_speaker in mentioned_names
                    or current_speaker in mentioned_internal_names
                    or current_speaker_display in mentioned_names
                )

                if current_speaker and was_mentioned:
                    logger.info(
                        "@%s (%s) was mentioned - interrupting",
                        current_speaker,
                        current_speaker_display,
                    )
                    logger.debug("Calling gateway.request_interrupt, gateway ID: %s", id(gateway))
                    result = gateway.request_interrupt(
                        message=f"@{current_speaker_display or current_speaker} 被艾特 - {content}",
                        source="at_trigger",
                        target_agent=current_speaker,  # Pass target agent
                    )
                    logger.debug("gateway.request_interrupt returned: %s", result)
                else:
                    target_agent = (
                        mentioned_internal_names[0]
                        if mentioned_internal_names
                        else mentioned_names[0]
                    )
                    target_display = mentioned_names[0]

                    logger.info(
                        "Queuing message for %s (display: %s)", target_agent, target_display
                    )
                    message_data = {
                        "content": content,
                        "sender_id": message.get("sender", {}).get("id"),
                        "chat_id": message.get("chat_id"),
                        "mentions": mentions,
                    }
                    gateway.queue_message_for_agent(target_agent, message_data)

                    logger.info("Requesting interrupt for @%s -> %s", target_display, target_agent)
                    gateway.request_interrupt(
                        message=f"@{target_display} 被艾特，轮到他们发言",
                        source="at_trigger",
                        target_agent=target_agent,  # Pass target agent
                    )
            else:
                logger.info("Regular message, requesting interrupt")
                gateway.request_interrupt(content)

        except Exception as e:
            logger.error("Error handling message: %s", e)

    def start_polling(self, chat_id: str, poll_interval: int = 3, ignore_history: bool = True):
        """Start polling for new messages in a chat

        Args:
            chat_id: Chat ID to monitor
            poll_interval: Polling interval in seconds
            ignore_history: If True, ignore messages before polling starts
        """
        logger.info("Starting polling for chat %s...", chat_id)
        self.running = True

        if ignore_history:
            # Get current timestamp in milliseconds to ignore historical messages
            self.start_timestamp = int(time.time() * 1000)
            logger.info("Will ignore messages before %s", self.start_timestamp)
        else:
            self.start_timestamp = None

        while self.running:
            try:
                # Don't pass start_time to API, filter in code instead
                messages = self._get_message_history(chat_id, None)
                self.consecutive_poll_failures = 0  # a clean fetch clears the wedge counter
                logger.info("Polling returned %s messages", len(messages))

                if messages:
                    # Debug: log first message's create_time
                    if messages and self.start_timestamp:
                        first_msg_time = messages[0].get("create_time")
                        logger.debug(
                            "First message create_time: %s, type: %s",
                            first_msg_time,
                            type(first_msg_time),
                        )
                        logger.debug("Our start_timestamp: %s", self.start_timestamp)

                    # Filter messages by timestamp if ignore_history is enabled
                    if self.start_timestamp:
                        new_messages = [
                            msg
                            for msg in messages
                            if int(msg.get("create_time", "0")) > self.start_timestamp
                        ]
                        logger.info("After filtering: %s new messages", len(new_messages))
                    else:
                        new_messages = messages

                    # Process new messages
                    for msg in reversed(new_messages):  # Process oldest first
                        self._handle_message(msg)

                time.sleep(poll_interval)

            except Exception as e:
                self.consecutive_poll_failures += 1
                logger.exception(
                    "Polling error (%s consecutive): %s", self.consecutive_poll_failures, e
                )
                time.sleep(5)

        logger.info("Stopped polling for chat %s", chat_id)

    def stop(self):
        """Stop polling"""
        self.running = False
        logger.info("Stopping polling...")


class MultiFeishuLongPollClient:
    """Manager for multiple Feishu long poll clients"""

    def __init__(
        self, bot_configs: List[Dict[str, str]], bot_name_mapping: Optional[Dict[str, str]] = None
    ):
        """Initialize multi-bot long poll manager

        Args:
            bot_configs: List of bot config dicts
            bot_name_mapping: Dict mapping bot names to display names
        """
        self.clients = []
        self.bot_name_mapping = bot_name_mapping or {}

        for config in bot_configs:
            app_id = config.get("app_id")
            app_secret = config.get("app_secret")
            encrypt_key = config.get("encrypt_key")
            verification_token = config.get("verification_token")

            if not app_id or not app_secret:
                logger.warning("Invalid config, skipping")
                continue

            client = FeishuLongPollClient(
                app_id=app_id,
                app_secret=app_secret,
                encrypt_key=encrypt_key,
                verification_token=verification_token,
                bot_name_mapping=self.bot_name_mapping,
            )
            self.clients.append(client)

        logger.info("Initialized %s Feishu long poll clients", len(self.clients))

    def start_polling_all(self, chat_id: str, poll_interval: int = 3, ignore_history: bool = True):
        """Start polling for all clients

        Args:
            chat_id: Chat ID to monitor
            poll_interval: Polling interval in seconds
            ignore_history: If True, ignore messages before polling starts
        """
        self.threads = []

        for client in self.clients:
            thread = threading.Thread(
                target=client.start_polling,
                args=(chat_id, poll_interval, ignore_history),
                daemon=True,
            )
            thread.start()
            self.threads.append(thread)
            logger.info("Started poll thread for %s", client.app_id)

    def stop_all(self):
        """Stop all polling clients"""
        for client in self.clients:
            client.stop()

        for thread in self.threads:
            thread.join(timeout=2)

        logger.info("Stopped all long poll clients")

    @classmethod
    def from_env(
        cls, bot_name_mapping: Optional[Dict[str, str]] = None
    ) -> "MultiFeishuLongPollClient":
        """Create manager from environment variables

        Args:
            bot_name_mapping: Dict mapping bot names to display names

        Returns:
            MultiFeishuLongPollClient instance
        """
        import os

        bot_configs = []

        for i in range(1, 5):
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
            logger.warning("No Feishu bot configurations found in environment")

        return cls(bot_configs, bot_name_mapping)


if __name__ == "__main__":
    import os
    import sys

    from dotenv import load_dotenv

    # Script entry point: configure logging here (INFO; DEBUG with
    # DEBATE_DEBUG=1 so the raw-payload dumps become visible).
    logging.basicConfig(level=logging.DEBUG if os.getenv("DEBATE_DEBUG") == "1" else logging.INFO)

    load_dotenv()

    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")

    if not chat_id:
        logger.error("Error: FEISHU_GROUP_CHAT_ID not set")
        sys.exit(1)

    bot_name_mapping = {"Bot_1": "支持者", "Bot_2": "反对者", "Bot_3": "中立者"}

    manager = MultiFeishuLongPollClient.from_env(bot_name_mapping=bot_name_mapping)

    logger.info("Starting long poll clients...")
    logger.info("Monitoring chat: %s", chat_id)
    logger.info("Press Ctrl+C to stop")

    manager.start_polling_all(chat_id)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Stopping...")
        manager.stop_all()
