#!/usr/bin/env python3
"""Behaviour tests for text-first channels and opt-in STE rendering."""

import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = Path(os.environ.get("CHECKPOINTS_SKILL_ROOT", str(SCRIPT_DIR.parent))).resolve()
SKILL_SCRIPTS = SKILL_ROOT / "scripts"
for entry in (str(SKILL_SCRIPTS), str(SCRIPT_DIR)):
    while entry in sys.path:
        sys.path.remove(entry)
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(SKILL_SCRIPTS))

import render_checkpoint
import validate_package

RENDERER = SKILL_SCRIPTS / "render_checkpoint.py"
TEXT_RENDERER = SKILL_SCRIPTS / "checkpoint_text.py"
LONG_MESSAGE = "Don't stop the review; " + "word " * 30


class TemporaryEvidence(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.root = self.base / "evidence"
        self.root.mkdir()
        self.evidence = self.root / "evidence.json"
        self.evidence.write_text("{}\n", encoding="utf-8")

    def tearDown(self):
        self.temporary.cleanup()

    def text_args(self, **overrides):
        values = {
            "output_root": str(self.root),
            "task_dir": "task",
            "task_title": "Test task",
            "lane": "test",
            "slug": "task",
            "checkpoint": 1,
            "denominator": 5,
            "completed": "Completed work.",
            "verified": "Readback passed.",
            "blockers": "None.",
            "estimate": "Planning judgement: 20% complete.",
            "evidence_path": str(self.evidence),
            "evidence_class": "real",
        }
        values.update(overrides)
        args = []
        for key, value in values.items():
            if value is not None:
                args.extend([f"--{key.replace('_', '-')}", str(value)])
        args.extend(["--next-step", "2", "Next."])
        args.extend(["--next-step", "3", "Work."])
        args.extend(["--user-input", "2", "prompt", "Confirm."])
        return args

    def run_text(self, args=None, human_blocker=False):
        command = [sys.executable, str(TEXT_RENDERER), *(args or self.text_args())]
        if human_blocker:
            command.append("--human-blocker")
        return subprocess.run(command, capture_output=True, text=True, timeout=15, check=False)

    def renderer_args(self, message="Completed work.", request_ste=False):
        args = [
            "--output-root", str(self.root),
            "--task-dir", "task",
            "--task-title", "Test task",
            "--lane", "test",
            "--slug", "task",
            "--checkpoint", "1",
            "--denominator", "5",
            "--completed", message,
            "--verified", "Readback passed.",
            "--next-step", "2", "Next.",
            "--next-step", "3", "Work.",
            "--blockers", "None.",
            "--estimate", "Planning judgement: 20% complete.",
            "--evidence-path", str(self.evidence),
            "--evidence-class", "real",
        ]
        if request_ste:
            args.append("--request-ste")
        return args

    def run_renderer(self, args):
        return subprocess.run([sys.executable, str(RENDERER), *args], capture_output=True, text=True, timeout=15, check=False)


class TextChannelTests(TemporaryEvidence):
    def setUp(self):
        super().setUp()
        self.module = importlib.import_module("checkpoint_text")

    def test_default_writes_markdown_without_card_assets(self):
        result = self.run_text()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Checkpoint 1/5", result.stdout)
        self.assertIn("Readback passed.", result.stdout)
        task = self.root / "task"
        files = list(task.iterdir())
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0].suffix, ".md")
        self.assertFalse(list(self.root.rglob("*.html")))
        self.assertFalse(list(task.glob("*.json")))
        text = files[0].read_text(encoding="utf-8")
        self.assertIn("Next.", text)
        self.assertIn("Confirm.", text)
        self.assertIn("Evidence SHA-256", text)

    def test_default_allows_long_contraction_and_semicolon(self):
        result = self.run_text(self.text_args(completed=LONG_MESSAGE))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Don't stop the review;", result.stdout)

    def test_active_markup_is_escaped_in_stdout_and_markdown(self):
        payload = "<img src=x onerror=alert(1)> [click](javascript:alert(1)) `fence`"
        result = self.run_text(self.text_args(task_title="<script>alert(1)</script>", completed=payload))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        record = next((self.root / "task").glob("*.md")).read_text(encoding="utf-8")
        combined = result.stdout + record
        for raw in ("<img src=x", "[click](javascript:alert(1))", "`fence`", "<script>alert(1)</script>"):
            self.assertNotIn(raw, combined)
        self.assertIn("&lt;img src=x", combined)
        self.assertIn("\\[click\\]", combined)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", combined)

    def test_human_blocker_routes_to_clarify_without_artifact(self):
        result = self.run_text(self.text_args(blockers="Delete two temporary files."), human_blocker=True)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("clarify", (result.stdout + result.stderr).lower())
        task = self.root / "task"
        self.assertFalse(task.exists() and any(task.iterdir()))

    def test_house_em_dash_still_fails_without_artifact(self):
        result = self.run_text(self.text_args(completed="Bad\u2014news."))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("em dash", result.stdout + result.stderr)
        task = self.root / "task"
        self.assertFalse(task.exists() and any(task.iterdir()))

    def test_overwrite_preserves_first_record(self):
        first = self.run_text()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        record = next((self.root / "task").glob("*.md"))
        before = record.read_bytes()
        second = self.run_text()
        self.assertNotEqual(second.returncode, 0)
        self.assertEqual(record.read_bytes(), before)

    def test_outside_evidence_is_rejected(self):
        outside = self.base / "outside.json"
        outside.write_text("{}\n", encoding="utf-8")
        result = self.run_text(self.text_args(evidence_path=str(outside)))
        self.assertNotEqual(result.returncode, 0)
        task = self.root / "task"
        self.assertFalse(task.exists() and any(task.iterdir()))


