"""Tests for check.py, run as CI runs it.

    python3 -m unittest discover -s pr-title -v
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parent / "check.py"

PASS = [
    "fix: retry the poll after a timeout",
    "feat(explorer): an icon per menu item",
    "feat!: remove the old options object",
    "refactor(sdk-core)!: move replay into the kernel",
    "perf(storage): claim tasks in one statement",
    "revert: feat: an icon per menu item",
    "docs: say what `client.actor()` returns: a handle",
    # Titles the bots write.
    "chore(main): release 0.7.16",
    "chore(samples): bump @orcher/sdk from 0.5.23 to 0.5.24 in /samples/typescript",
    "chore: run engine 0.7.11 by default",
]

FAIL = {
    "Live logs, Engine and API keys": "does not start with a type",
    "orcher 0.1.7": "does not start with a type",
    "Workers: task queue and types": '"Workers" is not one of the types',
    "Fix: retry the poll": "must be lowercase",
    "feature: retry the poll": '"feature" is not one of the types',
    "fix retry the poll": "does not start with a type",
    "fix:retry the poll": "one space",
    "fix:  retry the poll": "one space",
    "fix:": "no description",
    "fix: ": "no description",
    "fix(): retry the poll": "scope in the parentheses is empty",
    "fix (query): retry the poll": "does not start with a type",
    " fix: retry the poll": "does not start with a type",
    'Revert "feat: an icon per menu item"': "does not start with a type",
    "": "does not start with a type",
}


def run(*args: str, actions: bool = False) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "GITHUB_ACTIONS"}
    if actions:
        env["GITHUB_ACTIONS"] = "true"
    return subprocess.run([sys.executable, str(CHECK), *args], capture_output=True, text=True, env=env)


class CheckTest(unittest.TestCase):
    def run_event(self, payload: str) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            event = Path(tmp) / "event.json"
            event.write_text(payload, encoding="utf-8")
            return run("--event", str(event))

    def test_conventional_titles_pass(self) -> None:
        for title in PASS:
            with self.subTest(title=title):
                result = run("--title", title)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_other_titles_fail_and_say_why(self) -> None:
        for title, reason in FAIL.items():
            with self.subTest(title=title):
                result = run("--title", title)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn(reason, result.stdout)

    def test_the_title_is_read_from_the_event(self) -> None:
        good = self.run_event(json.dumps({"pull_request": {"title": "fix: retry"}}))
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        bad = self.run_event(json.dumps({"pull_request": {"title": "Retry"}}))
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)

    def test_an_event_without_a_title_is_a_setup_error(self) -> None:
        for payload in ("{}", "not json", "[]", '{"pull_request": {"title": null}}'):
            with self.subTest(payload=payload):
                self.assertEqual(self.run_event(payload).returncode, 2)
        self.assertEqual(run("--event", "/nonexistent/event.json").returncode, 2)

    def test_the_annotation_is_one_workflow_command(self) -> None:
        result = run("--title", "100%: x", actions=True)
        commands = [line for line in result.stdout.splitlines() if line.startswith("::")]
        self.assertEqual(len(commands), 1, result.stdout)
        self.assertIn("100%25", commands[0])


if __name__ == "__main__":
    unittest.main()
