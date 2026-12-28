from __future__ import annotations

import argparse

from qvisus.api import serve_live_dashboard


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the QuantVisus live dashboard server")
    parser.add_argument("profile")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--poll-interval", type=float, default=2.0)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    serve_live_dashboard(
        args.profile,
        host=args.host,
        port=args.port,
        poll_interval=args.poll_interval,
        auto_open_browser=not args.no_browser,
    )


if __name__ == "__main__":
    main()
