#!/usr/bin/env python3
"""lane.py's agent names: valid for Herdr, unique per run and ticket, stable within a run.

    python3 skills/orchestrate/scripts/test_lane.py
"""

from __future__ import annotations

import contextlib
import io
import re
import shlex
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import lane  # noqa: E402

HERDR_NAME = re.compile(r"[a-z][a-z0-9_-]{0,31}")


class AgentName(unittest.TestCase):
    def test_a_finished_runs_agent_does_not_block_this_runs_ticket(self) -> None:
        self.assertNotEqual(lane.agent_name(Path("/runs/one"), "7"), lane.agent_name(Path("/runs/two"), "7"))

    def test_stable_within_a_run_and_distinct_per_ticket(self) -> None:
        run = Path("/runs/one")
        self.assertEqual(lane.agent_name(run, "7"), lane.agent_name(run, "7"))
        self.assertNotEqual(lane.agent_name(run, "7"), lane.agent_name(run, "8"))

    def test_always_a_valid_herdr_name(self) -> None:
        for ticket in ("7", "t1", "opengwas/og-dev-hub#9", "X" * 80, "###", "Ünï"):
            name = lane.agent_name(Path("/runs/one"), ticket)
            self.assertTrue(HERDR_NAME.fullmatch(name), name)

    def test_long_keys_sharing_a_prefix_differ(self) -> None:
        run = Path("/runs/one")
        self.assertNotEqual(lane.agent_name(run, "opengwas/opengwasdb-stores#282"),
                            lane.agent_name(run, "opengwas/opengwasdb-stores#283"))


class FindAgent(unittest.TestCase):
    """A run started before per-run names has agents named `impl-<ticket>`."""

    def setUp(self) -> None:
        self.live: set[str] = set()
        self.original = lane.herdr
        lane.herdr = lambda *args, check=True: (
            {"result": {"agent": {"name": args[2]}}} if args[2] in self.live else {})

    def tearDown(self) -> None:
        lane.herdr = self.original

    def test_prefers_the_per_run_name(self) -> None:
        run = Path("/runs/one")
        self.live = {lane.agent_name(run, "7"), "impl-7"}
        self.assertEqual(lane.find_agent(run, "7"), lane.agent_name(run, "7"))

    def test_falls_back_to_the_old_name_and_says_so(self) -> None:
        self.live = {"impl-7"}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            name = lane.find_agent(Path("/runs/one"), "7")
        self.assertEqual(name, "impl-7")
        self.assertIn("impl-7", out.getvalue())

    def test_neither_exists_gives_the_new_name(self) -> None:
        run = Path("/runs/one")
        self.assertEqual(lane.find_agent(run, "7"), lane.agent_name(run, "7"))


class ReviewRoundCap(unittest.TestCase):
    """A ticket gets at most two completed review rounds; a round whose reviewer died doesn't count."""

    def test_first_and_second_rounds_are_allowed(self) -> None:
        self.assertIsNone(lane.review_budget_refusal("283", {}))
        self.assertIsNone(lane.review_budget_refusal("283", {"review_rounds_completed": 1}))

    def test_a_third_round_is_refused_and_says_what_to_do(self) -> None:
        refusal = lane.review_budget_refusal("283", {"review_rounds_completed": 2})
        self.assertIsNotNone(refusal)
        assert refusal is not None
        self.assertIn("283", refusal)
        self.assertIn("2", refusal)
        self.assertIn("Blocking", refusal)
        self.assertIn("Important", refusal)
        self.assertIn("step 7", refusal)

    def test_rounds_with_a_missing_review_do_not_count(self) -> None:
        # Three rounds started, but one died with a reviewer MISSING: one more is allowed.
        self.assertIsNone(lane.review_budget_refusal("283", {"review_rounds": 3, "review_rounds_completed": 1}))


class ReviewerScope(unittest.TestCase):
    def test_each_reviewer_gets_the_shared_scope_even_with_custom_briefs(self) -> None:
        scope = (Path(__file__).resolve().parents[1] / "references/review-scope.md").read_text().strip()
        self.assertTrue(scope)
        for harness in ("claude", "codex", "pi"):
            for axis in ("standards", "spec"):
                with self.subTest(harness=harness, axis=axis):
                    brief = f"/a run/ticket's {axis}.md"
                    out = Path(f"/a run/{axis}.md")
                    cmd = lane.reviewer_command(harness, "model", brief, out)
                    prompt = shlex.split(cmd)[-1]
                    self.assertIn(scope, prompt)
                    self.assertIn(brief, prompt)
                    self.assertIn(str(out), prompt)


class CodexHarness(unittest.TestCase):
    """Codex runs through its own CLI: pi's openai-codex route has its own usage limit."""

    def test_reviewer_runs_codex_exec_with_the_model(self) -> None:
        cmd = lane.reviewer_command("codex", "gpt-6.2-sol", "/b.md", Path("/r.md"))
        self.assertTrue(cmd.startswith("codex exec --skip-git-repo-check -m gpt-6.2-sol "), cmd)
        self.assertIn("/b.md", cmd)
        self.assertIn("/r.md", cmd)

    def test_implementer_args_name_the_model(self) -> None:
        self.assertEqual(lane.implementer_args("codex", "gpt-6.2-sol"), ["-m", "gpt-6.2-sol"])

    def test_unknown_harness_is_refused(self) -> None:
        with self.assertRaises(SystemExit):
            lane.implementer_args("opencode", "x")


class PointerKeepsTheLaneInPlace(unittest.TestCase):
    """Lanes start inside their worktree; EnterWorktree on it stalls them at a permission prompt."""

    def test_pointer_says_not_to_call_enter_worktree(self) -> None:
        text = lane.pointer("/run/briefs/7.md", Path("/run/reports/7.md"))
        self.assertIn("You already run in your worktree; don't call EnterWorktree.", text)
        self.assertIn("/run/briefs/7.md", text)
        self.assertIn("/run/reports/7.md", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
