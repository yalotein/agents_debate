"""Feishu Long Poll Client

Implements long polling to receive Feishu events without needing a public webhook URL.
"""

import json
import os
import logging
import threading
import time
from typing import Any, Dict, List, Optional, Union

try:
    import requests

    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

from agents_debate.core.message_gateway import get_message_gateway
from agents_debate.i18n import tr
from agents_debate.providers.feishu_provider import is_debate_group_message
from agents_debate.providers.feishu_message_content import parse_post_content

logger = logging.getLogger(__name__)

# (connect, read) budget for every Feishu HTTP call. `requests` has no default
# timeout: without this, one half-open socket wedges the poll thread forever
# and interrupts die silently (review 2026-10-04 H-08).
REQUEST_TIMEOUT = (5, 30)
DEFAULT_BOT_NAME_MAPPING = {
    "Bot_1": "支持者",
    "Bot_2": "反对者",
    "Bot_3": "中立者",
    "Bot_4": "研究员",
}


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

        self.access_token: Optional[str] = None
        self.token_expires_at = 0
        self.start_timestamp: Optional[int] = None
        self.running = False
        self.message_gateway = get_message_gateway()

        # 去重：记录已处理的消息ID
        # insertion-ordered (OrderedDict semantics) for oldest-first eviction
        self.processed_message_ids: Dict[str, bool] = {}
        self.processed_message_ids_lock = threading.Lock()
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

        access_token = data.get("tenant_access_token")
        if not isinstance(access_token, str) or not access_token:
            raise ValueError("Feishu token response did not contain a tenant_access_token")
        self.access_token = access_token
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
            params: Dict[str, Union[str, int]] = {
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
                error_code = data.get("code")
                # Check for permission errors
                if error_code == 230027:
                    logger.error(
                        "Feishu message-history access denied; check the app's group-message scope"
                    )
                if error_code == 99991663:
                    # The token can expire or be revoked before its cached
                    # expiry. Let the next bounded poll attempt fetch a new one.
                    self.access_token = None
                    self.token_expires_at = 0
                # Do not turn an API error into a successful empty poll: the
                # caller must retain/advance its visible failure counter.
                raise RuntimeError(f"Feishu message history request failed (code {error_code})")

            response.raise_for_status()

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

    def _resolve_mentioned_agents(self, mentions: List[Dict[str, Any]]) -> List[str]:
        """Resolve configured display/internal names, preserving mention order."""

        def normalize(value: Any) -> str:
            return " ".join(str(value or "").split()).casefold()

        display_to_internal = {
            normalize(display): internal
            for internal, display in self.bot_name_mapping.items()
            if normalize(display)
        }
        internal_names = {normalize(internal): internal for internal in self.bot_name_mapping}
        legacy_roles = {"支持者": "Bot_1", "反对者": "Bot_2", "中立者": "Bot_3"}
        resolved: List[str] = []
        seen = set()
        for mention in mentions:
            name = str(mention.get("user_name", "") or "")
            key = normalize(name)
            target = display_to_internal.get(key) or internal_names.get(key)
            if target is None:
                if self.bot_name_mapping:
                    # With an explicit participant map, never route arbitrary
                    # Feishu names to a graph node. This matches webhook's
                    # known-target-only behavior.
                    continue
                target = mention.get("internal_name") or legacy_roles.get(name) or name
            if target and target not in seen:
                seen.add(target)
                resolved.append(target)
        return resolved

    def _handle_message(self, message: Dict[str, Any]):
        """Handle a received message"""
        try:
            # 消息去重：检查是否已处理过
            message_id = message.get("message_id")
            if message_id:
                # Multiple bot pollers share this registry. Reserve atomically
                # so one user command is dispatched only once process-wide.
                with self.processed_message_ids_lock:
                    if message_id in self.processed_message_ids:
                        return  # Skip silently if another poller already handled it
                    self.processed_message_ids[message_id] = True
                    # Keep bounded insertion order and evict the oldest IDs.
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
            logger.debug("Received Feishu message")

            # Same door as the webhook: configured group only, no stale replays.
            if not is_debate_group_message(
                message.get("chat_id"),
                message.get("create_time"),
                (os.getenv("FEISHU_GROUP_CHAT_ID") or "").strip(),
            ):
                logger.info("Ignoring message outside the debate group or too old")
                return

            # Check if this is a reply message
            parent_id = message.get("parent_id")
            if parent_id:
                logger.debug("Received a Feishu reply message")

            msg_type = message.get("msg_type", "")
            content = ""
            mentions = []

            if msg_type == "text":
                body = message.get("body", {})
                content_str = body.get("content", "")

                # Parse content JSON
                try:
                    if isinstance(content_str, str):
                        content_data = json.loads(content_str)
                    else:
                        content_data = content_str

                    content = content_data.get("text", "")
                    rich_text_parts = []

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

                    # Also check for mention elements in rich text
                    if "elements" in content_data:
                        for elem in content_data.get("elements", []):
                            if not isinstance(elem, dict):
                                continue
                            if elem.get("tag") == "text":
                                rich_text_parts.append(str(elem.get("text", "")))
                            elif elem.get("tag") == "mention":
                                user_name = elem.get("text", "").replace("@", "")
                                rich_text_parts.append(str(elem.get("text", "")))
                                mentions.append(
                                    {
                                        "type": "user",
                                        "user_id": elem.get("user_id"),
                                        "user_name": user_name,
                                    }
                                )
                    if not content and rich_text_parts:
                        content = "".join(rich_text_parts)

                except Exception:
                    logger.debug("Failed to parse Feishu message content")
                    content = content_str
            elif msg_type == "post":
                body = message.get("body", {})
                content, mentions = parse_post_content(
                    body.get("content", "{}"), message.get("mentions", [])
                )

            # Match the webhook transport: slash commands control the shared
            # debate gateway and must not be treated as ordinary interrupts.
            if content.startswith("/"):
                from agents_debate.commands import handle_command

                handle_command(content)
                return

            if "mentions" in message:
                for mention in message.get("mentions", []):
                    mentions.append(
                        {
                            "type": "user",
                            "user_id": mention.get("id"),
                            "user_name": mention.get("name", ""),
                        }
                    )

            if not mentions and content:
                import re

                # Match @支持者, @反对者, @中立者, @Bot_1, @Bot_2, @Bot_3, etc.
                text_at_pattern = r"@(支持者|反对者|中立者|Bot_\d+|[\w一-鿿]+)"
                text_matches = re.findall(text_at_pattern, content)

                for match in text_matches:
                    # Configured mappings override compatibility aliases.
                    display_to_internal = {
                        display: internal for internal, display in self.bot_name_mapping.items()
                    }
                    internal_name = display_to_internal.get(match) or {
                        "支持者": "Bot_1",
                        "反对者": "Bot_2",
                        "中立者": "Bot_3",
                    }.get(match, match)
                    display_name = match

                    mentions.append(
                        {
                            "type": "text_mention",
                            "user_id": None,
                            "user_name": display_name,
                            "internal_name": internal_name,
                        }
                    )

            if not mentions:
                mentions = self._parse_at_mentions(content, message)

            logger.debug("Parsed Feishu message and mention metadata")

            gateway = get_message_gateway()
            current_speaker = getattr(gateway, "current_speaker", None)

            if mentions:
                mentioned_names = [m.get("user_name", "") for m in mentions]
                mentioned_internal_names = self._resolve_mentioned_agents(mentions)

                if not mentioned_internal_names:
                    # Unknown @names are ordinary user input, not agent IDs.
                    gateway.request_interrupt(content)
                    return

                current_speaker_display = (
                    self.bot_name_mapping.get(current_speaker, current_speaker)
                    if current_speaker
                    else None
                )

                was_mentioned = current_speaker in mentioned_internal_names

                if current_speaker and was_mentioned:
                    message_data = {
                        "content": content,
                        "sender_id": message.get("sender", {}).get("id"),
                        "chat_id": message.get("chat_id"),
                        "mentions": mentions,
                    }
                    for target_agent in mentioned_internal_names:
                        if target_agent != current_speaker:
                            gateway.queue_message_for_agent(target_agent, message_data)
                    gateway.request_interrupt(
                        message=tr(
                            "bridge.feishu.notice.mentioned_current",
                            gateway.language,
                            name=current_speaker_display or current_speaker,
                            content=content,
                        ),
                        source="at_trigger",
                        target_agent=current_speaker,  # Pass target agent
                    )
                else:
                    target_agent = (
                        mentioned_internal_names[0]
                        if mentioned_internal_names
                        else mentioned_names[0]
                    )
                    target_display = mentioned_names[0]

                    message_data = {
                        "content": content,
                        "sender_id": message.get("sender", {}).get("id"),
                        "chat_id": message.get("chat_id"),
                        "mentions": mentions,
                    }
                    for target in mentioned_internal_names or [target_agent]:
                        gateway.queue_message_for_agent(target, message_data)

                    logger.info(
                        "Feishu mention routed to %s (current speaker: %s)",
                        target_agent,
                        current_speaker or "none",
                    )

                    gateway.request_interrupt(
                        message=tr(
                            "bridge.feishu.notice.mentioned_next",
                            gateway.language,
                            name=target_display,
                        ),
                        source="at_trigger",
                        target_agent=target_agent,  # Pass target agent
                    )
            else:
                logger.info("Regular message, requesting interrupt")
                gateway.request_interrupt(content)

        except Exception:
            logger.error("Failed to handle Feishu message")

    def start_polling(self, chat_id: str, poll_interval: int = 3, ignore_history: bool = True):
        """Start polling for new messages in a chat

        Args:
            chat_id: Chat ID to monitor
            poll_interval: Polling interval in seconds
            ignore_history: If True, ignore messages before polling starts
        """
        logger.info("Starting Feishu message polling")
        self.running = True

        if ignore_history:
            # Get current timestamp in milliseconds to ignore historical messages
            self.start_timestamp = int(time.time() * 1000)
            logger.info("Historical Feishu messages will be ignored")
            # Feishu's history API takes seconds. Overlap a small window and
            # rely on message-ID deduplication so polling does not reread the
            # entire group history on every iteration.
            start_time = str(max(0, int(time.time()) - 2))
        else:
            self.start_timestamp = None
            start_time = None

        while self.running:
            try:
                messages = self._get_message_history(chat_id, start_time)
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

                # Keep a two-second overlap to cover clock-second boundaries
                # and transient pagination timing; IDs make repeats harmless.
                start_time = str(max(0, int(time.time()) - 2))

                time.sleep(poll_interval)

            except Exception:
                self.consecutive_poll_failures += 1
                logger.error(
                    "Feishu polling request failed (%s consecutive failures)",
                    self.consecutive_poll_failures,
                )
                time.sleep(5)

        logger.info("Stopped Feishu message polling")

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

        # Every bot polls the same group. Share one bounded deduplication
        # registry so a user event cannot dispatch once per bot client.
        if self.clients:
            shared_ids = self.clients[0].processed_message_ids
            shared_lock = self.clients[0].processed_message_ids_lock
            for client in self.clients[1:]:
                client.processed_message_ids = shared_ids
                client.processed_message_ids_lock = shared_lock

        logger.info("Initialized %s Feishu long poll clients", len(self.clients))

    def start_polling_all(self, chat_id: str, poll_interval: int = 3, ignore_history: bool = True):
        """Start one reader for the shared group history.

        Args:
            chat_id: Chat ID to monitor.
            poll_interval: Polling interval in seconds.
            ignore_history: If True, ignore messages before polling starts.
        """
        self.threads = []

        # Every configured bot sees the same group history. One reader is
        # enough to route commands and mentions into this process-local
        # gateway; parallel readers only duplicate API calls and race over
        # the shared message-ID registry.
        if not self.clients:
            return
        thread = threading.Thread(
            target=self.clients[0].start_polling,
            args=(chat_id, poll_interval, ignore_history),
            daemon=True,
        )
        thread.start()
        self.threads.append(thread)
        logger.info("Started one Feishu poll thread")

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

    bot_name_mapping = DEFAULT_BOT_NAME_MAPPING

    manager = MultiFeishuLongPollClient.from_env(bot_name_mapping=bot_name_mapping)

    logger.info("Starting long poll clients...")
    logger.info("Monitoring Feishu chat")
    logger.info("Press Ctrl+C to stop")

    manager.start_polling_all(chat_id)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Stopping...")
        manager.stop_all()
