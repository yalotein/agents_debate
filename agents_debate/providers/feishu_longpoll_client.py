"""Feishu Long Poll Client

Implements long polling to receive Feishu events without needing a public webhook URL.
"""

import json
import threading
import time
from typing import Any, Dict, List, Optional

try:
    import requests

    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

from agents_debate.core.message_gateway import get_message_gateway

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

            print(
                f"[LongPoll] API response code: {data.get('code')}, items: {len(data.get('data', {}).get('items', []))}"
            )

            if start_time:
                print(f"[LongPoll] Fetching messages with start_time={start_time}")

            if data.get("code") != 0:
                # Check for permission errors
                if data.get("code") == 230027:
                    print("[LongPoll] ❌ Permission Error: Missing required scope")
                    print(
                        "[LongPoll] Please add 'im:message:group_msg' permission to your Feishu app"
                    )
                    print(
                        f"[LongPoll] Go to: https://open.feishu.cn/app/{self.app_id}/app/config/permission"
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
                print("[LongPoll] Ignoring message from bot/app")
                return

            # DEBUG: Log raw message structure
            print(f"[LongPoll DEBUG] Raw message keys: {message.keys()}")
            print(f"[LongPoll DEBUG] msg_type: {message.get('msg_type')}")

            # Check if this is a reply message
            parent_id = message.get("parent_id")
            if parent_id:
                print(f"[LongPoll DEBUG] This is a REPLY message, parent_id: {parent_id}")

            msg_type = message.get("msg_type", "")
            content = ""
            mentions = []

            if msg_type == "text":
                body = message.get("body", {})
                print(f"[LongPoll DEBUG] body keys: {body.keys()}")

                content_str = body.get("content", "")
                print(f"[LongPoll DEBUG] content raw: {content_str[:200]}")

                # Parse content JSON
                try:
                    if isinstance(content_str, str):
                        content_data = json.loads(content_str)
                    else:
                        content_data = content_str

                    content = content_data.get("text", "")
                    print(f"[LongPoll DEBUG] text content: {content[:200]}")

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
                            print(f"[LongPoll DEBUG] Found mention: {mention}")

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
                                print(f"[LongPoll DEBUG] Found element mention: {elem}")

                except Exception as e:
                    print(f"[LongPoll DEBUG] Error parsing content: {e}")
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
                print(f"[LongPoll DEBUG] Found root level mentions: {message.get('mentions')}")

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
                    print(
                        f"[LongPoll DEBUG] Found text-based @mention: @{display_name} -> {internal_name}"
                    )

            # Fallback: parse @mentions from text (original regex)
            if not mentions:
                mentions = self._parse_at_mentions(content, message)

            print(f"[LongPoll] New message: {content[:100]}")
            print(f"[LongPoll] Mentions: {[m.get('user_name') for m in mentions]}")

            gateway = get_message_gateway()
            current_speaker = getattr(gateway, "current_speaker", None)
            print(
                f"[LongPoll] Current speaker from gateway: {current_speaker}, gateway ID: {id(gateway)}"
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
                    print(
                        f"[LongPoll] @{current_speaker} ({current_speaker_display}) was mentioned - interrupting"
                    )
                    print(
                        f"[LongPoll] Calling gateway.request_interrupt, gateway ID: {id(gateway)}"
                    )
                    result = gateway.request_interrupt(
                        message=f"@{current_speaker_display or current_speaker} 被艾特 - {content}",
                        source="at_trigger",
                        target_agent=current_speaker,  # Pass target agent
                    )
                    print(f"[LongPoll] gateway.request_interrupt returned: {result}")
                else:
                    target_agent = (
                        mentioned_internal_names[0]
                        if mentioned_internal_names
                        else mentioned_names[0]
                    )
                    target_display = mentioned_names[0]

                    print(
                        f"[LongPoll] Queuing message for {target_agent} (display: {target_display})"
                    )
                    message_data = {
                        "content": content,
                        "sender_id": message.get("sender", {}).get("id"),
                        "chat_id": message.get("chat_id"),
                        "mentions": mentions,
                    }
                    gateway.queue_message_for_agent(target_agent, message_data)

                    print(
                        f"[LongPoll] Requesting interrupt for @{target_display} -> {target_agent}"
                    )
                    gateway.request_interrupt(
                        message=f"@{target_display} 被艾特，轮到他们发言",
                        source="at_trigger",
                        target_agent=target_agent,  # Pass target agent
                    )
            else:
                print("[LongPoll] Regular message, requesting interrupt")
                gateway.request_interrupt(content)

        except Exception as e:
            print(f"[LongPoll] Error handling message: {e}")

    def start_polling(self, chat_id: str, poll_interval: int = 3, ignore_history: bool = True):
        """Start polling for new messages in a chat

        Args:
            chat_id: Chat ID to monitor
            poll_interval: Polling interval in seconds
            ignore_history: If True, ignore messages before polling starts
        """
        print(f"[LongPoll] Starting polling for chat {chat_id}...")
        self.running = True

        if ignore_history:
            # Get current timestamp in milliseconds to ignore historical messages
            self.start_timestamp = int(time.time() * 1000)
            print(f"[LongPoll] Will ignore messages before {self.start_timestamp}")
        else:
            self.start_timestamp = None

        while self.running:
            try:
                # Don't pass start_time to API, filter in code instead
                messages = self._get_message_history(chat_id, None)
                self.consecutive_poll_failures = 0  # a clean fetch clears the wedge counter
                print(f"[LongPoll] Polling returned {len(messages)} messages")

                if messages:
                    # Debug: print first message's create_time
                    if messages and self.start_timestamp:
                        first_msg_time = messages[0].get("create_time")
                        print(
                            f"[LongPoll DEBUG] First message create_time: {first_msg_time}, type: {type(first_msg_time)}"
                        )
                        print(f"[LongPoll DEBUG] Our start_timestamp: {self.start_timestamp}")

                    # Filter messages by timestamp if ignore_history is enabled
                    if self.start_timestamp:
                        new_messages = [
                            msg
                            for msg in messages
                            if int(msg.get("create_time", "0")) > self.start_timestamp
                        ]
                        print(f"[LongPoll] After filtering: {len(new_messages)} new messages")
                    else:
                        new_messages = messages

                    # Process new messages
                    for msg in reversed(new_messages):  # Process oldest first
                        self._handle_message(msg)

                time.sleep(poll_interval)

            except Exception as e:
                self.consecutive_poll_failures += 1
                print(
                    f"[LongPoll] Polling error ({self.consecutive_poll_failures} consecutive): {e}"
                )
                import traceback

                traceback.print_exc()
                time.sleep(5)

        print(f"[LongPoll] Stopped polling for chat {chat_id}")

    def stop(self):
        """Stop polling"""
        self.running = False
        print("[LongPoll] Stopping polling...")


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
                print("Warning: Invalid config, skipping")
                continue

            client = FeishuLongPollClient(
                app_id=app_id,
                app_secret=app_secret,
                encrypt_key=encrypt_key,
                verification_token=verification_token,
                bot_name_mapping=self.bot_name_mapping,
            )
            self.clients.append(client)

        print(f"Initialized {len(self.clients)} Feishu long poll clients")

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
            print(f"Started poll thread for {client.app_id}")

    def stop_all(self):
        """Stop all polling clients"""
        for client in self.clients:
            client.stop()

        for thread in self.threads:
            thread.join(timeout=2)

        print("Stopped all long poll clients")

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
            print("Warning: No Feishu bot configurations found in environment")

        return cls(bot_configs, bot_name_mapping)


if __name__ == "__main__":
    import os
    import sys

    from dotenv import load_dotenv

    load_dotenv()

    chat_id = os.getenv("FEISHU_GROUP_CHAT_ID")

    if not chat_id:
        print("Error: FEISHU_GROUP_CHAT_ID not set")
        sys.exit(1)

    bot_name_mapping = {"Bot_1": "支持者", "Bot_2": "反对者", "Bot_3": "中立者"}

    manager = MultiFeishuLongPollClient.from_env(bot_name_mapping=bot_name_mapping)

    print("Starting long poll clients...")
    print(f"Monitoring chat: {chat_id}")
    print("Press Ctrl+C to stop")

    manager.start_polling_all(chat_id)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping...")
        manager.stop_all()
