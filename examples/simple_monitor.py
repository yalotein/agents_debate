"""简易的只读飞书 @mention 监控器。"""

import argparse
import sys
from pathlib import Path


def main(argv=None) -> int:
    """Start the shared Feishu poller only after explicit live confirmation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-live",
        action="store_true",
        help="authorize reading recent messages from the configured Feishu group",
    )
    args = parser.parse_args([] if argv is None else argv)
    if not args.confirm_live:
        print("未启动监控。使用 --confirm-live 才会读取群消息。")
        return 2

    # Reuse the maintained poller instead of keeping a second hard-coded
    # credential reader and unbounded HTTP loop in this legacy example.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from run_longpoll_debug import main as run_monitor

    return run_monitor(["--confirm-live"])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
