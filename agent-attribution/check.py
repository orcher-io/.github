#!/usr/bin/env python3
"""Fail a pull request whose commits or description credit a coding agent.

Three things fail the check:

1. a commit message with a ``Co-authored-by:`` line (any case) naming a coding
   agent, by name or by the agent's own or bot email;
2. a commit whose author or committer is a coding agent or its bot account;
3. a commit message or pull request description carrying an agent's
   "Generated with ..." footer.

The agents, their names, emails, bot logins and footers live in
``agents.json`` beside this script. Only the Python standard library and git
are used, so the check runs on a stock runner and needs no token.

In CI it reads the pull request from the event payload::

    check.py --event "$GITHUB_EVENT_PATH" --repo path/to/checkout

and to test it on a local repository::

    check.py --repo DIR --base BASE --head HEAD [--body-file FILE]

It prints every match with the commit SHA and the matching line, and exits 1
if there is any. It exits 2 if it cannot do its job (no commits in the range,
git failing, a missing event), so a broken setup never passes silently.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

DEFAULT_AGENTS = Path(__file__).resolve().parent / "agents.json"

CO_AUTHOR = re.compile(r"^\s*co-authored-by\s*:\s*(?P<value>.*?)\s*$", re.IGNORECASE)
IDENTITY = re.compile(r"^(?P<name>.*?)\s*<(?P<email>[^>]*)>\s*$")
# GitHub's noreply address for an account: "<id>+<login>@..." or, for
# accounts older than July 2017, "<login>@...".
NOREPLY = re.compile(r"^(?:\d+\+)?(?P<login>.+)@users\.noreply\.github\.com$", re.IGNORECASE)


class SetupError(Exception):
    """The check could not run; never treated as a pass."""


@dataclass(frozen=True)
class Agent:
    name: str
    names: tuple[re.Pattern[str], ...]
    emails: frozenset[str]
    bot_logins: frozenset[str]
    footers: tuple[re.Pattern[str], ...]

    def identity_reason(self, name: str, email: str) -> str | None:
        """Why the identity ``name <email>`` is this agent, or None."""
        name = name.strip()
        email = email.strip().lower()
        if email and email in self.emails:
            return f"email {email} belongs to {self.name}"
        noreply = NOREPLY.match(email)
        if noreply and noreply.group("login").lower() in self.bot_logins:
            return f"email {email} is the bot account of {self.name}"
        if name.lower() in self.bot_logins:
            return f"name {name} is the bot account of {self.name}"
        for pattern in self.names:
            if pattern.fullmatch(name):
                return f"name {name} is {self.name}"
        return None

    def footer_reason(self, line: str) -> str | None:
        for pattern in self.footers:
            if pattern.search(line):
                return f"footer of {self.name}"
        return None


def load_agents(path: Path) -> list[Agent]:
    data = json.loads(path.read_text(encoding="utf-8"))
    agents = []
    for entry in data["agents"]:
        agents.append(
            Agent(
                name=entry["name"],
                names=tuple(re.compile(p, re.IGNORECASE) for p in entry.get("names", [])),
                emails=frozenset(e.lower() for e in entry.get("emails", [])),
                bot_logins=frozenset(b.lower() for b in entry.get("bot_logins", [])),
                footers=tuple(re.compile(p, re.IGNORECASE) for p in entry.get("footers", [])),
            )
        )
    if not agents:
        raise SetupError(f"{path} lists no agents")
    return agents


def split_identity(value: str) -> tuple[str, str]:
    match = IDENTITY.match(value)
    if match:
        return match.group("name"), match.group("email")
    return value, ""


def identity_match(agents: list[Agent], name: str, email: str) -> str | None:
    for agent in agents:
        reason = agent.identity_reason(name, email)
        if reason:
            return reason
    return None


def scan_text(agents: list[Agent], text: str) -> list[tuple[str, str]]:
    """(line, reason) for every co-author line or footer crediting an agent."""
    found = []
    for line in text.splitlines():
        co_author = CO_AUTHOR.match(line)
        if co_author:
            reason = identity_match(agents, *split_identity(co_author.group("value")))
            if reason:
                found.append((line.strip(), f"co-author: {reason}"))
                continue
        for agent in agents:
            reason = agent.footer_reason(line)
            if reason:
                found.append((line.strip(), reason))
                break
    return found


@dataclass(frozen=True)
class Commit:
    sha: str
    author_name: str
    author_email: str
    committer_name: str
    committer_email: str
    message: str


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise SetupError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def read_commits(repo: Path, base: str, head: str) -> list[Commit]:
    for rev in (base, head):
        git(repo, "cat-file", "-e", f"{rev}^{{commit}}")
    # NUL between fields, RS (0x1e) between commits: neither can appear in a
    # commit message that git accepts as text.
    out = git(repo, "log", "--format=%H%x00%an%x00%ae%x00%cn%x00%ce%x00%B%x1e", f"{base}..{head}")
    commits = []
    for record in out.split("\x1e"):
        record = record.lstrip("\n")
        if not record:
            continue
        sha, an, ae, cn, ce, message = record.split("\x00", 5)
        commits.append(Commit(sha, an, ae, cn, ce, message))
    return commits


def scan_commit(agents: list[Agent], commit: Commit) -> list[tuple[str, str]]:
    found = []
    for role, name, email in (
        ("author", commit.author_name, commit.author_email),
        ("committer", commit.committer_name, commit.committer_email),
    ):
        reason = identity_match(agents, name, email)
        if reason:
            found.append((f"{role}: {name} <{email}>", f"{role}: {reason}"))
    found.extend(scan_text(agents, commit.message))
    return found


def from_event(path: Path) -> tuple[str, str, str]:
    event = json.loads(path.read_text(encoding="utf-8"))
    pr = event.get("pull_request")
    if not pr:
        raise SetupError("the event has no pull_request; run this on pull_request events")
    return pr["base"]["sha"], pr["head"]["sha"], pr.get("body") or ""


def annotate(message: str) -> None:
    if os.environ.get("GITHUB_ACTIONS") == "true":
        # Workflow commands treat %, CR and LF specially.
        escaped = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::error title=Agent attribution::{escaped}")


def run(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--agents", type=Path, default=DEFAULT_AGENTS)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--event", type=Path, help="GitHub event payload of a pull_request event")
    parser.add_argument("--base", help="base commit; the range checked is BASE..HEAD")
    parser.add_argument("--head", help="head commit")
    parser.add_argument("--body-file", type=Path, help="pull request description to check")
    args = parser.parse_args(argv)

    agents = load_agents(args.agents)
    if args.event:
        base, head, body = from_event(args.event)
    elif args.base and args.head:
        base, head = args.base, args.head
        body = args.body_file.read_text(encoding="utf-8") if args.body_file else ""
    else:
        parser.error("give --event, or --base and --head")

    commits = read_commits(args.repo, base, head)
    if not commits:
        raise SetupError(f"no commits in {base}..{head}; is the history fetched?")

    failures = 0
    for commit in commits:
        for line, reason in scan_commit(agents, commit):
            failures += 1
            print(f"{commit.sha}  {line}\n    ({reason})")
            annotate(f"{commit.sha}: {line} ({reason})")
    for line, reason in scan_text(agents, body):
        failures += 1
        print(f"PR description  {line}\n    ({reason})")
        annotate(f"PR description: {line} ({reason})")

    print(f"Checked {len(commits)} commit(s) and the pull request description.")
    if failures:
        print(
            f"{failures} line(s) credit a coding agent. Agent attribution is not accepted: "
            "remove it from the commit messages (rewrite them and force-push) and from the description."
        )
        return 1
    print("No agent attribution found.")
    return 0


def main() -> int:
    try:
        return run(sys.argv[1:])
    except SetupError as error:
        print(f"error: {error}", file=sys.stderr)
        annotate(f"The check could not run: {error}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
