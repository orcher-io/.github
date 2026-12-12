"""Tests for check.py, run against real commits in throwaway git repositories.

Every agent case is built from agents.json at run time: no commit in this
repository carries an agent trailer or footer, only the data the check reads.

    python3 -m unittest discover -s agent-attribution -v
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECK = HERE / "check.py"
AGENTS = json.loads((HERE / "agents.json").read_text(encoding="utf-8"))["agents"]

HUMAN = ("Jane Doe", "jane@example.com")

# Ordinary people who must pass, including some who share a first name with an
# agent, and GitHub's own web-commit identity.
HUMAN_CO_AUTHORS = [
    "Jane Doe <jane@example.com>",
    "Claude Monet <claude.monet@example.com>",
    "Devin Booker <devin@example.org>",
    "Jules Verne <jules.verne@example.com>",
    "Ada Lovelace <583231+octocat@users.noreply.github.com>",
    "Grace Hopper <grace@anthropic.com.example.org>",
]

HUMAN_MESSAGES = [
    "fix: retry the poll after a timeout",
    "docs: say how Copilot and Cursor users point their editor at the engine",
    "feat: generate the client with the protos compiler",
    "test: cover the case Claude Monet reported",
]


def _env(name: str, email: str, committer: tuple[str, str] | None = None) -> dict[str, str]:
    committer = committer or (name, email)
    env = dict(os.environ)
    env.update(
        GIT_AUTHOR_NAME=name,
        GIT_AUTHOR_EMAIL=email,
        GIT_COMMITTER_NAME=committer[0],
        GIT_COMMITTER_EMAIL=committer[1],
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
    )
    return env


class Repo:
    """A throwaway repository with a base commit to compare against."""

    def __init__(self, root: Path):
        self.root = root
        self._n = 0
        self._git("init", "-q", "-b", "main")
        self.base = self.commit("chore: base")

    def _git(self, *args: str, env: dict[str, str] | None = None) -> str:
        return subprocess.run(
            ["git", "-C", str(self.root), *args],
            check=True,
            capture_output=True,
            text=True,
            env=env or _env(*HUMAN),
        ).stdout.strip()

    def commit(
        self,
        message: str,
        author: tuple[str, str] = HUMAN,
        committer: tuple[str, str] | None = None,
    ) -> str:
        self._n += 1
        (self.root / "file.txt").write_text(f"{self._n}\n")
        self._git("add", "file.txt")
        subprocess.run(
            ["git", "-C", str(self.root), "commit", "-q", "--no-verify", "-F", "-"],
            check=True,
            capture_output=True,
            text=True,
            input=message,
            env=_env(*author, committer),
        )
        return self._git("rev-parse", "HEAD")


def run_check(repo: Repo, head: str, body: str | None = None) -> subprocess.CompletedProcess[str]:
    args = [sys.executable, str(CHECK), "--repo", str(repo.root), "--base", repo.base, "--head", head]
    with tempfile.TemporaryDirectory() as tmp:
        if body is not None:
            body_file = Path(tmp) / "body.md"
            body_file.write_text(body, encoding="utf-8")
            args += ["--body-file", str(body_file)]
        env = {k: v for k, v in os.environ.items() if k != "GITHUB_ACTIONS"}
        return subprocess.run(args, capture_output=True, text=True, env=env)


def agent_identities() -> list[tuple[str, str, str]]:
    """(agent, name, email) for every identity agents.json says is an agent."""
    cases = []
    for agent in AGENTS:
        for email in agent.get("emails", []):
            cases.append((agent["name"], agent["name"], email))
        for login in agent.get("bot_logins", []):
            ids = agent.get("bot_ids", {})
            prefix = f"{ids[login]}+" if login in ids else ""
            cases.append((agent["name"], login, f"{prefix}{login}@users.noreply.github.com"))
        for name in agent.get("name_examples", []):
            cases.append((agent["name"], name, "someone@example.com"))
    return cases


def agent_footers() -> list[tuple[str, str]]:
    return [(a["name"], f) for a in AGENTS for f in a.get("footer_examples", [])]


class CheckTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Repo(Path(self._tmp.name))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def assertFails(self, result: subprocess.CompletedProcess[str], sha: str | None = None) -> None:
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        if sha:
            self.assertIn(sha, result.stdout)

    def assertPasses(self, result: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("No agent attribution found", result.stdout)

    def test_every_agent_is_covered(self) -> None:
        names = {a["name"] for a in AGENTS}
        for agent in ("Claude", "GitHub Copilot", "Cursor", "OpenAI Codex", "Gemini", "Devin", "Aider", "Amp"):
            self.assertTrue(any(agent.lower() in n.lower() for n in names), agent)
        for agent in AGENTS:
            has_identity = agent.get("emails") or agent.get("bot_logins") or agent.get("name_examples")
            self.assertTrue(has_identity, f"{agent['name']} has nothing to match a commit by")

    def test_agent_co_author_fails(self) -> None:
        for agent, name, email in agent_identities():
            for key in ("Co-authored-by", "Co-Authored-By", "co-authored-by", "CO-AUTHORED-BY"):
                trailer = f"{key}: {name} <{email}>"
                with self.subTest(agent=agent, trailer=trailer):
                    sha = self.repo.commit(f"fix: something\n\nBody.\n\n{trailer}\n")
                    result = run_check(self.repo, sha)
                    self.assertFails(result, sha)
                    self.assertIn(trailer, result.stdout)

    def test_agent_author_or_committer_fails(self) -> None:
        for agent, name, email in agent_identities():
            with self.subTest(agent=agent, role="author", identity=f"{name} <{email}>"):
                sha = self.repo.commit("fix: something", author=(name, email), committer=HUMAN)
                self.assertFails(run_check(self.repo, sha), sha)
            with self.subTest(agent=agent, role="committer", identity=f"{name} <{email}>"):
                sha = self.repo.commit("fix: something", author=HUMAN, committer=(name, email))
                self.assertFails(run_check(self.repo, sha), sha)

    def test_agent_footer_in_commit_fails(self) -> None:
        for agent, footer in agent_footers():
            with self.subTest(agent=agent, footer=footer):
                sha = self.repo.commit(f"feat: something\n\nBody.\n\n{footer}\n")
                self.assertFails(run_check(self.repo, sha), sha)

    def test_agent_footer_in_description_fails(self) -> None:
        sha = self.repo.commit("feat: something")
        for agent, footer in agent_footers():
            with self.subTest(agent=agent, footer=footer):
                result = run_check(self.repo, sha, body=f"Adds something.\n\n{footer}\n")
                self.assertFails(result)
                self.assertIn("PR description", result.stdout)

    def test_agent_co_author_in_description_fails(self) -> None:
        sha = self.repo.commit("feat: something")
        agent, name, email = agent_identities()[0]
        result = run_check(self.repo, sha, body=f"Adds something.\n\nCo-authored-by: {name} <{email}>\n")
        self.assertFails(result)

    def test_one_bad_commit_among_clean_ones_fails(self) -> None:
        self.repo.commit("fix: first")
        agent, name, email = agent_identities()[0]
        bad = self.repo.commit(f"fix: second\n\nCo-authored-by: {name} <{email}>\n")
        head = self.repo.commit("fix: third")
        result = run_check(self.repo, head)
        self.assertFails(result, bad)

    def test_human_co_authors_pass(self) -> None:
        for co_author in HUMAN_CO_AUTHORS:
            for key in ("Co-authored-by", "Co-Authored-By"):
                with self.subTest(co_author=co_author, key=key):
                    sha = self.repo.commit(f"fix: something\n\n{key}: {co_author}\n")
                    self.assertPasses(run_check(self.repo, sha))

    def test_human_messages_and_description_pass(self) -> None:
        for message in HUMAN_MESSAGES:
            self.repo.commit(message)
        head = self.repo.commit("chore: web edit", committer=("GitHub", "noreply@github.com"))
        body = "Says how Copilot users configure the engine.\n\nCloses #12"
        result = run_check(self.repo, head, body=body)
        self.assertPasses(result)
        self.assertIn(f"Checked {len(HUMAN_MESSAGES) + 1} commit(s)", result.stdout)

    def test_empty_range_is_an_error_not_a_pass(self) -> None:
        result = run_check(self.repo, self.repo.base)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_unknown_commit_is_an_error_not_a_pass(self) -> None:
        result = run_check(self.repo, "0" * 40)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def _run_event(self, head: str, body: str | None) -> subprocess.CompletedProcess[str]:
        event = {"pull_request": {"base": {"sha": self.repo.base}, "head": {"sha": head}, "body": body}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "event.json"
            path.write_text(json.dumps(event), encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(CHECK), "--repo", str(self.repo.root), "--event", str(path)],
                capture_output=True,
                text=True,
            )

    def test_event_payload(self) -> None:
        clean = self.repo.commit("fix: something")
        self.assertPasses(self._run_event(clean, None))
        self.assertPasses(self._run_event(clean, "Clean description."))
        agent, footer = agent_footers()[0]
        self.assertFails(self._run_event(clean, f"Clean description.\n\n{footer}"))
        agent, name, email = agent_identities()[0]
        bad = self.repo.commit(f"fix: something\n\nCo-authored-by: {name} <{email}>\n")
        self.assertFails(self._run_event(bad, "Clean description."), bad)

    def test_not_a_pull_request_event_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "event.json"
            path.write_text(json.dumps({"push": {}}), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(CHECK), "--repo", str(self.repo.root), "--event", str(path)],
                capture_output=True,
                text=True,
            )
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
