#!/usr/bin/env python3
"""Fail a pull request whose title is not a Conventional Commit.

Pull requests are squash-merged with the title as the commit subject, and
release-please reads those subjects to pick the next version and write the
changelog. It skips a subject it cannot parse, so the change would be missing
from both.

A title is ``type(scope)!: description``. The scope and the ``!`` that marks a
breaking change are optional, and the type is one of ``TYPES``, the list the
repositories' conventional-pre-commit hook accepts.

In CI it reads the title from the event payload::

    check.py --event "$GITHUB_EVENT_PATH"

and to test one by hand::

    check.py --title "fix(query): keep the requested order"

It exits 1 if the title does not pass, and 2 if there is no title to read, so
a broken setup never passes silently.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

TYPES = ("feat", "fix", "docs", "refactor", "perf", "test", "build", "ci", "chore", "style", "revert")
GUIDE = "https://github.com/orcher-io/.github/blob/main/CONTRIBUTING.md#pull-request-titles"

TITLE = re.compile(r"(?P<type>[^\s():!]+)(?P<scope>\([^()]*\))?!?:(?P<description>.*)")


class SetupError(Exception):
    """The check could not run; never treated as a pass."""


def problem(title: str) -> str | None:
    """What is wrong with the title, or None if it passes."""
    match = TITLE.fullmatch(title)
    if not match:
        return "it does not start with a type and a colon"
    kind = match.group("type")
    if kind not in TYPES:
        if kind.lower() in TYPES:
            return f'the type "{kind}" must be lowercase'
        return f'"{kind}" is not one of the types'
    scope = match.group("scope")
    if scope is not None and not scope[1:-1].strip():
        return "the scope in the parentheses is empty"
    description = match.group("description")
    if not description.strip():
        return "there is no description after the colon"
    if not re.match(r" \S", description):
        return "the colon must be followed by one space"
    return None


def title_from_event(path: Path) -> str:
    try:
        event = json.loads(path.read_text(encoding="utf-8"))
        title = event["pull_request"]["title"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SetupError(f"no pull request title in the event {path}: {error!r}") from error
    if not isinstance(title, str):
        raise SetupError(f"the pull request title in {path} is not text")
    return title


def main() -> int:
    parser = argparse.ArgumentParser(description="Check that a pull request title is a Conventional Commit.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--event", type=Path, help="GitHub event payload to read the title from")
    source.add_argument("--title", help="the title itself")
    args = parser.parse_args()

    try:
        title = args.title if args.title is not None else title_from_event(args.event)
    except SetupError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    reason = problem(title)
    if reason is None:
        print(f"The title is a Conventional Commit: {title}")
        return 0

    print(f"The title is not a Conventional Commit: {title}")
    print(f"Problem: {reason}.")
    print("Write it as `type: description` or `type(scope): description`, for example:")
    print("  fix(query): keep the requested order")
    print("  feat!: remove the old options object")
    print(f"Types: {', '.join(TYPES)}")
    print("Edit the title on the pull request and this check runs again; no new commit is needed.")
    print(f"Guide: {GUIDE}")
    if os.environ.get("GITHUB_ACTIONS"):
        # The title stays out of this line: only fixed text and the reason,
        # with the characters a workflow command treats specially escaped.
        safe = reason.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::error title=PR title::{safe}. Use `type(scope): description`; see {GUIDE}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
