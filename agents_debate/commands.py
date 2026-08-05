"""CLI Commands for Human-in-the-Loop interaction

Provides command interface for:
- /pause - Pause debate
- /resume <message> - Resume with message
- /stop - Terminate debate
- /status - Show current status
"""

import sys
from typing import Optional
from agents_debate.core.message_gateway import get_message_gateway


def cmd_pause():
    """Pause the debate

    Usage: /pause
    """
    gateway = get_message_gateway()
    success = gateway.request_pause()

    if success:
        print("✓ Pause requested. Debate will pause after current agent finishes.")
        print("  Use /resume <message> to continue with your input.")
    else:
        print("✗ Failed to request pause")


def cmd_resume(message: str):
    """Resume debate with message

    Usage: /resume <message>

    Args:
        message: Message to inject into debate
    """
    if not message:
        print("Usage: /resume <message>")
        print("Example: /resume I'd like to add a point about...")
        return

    gateway = get_message_gateway()
    success = gateway.request_interrupt(message)

    if success:
        print(f"✓ Resume requested with message: {message}")
        print("  Debate will continue with your input.")
    else:
        print("✗ Failed to send resume message")


def cmd_stop():
    """Stop the debate

    Usage: /stop
    """
    gateway = get_message_gateway()
    success = gateway.request_stop()

    if success:
        print("✓ Stop requested. Debate will terminate after current agent finishes.")
    else:
        print("✗ Failed to request stop")


def cmd_status():
    """Show current gateway status

    Usage: /status
    """
    gateway = get_message_gateway()
    status = gateway.get_status()

    print("=== Message Gateway Status ===")
    print(f"  Interrupt requested: {status['interrupt_requested']}")
    print(f"  Pause requested: {status['pause_requested']}")
    print(f"  Stop requested: {status['stop_requested']}")
    print(f"  Pending message: {status['has_pending_message']}")


def cmd_help():
    """Show help for commands

    Usage: /help or /?
    """
    print("=== Debate Control Commands ===")
    print()
    print("/pause")
    print("  Pause the debate after current agent finishes")
    print()
    print("/resume <message>")
    print("  Resume debate with your message")
    print("  Example: /resume I think we should consider...")
    print()
    print("/stop")
    print("  Stop the debate immediately")
    print()
    print("/status")
    print("  Show current gateway status")
    print()
    print("/help or /?")
    print("  Show this help message")
    print()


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
        if not arg:
            print("Usage: /resume <message>")
            return True
        cmd_resume(arg)
    elif cmd == "/stop":
        cmd_stop()
    elif cmd == "/status":
        cmd_status()
    elif cmd in ("/help", "/?"):
        cmd_help()
    else:
        print(f"Unknown command: {cmd}")
        print("Use /help for available commands")
        return True

    return True


def interactive_command_loop():
    """Run interactive command loop for debate control

    This function provides a simple REPL for controlling debates.
    """
    print("=== Debate Control Interface ===")
    print("Type /help for available commands")
    print("Type Ctrl+D or /stop to exit")
    print()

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
                print()
                print("Exiting...")
                break
    except KeyboardInterrupt:
        print()
        print("Exiting...")


if __name__ == "__main__":
    interactive_command_loop()
