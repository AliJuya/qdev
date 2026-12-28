from __future__ import annotations

import argparse

from qvisus.api import render_dashboard_config


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a configured QuantVisus dashboard")
    parser.add_argument("config_path")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    render_dashboard_config(args.config_path, output_path=args.output)


if __name__ == "__main__":
    main()

