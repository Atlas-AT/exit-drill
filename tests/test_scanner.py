import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from exit_drill.scanner import grade_drill, render_receipt, scan  # noqa: E402

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "sample-repo"
AGENT_HOME = Path(__file__).resolve().parents[1] / "fixtures" / "agent-home"
SECRET = "fixture-secret-value-do-not-print"


class ScannerTest(unittest.TestCase):
    def test_fixture_inventory(self):
        report = scan(FIXTURE)
        inv = report.inventory
        self.assertIn("AGENTS.md", inv["instruction_files"])
        self.assertIn("CLAUDE.md", inv["instruction_files"])
        self.assertEqual(inv["skills"], 1)  # same skill in two harness dirs
        self.assertEqual(inv["mcp_servers"], ["github"])
        self.assertEqual(len(inv["memory_files"]), 1)
        self.assertEqual(len(inv["eval_files"]), 1)
        self.assertIn("opus", inv["hardcoded_models"])
        self.assertIn("AskUserQuestion", inv["provider_primitives"])
        self.assertIn("ANTHROPIC_API_KEY", inv["env_references"])
        self.assertEqual(len(inv["scheduled_jobs"]), 1)
        self.assertTrue(inv["vendor_url_files"])

    def test_secret_values_never_printed(self):
        report = scan(FIXTURE)
        blob = json.dumps(report.to_dict()) + render_receipt(report)
        self.assertNotIn(SECRET, blob)

    def test_real_env_file_not_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("rules\n")
            (root / ".env").write_text(f"ANTHROPIC_API_KEY={SECRET}\n")
            report = scan(root)
            blob = json.dumps(report.to_dict()) + render_receipt(report)
            self.assertNotIn(SECRET, blob)

    def test_receipt_sections_and_score(self):
        report = scan(FIXTURE)
        receipt = render_receipt(report)
        for heading in ("# Exit drill receipt", "## Transferred clean",
                        "## Degraded", "## Trapped", "## Fix first"):
            self.assertIn(heading, receipt)
        self.assertGreaterEqual(report.score, 0)
        self.assertLess(report.score, 100)
        self.assertGreater(report.recovery_minutes, 15)

    def test_empty_repo_flags_trapped_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = scan(tmp)
            titles = [f.title for f in report.findings]
            self.assertIn("No memory files in the repo", titles)
            self.assertIn("No instruction file in the repo", titles)

    def test_drill_grading(self):
        tasks = [
            {"id": "a", "prompt": "p", "expect_contains": ["evidence", "diff"]},
            {"id": "b", "prompt": "p", "expect_contains": ["evidence"]},
            {"id": "c", "prompt": "p"},
            {"id": "d", "prompt": "p"},
        ]
        results = {
            "a": {"output": "evidence from the diff"},
            "b": {"output": "no match here"},
            "c": {"status": "degraded", "note": "slower"},
        }
        graded = {g["id"]: g["status"] for g in grade_drill(tasks, results)}
        self.assertEqual(graded, {"a": "passed", "b": "failed",
                                  "c": "degraded", "d": "not_run"})

    def test_agent_home_schedules_detected_without_cron_lines(self):
        report = scan(AGENT_HOME)
        jobs = report.inventory["scheduled_jobs"]
        self.assertIn("cron.d/inbox-check.md", jobs)      # interval frontmatter
        self.assertIn("cron.d/heartbeat@30m.md", jobs)    # cron.d + interval@
        titles = [f.title for f in report.findings]
        self.assertTrue(any("scheduled job" in t for t in titles))

    def test_agent_home_persona_and_connectors_inventoried(self):
        report = scan(AGENT_HOME)
        self.assertEqual(report.inventory["persona_files"],
                         ["SOUL.md", "IDENTITY.md", "USER.md"])
        self.assertEqual(len(report.inventory["connector_files"]), 2)
        self.assertIn("EXAMPLE_API_KEY", report.inventory["env_references"])
        categories = {f.title: f.category for f in report.findings}
        self.assertTrue(any("persona" in t and c == "transferred"
                            for t, c in categories.items()))
        self.assertTrue(any("connector" in t and c == "degraded"
                            for t, c in categories.items()))

    def test_schedule_frontmatter_in_plain_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("rules\n")
            (root / "nightly.md").write_text("---\nschedule: daily 06:00\n---\nrun\n")
            report = scan(root)
            self.assertIn("nightly.md", report.inventory["scheduled_jobs"])

    def test_drill_failure_deducts(self):
        tasks = [{"id": "a", "prompt": "p"}]
        clean = scan(FIXTURE)
        failed = scan(FIXTURE, drill_tasks=tasks,
                      drill_results={"a": {"status": "failed"}})
        self.assertLess(failed.score, clean.score)


if __name__ == "__main__":
    unittest.main()
