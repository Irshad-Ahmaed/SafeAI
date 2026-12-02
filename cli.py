"""Command line entry point for the policy checker."""

import argparse
import os
import sys
from pathlib import Path

from checker import check


def _read_input(path: Path) -> str:
    try:
        contents = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        raise ValueError(f"Could not read {path}: {error}") from error
    if not contents.strip():
        raise ValueError(f"{path} is empty")
    return contents


def main() -> None:
    parser = argparse.ArgumentParser(description="Check an answer against a policy file.")
    parser.add_argument("reference", type=Path, help="Path to the UTF-8 policy text")
    parser.add_argument("answer", type=Path, help="Path to the UTF-8 answer text")
    args = parser.parse_args()

    try:
        reference = _read_input(args.reference)
        answer = _read_input(args.answer)
    except ValueError as error:
        parser.error(str(error))

    verdicts = check(reference, answer)
    if not verdicts:
        print("No claims found in the answer.")
        return

    for verdict in verdicts:
        print(f"[{verdict.status}] {verdict.claim}")
        if verdict.evidence is not None:
            print(f"  Policy: {verdict.evidence}")


if __name__ == "__main__":
    if not sys.stdout.isatty() and "PYTHONIOENCODING" not in os.environ:
        sys.stdout.reconfigure(encoding="utf-8")
    main()
