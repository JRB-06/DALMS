import argparse
import sys
from pathlib import Path

from dalms.auth import ConnectivityError, LoginError, authenticate
from dalms.keys import load_keys

KEY_DIR = Path(__file__).resolve().parent.parent / "key"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dalms", description="DALMS command line interface")
    parser.add_argument("--url", default="", help="LMS login URL")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.url:
        print("--url is required", file=sys.stderr)
        return 2
    try:
        keys = load_keys(KEY_DIR)
        with authenticate(args.url, keys) as session:
            print(session.page.title())
    except (ConnectivityError, LoginError, FileNotFoundError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
