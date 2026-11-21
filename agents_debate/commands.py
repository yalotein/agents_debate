"""CLI Commands for Human-in-the-Loop interaction

Provides command interface for:
- /pause - Pause debate
- /resume - Resume without adding a message
- /resume <message> - Resume and add a message to the debate
- /stop - Terminate debate
- /status - Show current status
"""

import logging

from agents_debate.core.message_gateway import get_message_gateway

logger = logging.getLogger(__name__)


def cmd_pause():
    """Pause the debate

    Usage: /pause
    """
    gateway = get_message_gateway()
    success = gateway.request_pause()

    if success:
        logger.info("✓ Pause requested. Debate will pause after current agent finishes.")
        logger.info("  Use /resume to continue, or /resume <message> to add input.")
    else:
        logger.warning("✗ Failed to request pause")


def cmd_resume(message: str = ""):
    """Resume debate, optionally adding a user message.

    Usage: /resume [message]

    Args:
        message: Message to inject into debate
    """
    gateway = get_message_gateway()
    status = gateway.resume_with_message(message or "", source="cli_resume")

    if status == "message_refused":
        logger.warning("✓ Resumed, but the message was refused: intervention limit reached")
    elif status == "resumed":
        if message:
            logger.info("✓ Resume requested with user input")
            logger.info("  Debate will continue with your input.")
        else:
            logger.info("✓ Resume requested")
            logger.info("  Debate will continue without additional input.")
    else:
        logger.warning("✗ Failed to send resume message")


def cmd_stop():
    """Stop the debate

    Usage: /stop
    """
    gateway = get_message_gateway()
    success = gateway.request_stop()

    if success:
        logger.info("✓ Stop requested. Debate will terminate after current agent finishes.")
    else:
        logger.warning("✗ Failed to request stop")


def cmd_status():
    """Show current gateway status

    Usage: /status
    """
    gateway = get_message_gateway()
    status = gateway.get_status()

    logger.info("=== Message Gateway Status ===")
    logger.info("  Interrupt requested: %s", status["interrupt_requested"])
    logger.info("  Pause requested: %s", status["pause_requested"])
    logger.info("  Stop requested: %s", status["stop_requested"])
    logger.info("  Pending message: %s", status["has_pending_message"])


def cmd_help():
    """Show help for commands

    Usage: /help or /?
    """
    logger.info("=== Debate Control Commands ===")
    logger.info("/pause")
    logger.info("  Pause the debate after current agent finishes")
    logger.info("/resume [message]")
    logger.info("  Resume debate; an optional message is added as input")
    logger.info("  Example: /resume I think we should consider...")
    logger.info("/stop")
    logger.info("  Stop the debate immediately")
    logger.info("/status")
    logger.info("  Show current gateway status")
    logger.info("/help or /?")
    logger.info("  Show this help message")


def handle_command(command: str) -> bool:
    """Handle a CLI command

    Args:
        command: Command string (e.g., "/pause", "/resume hello")

    Returns:
        True if command was handled, False if not a command
    """
    if not command.startswith("/"):
        return False

    parts = command.split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1] if len(parts) > 1 else None

    if cmd == "/pause":
        cmd_pause()
    elif cmd == "/resume":
        cmd_resume(arg or "")
    elif cmd == "/stop":
        cmd_stop()
    elif cmd == "/status":
        cmd_status()
    elif cmd in ("/help", "/?"):
        cmd_help()
    else:
        logger.warning("Unknown command received")
        logger.warning("Use /help for available commands")
        return True

    return True


def interactive_command_loop():
    """Run interactive command loop for debate control

    This function provides a simple REPL for controlling debates.
    """
    logger.info("=== Debate Control Interface ===")
    logger.info("Type /help for available commands")
    logger.info("Type Ctrl+D or exit to leave; /stop requests debate termination")

    try:
        while True:
            try:
                cmd = input("debate> ").strip()
                if not cmd:
                    continue

                if cmd.lower() in ("exit", "quit"):
                    break

                handle_command(cmd)

            except EOFError:
                logger.info("Exiting...")
                break
    except KeyboardInterrupt:
        logger.info("Exiting...")


if __name__ == "__main__":
    import os

    # Script entry point: configure logging here (INFO; DEBUG with
    # DEBATE_DEBUG=1).
    logging.basicConfig(level=logging.DEBUG if os.getenv("DEBATE_DEBUG") == "1" else logging.INFO)
    interactive_command_loop()