class RendererOptInTests(TemporaryEvidence):
    def test_html_without_ste_request_allows_long_contraction_and_semicolon(self):
        result = self.run_renderer(self.renderer_args(LONG_MESSAGE))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_default_marks_ste_not_requested(self):
        result = self.run_renderer(self.renderer_args())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        sidecar = json.loads(Path(payload["sidecar"]).read_text(encoding="utf-8"))
        readback = json.loads(Path(payload["readback"]).read_text(encoding="utf-8"))
        self.assertEqual(sidecar["ste_profile"], {"status": "not_requested"})
        self.assertEqual(sidecar["ste_checks"], {"status": "not_requested"})
        self.assertTrue(all(readback["checks"].values()))

    def test_explicit_ste_request_preserves_gate(self):
        result = self.run_renderer(self.renderer_args(LONG_MESSAGE, request_ste=True))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("STE rule check failed", result.stdout + result.stderr)
        self.assertFalse(list(self.root.rglob("*.html")))


class ChannelContractTests(TemporaryEvidence):
    def test_skill_and_evals_name_channel_contract(self):
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        evals = (SKILL_ROOT / "evals" / "evals.json").read_text(encoding="utf-8")
        for marker in (
            "Use plain-text checkpoints by default",
            "Do not invoke `scripts/render_checkpoint.py` for ordinary checkpoints",
            "HTML checkpoints, only on explicit request",
            "Use the clarify card",
            "`--request-ste`",
        ):
            self.assertIn(marker, skill)
        for marker in (
            "plain text is the default",
            "HTML requires an explicit request",
            "human blocker routes to clarify",
            "long or contracted checkpoint message",
        ):
            self.assertIn(marker, evals)

    def test_validator_exposes_channel_checks(self):
        report = validate_package.validate(SKILL_ROOT, SKILL_ROOT.parents[2])
        checks = {check["name"]: check["passed"] for check in report["checks"]}
        required = {
            "channel_text_default",
            "channel_html_explicit",
            "channel_blocker_clarify",
            "renderer_ste_opt_in",
            "text_renderer_escapes_active_content",
        }
        self.assertTrue(required.issubset(checks), required - set(checks))
        self.assertTrue(all(checks[name] for name in required), {name: checks[name] for name in required})


if __name__ == "__main__":
    unittest.main()
