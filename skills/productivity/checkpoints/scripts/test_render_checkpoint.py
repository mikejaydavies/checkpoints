#!/usr/bin/env python3
"""Synthetic tests for the portable checkpoints skill."""

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import contextlib
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_SKILL_ROOT = SCRIPT_DIR.parent
SKILL_ROOT = Path(
    os.environ.get("CHECKPOINTS_SKILL_ROOT", str(DEFAULT_SKILL_ROOT))
).resolve()
SKILL_SCRIPTS = SKILL_ROOT / "scripts"
for entry in (str(SKILL_SCRIPTS), str(SCRIPT_DIR)):
    while entry in sys.path:
        sys.path.remove(entry)
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(SKILL_SCRIPTS))

import render_checkpoint
import validate_package

RENDERER = SKILL_SCRIPTS / "render_checkpoint.py"
TEMPLATE = SKILL_ROOT / "templates" / "summary.html"
WORD_PATTERN = re.compile(r"\b[\w\u2019'-]+\b")
SYNTHETIC_STATIC_VERIFICATION = (
    "# Verification\n\n"
    "| Acceptance state | Status | Basis |\n"
    "| --- | --- | --- |\n"
    "| Technical checks | Recorded externally | Outside the package |\n\n"
    "## Evidence index\n\n"
    "No test result is recorded in this document.\n\n"
    "Results live in `evidence/round-b5-run-summary.json`, "
    "`evidence/round-b5/local-summary-1.json`, "
    "`evidence/round-b5/final-checks-1.json` and "
    "`evidence/final-evidence-index-b5.json`.\n"
)
USES_NEW_CLI = hasattr(render_checkpoint, "ste_rule_check")
SUPPORTS_STE_OPT_IN = hasattr(render_checkpoint, "STE_OPT_IN")


class ListParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.section = None
        self.items = {"Next steps": [], "What I need from you": []}
        self.labels = []
        self.section_labels = []
        self.in_item = False
        self.in_label = False
        self.current = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "section":
            self.section = attributes.get("aria-label")
            self.section_labels.append(self.section)
        elif tag == "li" and self.section in self.items:
            self.in_item = True
            self.current = []
        elif tag == "div" and "label" in attributes.get("class", "").split():
            self.in_label = True
            self.current = []

    def handle_endtag(self, tag):
        if tag == "li" and self.in_item:
            self.items[self.section].append(" ".join("".join(self.current).split()))
            self.in_item = False
        elif tag == "div" and self.in_label:
            self.labels.append(" ".join("".join(self.current).split()))
            self.in_label = False
        elif tag == "section":
            self.section = None

    def handle_data(self, data):
        if self.in_item or self.in_label:
            self.current.append(data)


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bare_css_variable_names(css_text):
    missing = []
    index = 0
    while True:
        found = css_text.find("var(", index)
        if found < 0:
            break
        position = found + 4
        depth = 1
        while position < len(css_text) and depth > 0:
            character = css_text[position]
            if character == "(":
                depth += 1
            elif character == ")":
                depth -= 1
            position += 1
        inner = css_text[found + 4:position - 1]
        parts = inner.split(",", 1)
        if len(parts) != 2 or not parts[1].strip():
            missing.append(parts[0].strip())
        index = position
    return missing


class RendererTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.root = self.base / "evidence"
        self.root.mkdir()
        self.evidence = self.root / "evidence.json"
        self.evidence.write_text("{}\n", encoding="utf-8")

    def tearDown(self):
        self.temporary.cleanup()

    def make_args(self, **overrides):
        request_ste = overrides.pop("request_ste", True)
        legacy_next = overrides.pop("next", None)
        next_steps_override = overrides.pop("next_steps", None)
        user_inputs_override = overrides.pop("user_inputs", None)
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
        checkpoint = int(values["checkpoint"])
        denominator = int(values["denominator"])
        args = []
        for key, value in values.items():
            if value is None:
                continue
            args.extend([f"--{key.replace('_', '-')}", str(value)])
        if USES_NEW_CLI:
            if next_steps_override is None:
                targets = []
                if 1 <= checkpoint < denominator:
                    targets = list(
                        range(checkpoint + 1, min(checkpoint + 2, denominator) + 1)
                    )
                if len(targets) == 2:
                    next_steps_override = [
                        (targets[0], legacy_next or "Next."),
                        (targets[1], legacy_next or "Work."),
                    ]
                elif len(targets) == 1:
                    next_steps_override = [(targets[0], legacy_next or "Next work.")]
                else:
                    next_steps_override = []
            for target, summary in next_steps_override:
                args.extend(["--next-step", str(target), str(summary)])
            for target, kind, text in (user_inputs_override or []):
                args.extend(["--user-input", str(target), str(kind), str(text)])
        else:
            args.extend(["--next", legacy_next or "Next work."])
        if SUPPORTS_STE_OPT_IN and request_ste:
            args.append("--request-ste")
        return args

    def run_renderer(self, args=None, script=RENDERER):
        return subprocess.run(
            [sys.executable, str(script), *(args or self.make_args())],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )

    def assert_failed(self, result):
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)

    def copy_skill(self, name="copied-skill"):
        destination = self.base / name
        shutil.copytree(
            SKILL_ROOT,
            destination,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        return destination

    def failing_line(self, result):
        lines = [line for line in result.stderr.strip().splitlines() if line.strip()]
        return lines[-1] if lines else ""

    def test_positive_render_and_readback(self):
        result = self.run_renderer()
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        html_path = Path(payload["html"])
        sidecar_path = Path(payload["sidecar"])
        readback_path = Path(payload["readback"])
        self.assertTrue(html_path.is_file())
        self.assertTrue(sidecar_path.is_file())
        self.assertTrue(readback_path.is_file())
        html_text = html_path.read_text(encoding="utf-8")
        sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
        readback = json.loads(readback_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["percentage"], 20)
        self.assertEqual(sidecar["skill_version"], "0.3.1")
        self.assertEqual(sidecar["evidence_path"], str(self.evidence.resolve()))
        self.assertEqual(sidecar["ste_profile"]["profile_id"], "ASD-STE100-ISSUE9-LOCAL-V1")
        self.assertEqual(sidecar["ste_profile"]["dictionary_status"], "not_assessed")
        self.assertEqual(sidecar["ste_profile"]["certification_status"], "not_claimed")
        self.assertEqual(sidecar["ste_profile"]["manual_review_status"], "required")
        self.assertEqual(
            [item["target_checkpoint"] for item in sidecar["next_steps"]],
            [2, 3],
        )
        self.assertEqual(sidecar["user_inputs"], [])
        self.assertEqual(
            set(sidecar["ste_checks"]),
            {
                "Task title", "Completed", "Verified", "Blockers",
                "Estimate", "next_steps", "user_input",
            },
        )
        self.assertNotIn(str(self.evidence.resolve()), html_text)
        self.assertIn('aria-valuetext="Checkpoint 1 of 5, 20 percent complete"', html_text)
        self.assertIn("Evidence class real", html_text)
        self.assertIn("No input is needed for the next stages.", html_text)
        parser = ListParser()
        parser.feed(html_text)
        self.assertEqual(parser.labels.count("Next steps"), 1)
        self.assertEqual(parser.labels.count("What I need from you"), 1)
        self.assertEqual(len(parser.items["Next steps"]), 2)
        self.assertTrue(readback["readback_passed"])
        self.assertTrue(all(readback["checks"].values()))
        self.assertTrue(readback["dom_matches_sidecar"])
        self.assertTrue(readback["readback_json_readback"])
        self.assertTrue(payload["readback_json_readback"])
        self.assertEqual(
            hashlib.sha256(html_path.read_bytes()).hexdigest(),
            sidecar["artefact_sha256"],
        )

    def test_percentage_rounding(self):
        for checkpoint, denominator, expected in ((1, 3, 33), (2, 3, 67), (3, 3, 100), (1, 8, 13)):
            with self.subTest(checkpoint=checkpoint, denominator=denominator):
                stem = f"task-{checkpoint}-{denominator}"
                result = self.run_renderer(self.make_args(
                    task_dir=stem,
                    slug=stem,
                    checkpoint=checkpoint,
                    denominator=denominator,
                ))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["percentage"], expected)

    def test_html_escaping(self):
        result = self.run_renderer(self.make_args(
            task_title='<img src=x onerror=alert(1)> & "Quoted"',
        ))
        self.assertEqual(result.returncode, 0, result.stderr)
        html_text = Path(json.loads(result.stdout)["html"]).read_text(encoding="utf-8")
        self.assertNotIn("<img", html_text)
        self.assertIn("&lt;img", html_text)
        self.assertIn("&amp;", html_text)
        self.assertIn("&quot;Quoted&quot;", html_text)

    def test_em_dash_rejected_and_uk_prose_accepted(self):
        rejected = self.run_renderer(self.make_args(
            completed="Behaviour \u2014 colour",
        ))
        self.assert_failed(rejected)
        self.assertIn("em dash", (rejected.stdout + rejected.stderr).lower())
        self.assertFalse((self.root / "task").exists())
        accepted = self.run_renderer(self.make_args(
            task_dir="uk-prose", slug="uk-prose",
            completed="Behaviour is organised for colour review.",
        ))
        self.assertEqual(accepted.returncode, 0, accepted.stderr)

    def test_invalid_checkpoints(self):
        for overrides in (
            {"checkpoint": 0},
            {"checkpoint": 6},
            {"denominator": 0},
            {"denominator": 101},
        ):
            with self.subTest(overrides=overrides):
                result = self.run_renderer(self.make_args(**overrides))
                self.assert_failed(result)
        self.assertFalse((self.root / "task").exists())

    def test_required_declarations(self):
        for flag in ("--denominator", "--evidence-class"):
            with self.subTest(flag=flag):
                args = self.make_args()
                index = args.index(flag)
                del args[index:index + 2]
                self.assert_failed(self.run_renderer(args))

    def test_path_components_rejected(self):
        for overrides in (
            {"task_dir": "../outside"},
            {"task_dir": "/outside"},
            {"task_dir": "bad\\dir"},
            {"lane": "../lane"},
            {"slug": "bad/slug"},
        ):
            with self.subTest(overrides=overrides):
                self.assert_failed(self.run_renderer(self.make_args(**overrides)))
        self.assertFalse((self.base / "outside").exists())

    def test_missing_output_root_is_not_created(self):
        missing = self.root / "missing"
        result = self.run_renderer(self.make_args(output_root=str(missing)))
        self.assert_failed(result)
        self.assertFalse(missing.exists())

    def test_symlink_escape_rejected(self):
        outside = self.base / "outside"
        outside.mkdir()
        try:
            (self.root / "link").symlink_to(outside, target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        result = self.run_renderer(self.make_args(task_dir="link"))
        self.assert_failed(result)
        self.assertEqual(list(outside.iterdir()), [])

    def test_control_and_formatting_characters_rejected(self):
        for value in ("bad\x01text", "bad\ntext", "bad\u202etext"):
            with self.subTest(value=repr(value)):
                self.assert_failed(self.run_renderer(self.make_args(completed=value)))
        with self.assertRaises(ValueError):
            render_checkpoint.validate_text("bad\x00text", "Completed")

    def test_overwrite_refused_without_changes(self):
        first = self.run_renderer()
        self.assertEqual(first.returncode, 0, first.stderr)
        html_path = Path(json.loads(first.stdout)["html"])
        before = hashlib.sha256(html_path.read_bytes()).hexdigest()
        second = self.run_renderer()
        self.assert_failed(second)
        after = hashlib.sha256(html_path.read_bytes()).hexdigest()
        self.assertEqual(before, after)

    def test_missing_evidence_rejected(self):
        result = self.run_renderer(self.make_args(
            evidence_path=str(self.root / "missing.json"),
        ))
        self.assert_failed(result)
        self.assertFalse((self.root / "task").exists())

    def test_word_cap(self):
        result = self.run_renderer(self.make_args(completed="word " * 150))
        self.assert_failed(result)

    def test_acceptance_metadata_requires_visibility_confirmation(self):
        rejected = self.run_renderer(self.make_args(evidence_class="acceptance"))
        self.assert_failed(rejected)
        accepted = self.run_renderer(self.make_args(
            task_dir="accepted",
            slug="accepted",
            evidence_class="acceptance",
            delivery_status="visibility_confirmed",
        ))
        self.assertEqual(accepted.returncode, 0, accepted.stderr)

    def test_active_template_content_rejected(self):
        copied = self.base / "copied-skill"
        shutil.copytree(SKILL_ROOT, copied)
        template = copied / "templates" / "summary.html"
        button = "<" + "button>Go</" + "button>"
        template.write_text(
            template.read_text(encoding="utf-8").replace("</main>", button + "</main>"),
            encoding="utf-8",
        )
        result = self.run_renderer(script=copied / "scripts" / "render_checkpoint.py")
        self.assert_failed(result)

    def test_legitimate_forbidden_looking_prose_passes(self):
        result = self.run_renderer(self.make_args(
            completed="The notes mention url( and javascript: inside prose.",
            verified="A button-like label and @import text stay as wording.",
            next="Quoted text may contain window.hermes.send as prose.",
        ))
        self.assertEqual(result.returncode, 0, result.stderr)
        html_text = Path(json.loads(result.stdout)["html"]).read_text(encoding="utf-8")
        self.assertIn("url(", html_text)
        self.assertIn("javascript:", html_text)
        self.assertIn("button-like", html_text)

    def test_active_template_content_names_token(self):
        copied = self.copy_skill("copied-token-skill")
        template = copied / "templates" / "summary.html"
        template.write_text(
            template.read_text(encoding="utf-8").replace("</main>", "<button>Go</button></main>"),
            encoding="utf-8",
        )
        result = self.run_renderer(script=copied / "scripts" / "render_checkpoint.py")
        self.assert_failed(result)
        self.assertIn("button", (result.stdout + result.stderr).lower())

    def test_dom_level_active_content_tokens(self):
        payloads = (
            ("<script>alert(1)</script>", "script"),
            ('<div data-hermes-send="x"></div>', "data-hermes-send"),
            ('<div onclick="go()"></div>', "onclick"),
            ("<style>.x{background:url(host.png)}</style>", "url("),
            ('<a href="javascript:void(0)">x</a>', "javascript:"),
        )
        for index, (payload, token) in enumerate(payloads):
            with self.subTest(token=token):
                copied = self.copy_skill(f"copied-active-{index}")
                template = copied / "templates" / "summary.html"
                template.write_text(
                    template.read_text(encoding="utf-8").replace(
                        "</main>", payload + "</main>"
                    ),
                    encoding="utf-8",
                )
                result = self.run_renderer(
                    self.make_args(task_dir=f"active-{index}", slug=f"active-{index}"),
                    script=copied / "scripts" / "render_checkpoint.py",
                )
                self.assert_failed(result)
                self.assertIn(token, (result.stdout + result.stderr).lower())

    def test_active_content_meta_refresh_and_srcset_tokens(self):
        meta = render_checkpoint.find_active_content(
            '<meta http-equiv="refresh" content="0; url=/next">'
        )
        source = render_checkpoint.find_active_content('<source srcset="/next.png">')
        self.assertIn("meta-refresh", meta)
        self.assertIn("srcset", source)
        for index, (payload, token) in enumerate((
            ('<meta http-equiv="refresh" content="0; url=/next">', "meta-refresh"),
            ('<source srcset="/next.png">', "srcset"),
        )):
            with self.subTest(token=token):
                copied = self.copy_skill(f"copied-a2-active-{index}")
                template = copied / "templates" / "summary.html"
                template.write_text(
                    template.read_text(encoding="utf-8").replace(
                        "</head>", payload + "</head>"
                    ),
                    encoding="utf-8",
                )
                result = self.run_renderer(
                    self.make_args(
                        task_dir=f"a2-active-{index}",
                        slug=f"a2-active-{index}",
                    ),
                    script=copied / "scripts" / "render_checkpoint.py",
                )
                self.assert_failed(result)
                self.assertIn(token, (result.stdout + result.stderr).lower())
        prose = self.run_renderer(self.make_args(
            task_dir="a2-prose",
            slug="a2-prose",
            completed="Notes mention meta refresh and srcset as plain wording.",
        ))
        self.assertEqual(prose.returncode, 0, prose.stderr)

    def test_synchronized_path_swap_after_validation_rejected(self):
        outside = self.base / "outside-evidence.json"
        outside.write_text("{}\n", encoding="utf-8")
        barrier = threading.Barrier(2)
        original_render_template = render_checkpoint.render_template

        def attacker():
            barrier.wait(timeout=10)
            self.evidence.rename(self.root / "evidence-moved.json")
            self.evidence.symlink_to(outside)

        def hooked(fields):
            thread = threading.Thread(target=attacker)
            thread.start()
            barrier.wait(timeout=10)
            thread.join(timeout=10)
            return original_render_template(fields)

        render_checkpoint.render_template = hooked
        argv = [sys.argv[0], *self.make_args()]
        try:
            with mock.patch.object(sys, "argv", argv):
                with contextlib.redirect_stdout(io.StringIO()):
                    with self.assertRaises((ValueError, RuntimeError)):
                        render_checkpoint.main()
        finally:
            render_checkpoint.render_template = original_render_template
        self.assertEqual(outside.read_text(encoding="utf-8"), "{}\n")
        self.assertFalse((self.root / "task").exists())

    def test_evidence_outside_root_rejected_without_card(self):
        outside = self.base / "outside.json"
        outside.write_text("{}\n", encoding="utf-8")
        result = self.run_renderer(self.make_args(evidence_path=str(outside)))
        self.assert_failed(result)
        self.assertFalse((self.root / "task").exists())

    def test_evidence_read_errors_are_non_specific(self):
        directory = self.root / "folder"
        directory.mkdir()
        outside = self.base / "outside.json"
        outside.write_text("{}\n", encoding="utf-8")
        broken = self.root / "broken.json"
        broken.symlink_to(self.root / "absent.json")
        unreadable = self.root / "locked.json"
        unreadable.write_text("{}\n", encoding="utf-8")
        unreadable.chmod(0)
        cases = (
            str(self.root / "missing.json"),
            str(directory),
            str(outside),
            str(broken),
            str(unreadable),
        )
        messages = []
        try:
            for index, path in enumerate(cases):
                with self.subTest(path=path):
                    result = self.run_renderer(self.make_args(
                        task_dir=f"read-error-{index}",
                        slug=f"read-error-{index}",
                        evidence_path=path,
                    ))
                    self.assert_failed(result)
                    self.assertFalse((self.root / f"read-error-{index}").exists())
                    messages.append(self.failing_line(result))
        finally:
            unreadable.chmod(0o644)
        self.assertEqual(len(set(messages)), 1, messages)

    def test_evidence_symlink_cases_rejected(self):
        valid_link = self.root / "valid-link.json"
        valid_link.symlink_to(self.evidence)
        broken = self.root / "broken-link.json"
        broken.symlink_to(self.root / "not-there.json")
        for index, path in enumerate((valid_link, broken)):
            with self.subTest(path=str(path)):
                result = self.run_renderer(self.make_args(
                    task_dir=f"symlink-evidence-{index}",
                    slug=f"symlink-evidence-{index}",
                    evidence_path=str(path),
                ))
                self.assert_failed(result)
                self.assertFalse((self.root / f"symlink-evidence-{index}").exists())

    def test_filename_stem_has_numerator_and_denominator(self):
        result = self.run_renderer(self.make_args(
            task_dir="stem-check", slug="stem-check", checkpoint=2, denominator=5,
        ))
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(Path(payload["html"]).name, "test-stem-check-cp2-of-5-40.html")
        self.assertEqual(
            Path(payload["sidecar"]).name, "test-stem-check-cp2-of-5-40.json"
        )
        self.assertEqual(
            Path(payload["readback"]).name,
            "test-stem-check-cp2-of-5-40-readback.json",
        )
        sidecar = json.loads(Path(payload["sidecar"]).read_text(encoding="utf-8"))
        self.assertEqual(sidecar["checkpoint_numerator"], 2)
        self.assertEqual(sidecar["checkpoint_denominator"], 5)
        second = self.run_renderer(self.make_args(
            task_dir="stem-other", slug="stem-other", checkpoint=1, denominator=4,
        ))
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(
            Path(json.loads(second.stdout)["html"]).name,
            "test-stem-other-cp1-of-4-25.html",
        )

    def test_component_length_boundaries(self):
        long_name = "a" + "b" * 63
        accepted = self.run_renderer(self.make_args(
            task_dir=long_name, lane="test", slug="length-ok",
        ))
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        too_long = "a" + "b" * 64
        for overrides in (
            {"task_dir": too_long},
            {"lane": too_long},
            {"slug": too_long},
        ):
            with self.subTest(overrides=overrides):
                self.assert_failed(self.run_renderer(self.make_args(**overrides)))

    def test_windows_reserved_names_rejected(self):
        names = ["CON", "PRN", "AUX", "NUL"]
        names += [f"COM{index}" for index in range(1, 10)]
        names += [f"LPT{index}" for index in range(1, 10)]
        for name in names:
            for variant in (name, name.lower(), name.capitalize()):
                with self.subTest(name=variant):
                    with self.assertRaises(ValueError):
                        render_checkpoint.validate_component(variant, "Task directory")
                    with self.assertRaises(ValueError):
                        render_checkpoint.validate_component(variant, "Lane")
                    with self.assertRaises(ValueError):
                        render_checkpoint.validate_component(variant, "Slug")
        result = self.run_renderer(self.make_args(task_dir="CON"))
        self.assert_failed(result)
        self.assertFalse((self.root / "CON").exists())

    def test_no_follow_and_symlink_cases(self):
        inside = self.root / "real"
        inside.mkdir()
        (self.root / "inside-link").symlink_to(inside, target_is_directory=True)
        result = self.run_renderer(self.make_args(task_dir="inside-link"))
        self.assert_failed(result)
        self.assertEqual(list(inside.iterdir()), [])
        (self.root / "dangling").symlink_to(
            self.root / "missing-directory", target_is_directory=True
        )
        dangling = self.run_renderer(self.make_args(task_dir="dangling"))
        self.assert_failed(dangling)
        task_dir = self.root / "task"
        task_dir.mkdir()
        outside_file = self.base / "outside-target.html"
        outside_file.write_text("keep\n", encoding="utf-8")
        (task_dir / "test-task-cp1-of-5-20.html").symlink_to(outside_file)
        linked = self.run_renderer()
        self.assert_failed(linked)
        self.assertEqual(outside_file.read_text(encoding="utf-8"), "keep\n")
        self.assertFalse((task_dir / "test-task-cp1-of-5-20.json").exists())

    def test_deterministic_race_and_secure_helpers(self):
        target = self.root / "raced"
        target.mkdir()
        (self.root / "raced-link").symlink_to(target, target_is_directory=True)
        root_fd = render_checkpoint.open_root_directory(self.root)
        try:
            with self.assertRaises((OSError, ValueError)):
                render_checkpoint.create_task_directory(root_fd, self.root, "raced-link")
        finally:
            os.close(root_fd)
        self.assertEqual(list(target.iterdir()), [])
        write_target = self.root / "write-check"
        write_target.mkdir()
        outside_file = self.base / "outside-write.html"
        outside_file.write_text("keep\n", encoding="utf-8")
        (write_target / "race.html").symlink_to(outside_file)
        task_fd = os.open(str(write_target), os.O_RDONLY | render_checkpoint.DIRECTORY_FLAG)
        try:
            with self.assertRaises((OSError, ValueError)):
                render_checkpoint.write_new_file(
                    task_fd, write_target, "race.html", "new\n"
                )
        finally:
            os.close(task_fd)
        self.assertEqual(outside_file.read_text(encoding="utf-8"), "keep\n")

    def test_evidence_hash_bound_in_sidecar_and_readback(self):
        result = self.run_renderer()
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        evidence_hash = sha256_file(self.evidence)
        sidecar = json.loads(Path(payload["sidecar"]).read_text(encoding="utf-8"))
        readback = json.loads(Path(payload["readback"]).read_text(encoding="utf-8"))
        self.assertEqual(sidecar["evidence_sha256"], evidence_hash)
        self.assertEqual(readback["evidence_sha256"], evidence_hash)
        self.assertEqual(payload["evidence_sha256"], evidence_hash)
        self.assertTrue(readback["checks"]["evidence_hash_match"])

    def test_renderer_reads_back_readback_and_reports_hash(self):
        result = self.run_renderer()
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        readback_path = Path(payload["readback"])
        readback = json.loads(readback_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["readback_sha256"], sha256_file(readback_path))
        self.assertTrue(readback["readback_passed"])
        self.assertTrue(all(readback["checks"].values()))
        self.assertEqual(readback["sidecar_sha256"], sha256_file(payload["sidecar"]))
        self.assertEqual(readback["html_sha256"], sha256_file(payload["html"]))

    def test_css_variables_have_fallbacks(self):
        template = TEMPLATE.read_text(encoding="utf-8")
        self.assertIn("var(", template)
        self.assertEqual(bare_css_variable_names(template), [])
        result = self.run_renderer()
        self.assertEqual(result.returncode, 0, result.stderr)
        html_text = Path(json.loads(result.stdout)["html"]).read_text(encoding="utf-8")
        self.assertEqual(bare_css_variable_names(html_text), [])
        self.assertIn("var(--accent, #0969da)", html_text)

    def test_word_limit_boundaries(self):
        def count(text):
            return len(WORD_PATTERN.findall(text))

        others = [
            "Test task",
            "Checkpoint 1/5",
            "test",
            "Readback passed.",
            "Next work.",
            "None.",
            "Planning judgement: 20% complete.",
        ]
        base_count = count(" ".join(others))
        for words, suffix, should_pass in (
            (149, "below", True),
            (150, "at-limit", False),
        ):
            remaining = words - base_count
            sentences = []
            while remaining > 0:
                size = min(25, remaining)
                sentences.append(" ".join(["word"] * size) + ".")
                remaining -= size
            completed = " ".join(sentences)
            self.assertEqual(
                count(" ".join([completed, *others])),
                words,
            )
            result = self.run_renderer(self.make_args(
                task_dir=f"word-{suffix}",
                slug=f"word-{suffix}",
                completed=completed,
            ))
            if should_pass:
                self.assertEqual(result.returncode, 0, result.stderr)
            else:
                self.assert_failed(result)
                self.assertFalse((self.root / f"word-{suffix}").exists())

    def test_placeholder_like_input_rejected(self):
        for value in ("{{TASK_TITLE}}", "{{", "}}", "before {{X}} after"):
            with self.subTest(value=value):
                result = self.run_renderer(self.make_args(completed=value))
                self.assert_failed(result)
                self.assertFalse((self.root / "task").exists())

    def test_percentage_monotonic(self):
        for denominator in range(1, 101):
            values = [
                render_checkpoint.checkpoint_percentage(checkpoint, denominator)
                for checkpoint in range(1, denominator + 1)
            ]
            with self.subTest(denominator=denominator):
                self.assertEqual(values[-1], 100)
                self.assertTrue(
                    all(values[index] <= values[index + 1] for index in range(len(values) - 1)),
                    values,
                )
                if denominator > 1:
                    self.assertTrue(all(value < 100 for value in values[:-1]), values)


    def test_ste_word_count_categories(self):
        fixtures = {
            "10 kg": 1,
            '"Michael ' + 'Davies"': 1,
            '"Next steps"': 1,
            "well-known": 1,
            "(two words)": 1,
            "U.S.": 1,
            "A2": 1,
            "20%": 1,
            "3.5 mL": 1,
            "one two": 2,
            "Michael " + "Davies": 2,
            "two words": 2,
            "well known": 2,
            "(two words) extra": 2,
            "10 items": 2,
            "U S": 2,
        }
        for text, expected in fixtures.items():
            with self.subTest(text=text):
                self.assertEqual(render_checkpoint.ste_word_count(text), expected)

    def test_ste_sentence_count_boundaries(self):
        fixtures = (
            ("First item: Second item.", 2),
            ("One. Two.", 2),
            ("One! Two? Three.", 3),
            ("U.S. Army.", 1),
            ("Use e.g. this form.", 1),
            ("A value of 3.5 mL stays.", 1),
            ("No punctuation here", 1),
            ("", 0),
        )
        for text, expected in fixtures:
            with self.subTest(text=text):
                self.assertEqual(render_checkpoint.ste_sentence_count(text), expected)

    def test_ste_descriptive_word_limit_boundaries(self):
        passing = render_checkpoint.ste_rule_check(
            " ".join(["word"] * 25), "descriptive"
        )
        self.assertEqual(passing, [])
        failing = render_checkpoint.ste_rule_check(
            " ".join(["word"] * 26), "descriptive", field="Completed"
        )
        rules = {item["rule"] for item in failing}
        self.assertIn("6.3", rules)
        self.assertIn("4.1", rules)
        self.assertTrue(all("Completed" in item["message"] for item in failing))
        split = render_checkpoint.ste_rule_check(
            " ".join(["word"] * 13) + ". " + " ".join(["word"] * 13) + ".",
            "descriptive",
        )
        self.assertNotIn("6.3", {item["rule"] for item in split})

    def test_ste_procedural_word_limit_boundaries(self):
        passing = render_checkpoint.ste_rule_check(
            " ".join(["word"] * 20), "procedural"
        )
        self.assertEqual(passing, [])
        failing = render_checkpoint.ste_rule_check(
            " ".join(["word"] * 21), "procedural", field="user_input"
        )
        rules = {item["rule"] for item in failing}
        self.assertIn("5.1", rules)
        self.assertNotIn("6.3", rules)
        self.assertTrue(any("user_input" in item["message"] for item in failing))

    def test_ste_paragraph_sentence_limit_boundaries(self):
        six = " ".join(["One."] * 6)
        seven = " ".join(["One."] * 7)
        self.assertNotIn(
            "6.6",
            {item["rule"] for item in render_checkpoint.ste_rule_check(six, "descriptive")},
        )
        failing = render_checkpoint.ste_rule_check(seven, "descriptive", field="Estimate")
        self.assertIn("6.6", {item["rule"] for item in failing})
        self.assertTrue(any("Estimate" in item["message"] for item in failing))

    def test_ste_semicolon_and_contraction_rejected(self):
        for mode in ("descriptive", "procedural"):
            with self.subTest(mode=mode):
                semicolon = render_checkpoint.ste_rule_check(
                    "Do this; do that.", mode, field="Blockers"
                )
                self.assertIn("8.1", {item["rule"] for item in semicolon})
                self.assertTrue(any("Blockers" in item["message"] for item in semicolon))
                contraction = render_checkpoint.ste_rule_check(
                    "Don't do this.", mode, field="Verified"
                )
                self.assertIn("4.2", {item["rule"] for item in contraction})
                self.assertTrue(any("Verified" in item["message"] for item in contraction))
        for text in ("We\u2019re ready.", "It isn't done.", "They've finished."):
            with self.subTest(text=text):
                self.assertIn(
                    "4.2",
                    {
                        item["rule"]
                        for item in render_checkpoint.ste_rule_check(text, "descriptive")
                    },
                )
        self.assertEqual(
            render_checkpoint.ste_rule_check("Michael's plan is ready.", "descriptive"),
            [],
        )

    def test_ste_em_dash_reports_rule_and_field(self):
        result = render_checkpoint.ste_rule_check(
            "Completed\u2014work.", "descriptive", field="Completed"
        )
        self.assertTrue(result)
        self.assertTrue(
            any(
                "em dash" in item["message"].lower()
                or "u+2014" in item["message"].lower()
                for item in result
            )
        )
        self.assertTrue(all("Completed" in item["message"] for item in result))

    def test_ste_unknown_mode_rejected(self):
        with self.assertRaises(ValueError):
            render_checkpoint.ste_rule_check("Text.", "narrative")

    def test_next_steps_two_and_one_remaining(self):
        two = self.run_renderer(self.make_args(
            task_dir="two", slug="two", checkpoint=1, denominator=5,
            next_steps=[(2, "The evidence review starts."), (3, "The report follows.")],
        ))
        self.assertEqual(two.returncode, 0, two.stderr)
        sidecar = json.loads(
            Path(json.loads(two.stdout)["sidecar"]).read_text(encoding="utf-8")
        )
        self.assertEqual(
            [(item["target_checkpoint"], item["summary"]) for item in sidecar["next_steps"]],
            [(2, "The evidence review starts."), (3, "The report follows.")],
        )
        one = self.run_renderer(self.make_args(
            task_dir="one", slug="one", checkpoint=4, denominator=5,
            next_steps=[(5, "The final report follows.")],
        ))
        self.assertEqual(one.returncode, 0, one.stderr)
        sidecar_one = json.loads(
            Path(json.loads(one.stdout)["sidecar"]).read_text(encoding="utf-8")
        )
        self.assertEqual(
            [item["target_checkpoint"] for item in sidecar_one["next_steps"]],
            [5],
        )

    def test_next_steps_final_empty_states(self):
        result = self.run_renderer(self.make_args(
            task_dir="final", slug="final", checkpoint=5, denominator=5,
            next_steps=[], user_inputs=[],
        ))
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        html_text = Path(payload["html"]).read_text(encoding="utf-8")
        sidecar = json.loads(Path(payload["sidecar"]).read_text(encoding="utf-8"))
        self.assertEqual(sidecar["next_steps"], [])
        self.assertEqual(sidecar["user_inputs"], [])
        self.assertIn("No further stages.", html_text)
        self.assertIn("No input is needed.", html_text)
        parser = ListParser()
        parser.feed(html_text)
        self.assertEqual(parser.labels.count("Next steps"), 1)
        self.assertEqual(parser.labels.count("What I need from you"), 1)
        self.assertEqual(parser.section_labels.count("Next steps"), 1)
        self.assertEqual(parser.section_labels.count("What I need from you"), 1)
        self.assertEqual(parser.items["Next steps"], [])
        self.assertEqual(parser.items["What I need from you"], [])

    def test_no_input_empty_state_before_final(self):
        result = self.run_renderer(self.make_args(
            task_dir="no-input", slug="no-input", checkpoint=4, denominator=5,
            next_steps=[(5, "The final report follows.")], user_inputs=[],
        ))
        self.assertEqual(result.returncode, 0, result.stderr)
        html_text = Path(json.loads(result.stdout)["html"]).read_text(encoding="utf-8")
        self.assertIn("No input is needed for the next stages.", html_text)
        self.assertNotIn("No input is needed.", html_text)

    def test_next_steps_target_errors(self):
        cases = (
            ("missing", {"checkpoint": 4, "denominator": 5, "next_steps": []}, ("target_checkpoint",)),
            ("too-many", {"checkpoint": 1, "denominator": 5, "next_steps": [(2, "Two."), (3, "Three."), (4, "Four.")]}, ("target_checkpoint",)),
            ("duplicate", {"checkpoint": 4, "denominator": 5, "next_steps": [(5, "Five."), (5, "Five again.")]}, ("duplicate",)),
            ("past", {"checkpoint": 4, "denominator": 5, "next_steps": [(4, "Four.")]}, ("target_checkpoint",)),
            ("current", {"checkpoint": 2, "denominator": 5, "next_steps": [(2, "Two."), (3, "Three.")]}, ("target_checkpoint",)),
            ("beyond", {"checkpoint": 4, "denominator": 5, "next_steps": [(5, "Five."), (6, "Six.")]}, ("target_checkpoint",)),
            ("order", {"checkpoint": 1, "denominator": 5, "next_steps": [(3, "Three."), (2, "Two.")]}, ("target_checkpoint",)),
            ("skip", {"checkpoint": 1, "denominator": 5, "next_steps": [(2, "Two."), (4, "Four.")]}, ("target_checkpoint",)),
        )
        for suffix, overrides, terms in cases:
            with self.subTest(case=suffix):
                result = self.run_renderer(self.make_args(
                    task_dir=f"target-{suffix}", slug=f"target-{suffix}", **overrides,
                ))
                self.assert_failed(result)
                combined = (result.stdout + result.stderr).lower()
                for term in terms:
                    self.assertIn(term.lower(), combined)
                self.assertFalse((self.root / f"target-{suffix}").exists())

    def test_final_checkpoint_rejects_entries(self):
        cases = (
            ("next", {"next_steps": [(5, "Five.")]}, ("final", "next_steps")),
            ("user", {"user_inputs": [(5, "response", "continue")]}, ("final", "user_input")),
        )
        for suffix, overrides, terms in cases:
            with self.subTest(case=suffix):
                result = self.run_renderer(self.make_args(
                    task_dir=f"final-{suffix}", slug=f"final-{suffix}",
                    checkpoint=5, denominator=5, **overrides,
                ))
                self.assert_failed(result)
                combined = (result.stdout + result.stderr).lower()
                for term in terms:
                    self.assertIn(term.lower(), combined)
                self.assertFalse((self.root / f"final-{suffix}").exists())

    def test_user_input_validation_errors(self):
        base_next = [(5, "Five.")]
        cases = (
            ("kind", {"next_steps": base_next, "user_inputs": [(5, "link", "the report")]}, ("kind",)),
            ("blank", {"next_steps": base_next, "user_inputs": [(5, "file", " ")]}, ("text", "blank")),
            ("duplicate", {"next_steps": base_next, "user_inputs": [(5, "file", "one"), (5, "file", "two")]}, ("duplicate",)),
            ("local", {"next_steps": base_next, "user_inputs": [(5, "file", "/" + "opt" + "/data/report.json")]}, ("machine-local",)),
            ("assoc", {"next_steps": base_next, "user_inputs": [(4, "response", "continue")]}, ("target_checkpoint",)),
        )
        for suffix, overrides, terms in cases:
            with self.subTest(case=suffix):
                result = self.run_renderer(self.make_args(
                    task_dir=f"user-{suffix}", slug=f"user-{suffix}",
                    checkpoint=4, denominator=5, **overrides,
                ))
                self.assert_failed(result)
                combined = (result.stdout + result.stderr).lower()
                for term in terms:
                    self.assertIn(term.lower(), combined)
                self.assertFalse((self.root / f"user-{suffix}").exists())

    def test_user_input_ordering_and_dom_readback(self):
        result = self.run_renderer(self.make_args(
            task_dir="user-order", slug="user-order", checkpoint=1, denominator=5,
            next_steps=[(2, "The evidence review starts."), (3, "The report follows.")],
            user_inputs=[
                (3, "response", "continue"),
                (2, "prompt", "Review the attached file."),
                (3, "file", "the JSON review report"),
            ],
        ))
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        sidecar = json.loads(Path(payload["sidecar"]).read_text(encoding="utf-8"))
        readback = json.loads(Path(payload["readback"]).read_text(encoding="utf-8"))
        expected = [
            (2, "prompt", "Review the attached file."),
            (3, "file", "the JSON review report"),
            (3, "response", "continue"),
        ]
        self.assertEqual(
            [
                (item["target_checkpoint"], item["kind"], item["text"])
                for item in sidecar["user_inputs"]
            ],
            expected,
        )
        html_text = Path(payload["html"]).read_text(encoding="utf-8")
        parser = ListParser()
        parser.feed(html_text)
        self.assertEqual(parser.labels.count("Next steps"), 1)
        self.assertEqual(parser.labels.count("What I need from you"), 1)
        self.assertEqual(len(parser.items["Next steps"]), 2)
        self.assertEqual(len(parser.items["What I need from you"]), 3)
        for (target, kind, text), item_text in zip(
            expected, parser.items["What I need from you"]
        ):
            self.assertIn(str(target), item_text)
            self.assertIn(text, item_text)
            self.assertIn(kind, item_text)
        self.assertEqual(
            parser.items["Next steps"],
            [
                "Checkpoint 2 The evidence review starts.",
                "Checkpoint 3 The report follows.",
            ],
        )
        self.assertTrue(readback["checks"]["user_input_dom_matches_sidecar"])
        self.assertTrue(readback["checks"]["next_steps_dom_matches_sidecar"])
        self.assertTrue(readback["checks"]["headings_once_with_aria_labels"])
        self.assertTrue(readback["checks"]["empty_states_match"])
        self.assertEqual(sidecar["evidence_sha256"], sha256_file(self.evidence))

    def test_ste_cli_boundaries_and_no_html(self):
        accepted = self.run_renderer(self.make_args(
            task_dir="bound-ok", slug="bound-ok", checkpoint=4, denominator=5,
            next_steps=[(5, "Five.")],
            completed=" ".join(["word"] * 25),
            user_inputs=[(5, "response", " ".join(["word"] * 20))],
        ))
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        accepted_six = self.run_renderer(self.make_args(
            task_dir="six-ok", slug="six-ok", checkpoint=4, denominator=5,
            next_steps=[(5, "Five.")], completed=" ".join(["One."] * 6),
        ))
        self.assertEqual(accepted_six.returncode, 0, accepted_six.stderr)
        rejections = (
            ("desc-26", {"completed": " ".join(["word"] * 26)}, ("6.3", "Completed")),
            ("proc-21", {"user_inputs": [(5, "response", " ".join(["word"] * 21))]}, ("5.1", "user_input")),
            ("seven", {"completed": " ".join(["One."] * 7)}, ("6.6", "Completed")),
            ("semicolon", {"completed": "Completed work; verified work."}, ("8.1", "Completed")),
            ("contraction", {"verified": "Don't skip the readback."}, ("4.2", "Verified")),
            ("em-dash", {"blockers": "None \u2014 clear."}, ("em dash", "Blockers")),
        )
        for suffix, overrides, terms in rejections:
            with self.subTest(case=suffix):
                overrides = dict(overrides)
                overrides.setdefault("checkpoint", 4)
                overrides.setdefault("denominator", 5)
                overrides.setdefault("next_steps", [(5, "Five.")])
                result = self.run_renderer(self.make_args(
                    task_dir=f"ste-{suffix}", slug=f"ste-{suffix}", **overrides,
                ))
                self.assert_failed(result)
                combined = (result.stdout + result.stderr).lower()
                for term in terms:
                    self.assertIn(term.lower(), combined)
                self.assertFalse((self.root / f"ste-{suffix}").exists())

    def test_ste_profile_and_checks_in_sidecar(self):
        result = self.run_renderer(self.make_args(
            task_dir="ste-profile", slug="ste-profile", checkpoint=4, denominator=5,
            next_steps=[(5, "The final report follows.")],
            user_inputs=[(5, "file", "the JSON review report")],
        ))
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        sidecar = json.loads(Path(payload["sidecar"]).read_text(encoding="utf-8"))
        profile = sidecar["ste_profile"]
        self.assertEqual(profile["profile_id"], "ASD-STE100-ISSUE9-LOCAL-V1")
        self.assertEqual(
            profile["source_url"],
            "https://www.asd-ste100.org/assets/files/ASD-STE100_ISSUE9.pdf",
        )
        self.assertEqual(
            profile["source_sha256"],
            "d1f4ea9e7cd6e46b47aa9057209f99e78c0e9cfc4e27a5b07895b05c1a166431",
        )
        self.assertEqual(profile["dictionary_status"], "not_assessed")
        self.assertEqual(profile["certification_status"], "not_claimed")
        self.assertEqual(profile["manual_review_status"], "required")
        checks = sidecar["ste_checks"]
        self.assertEqual(
            set(checks),
            {
                "Task title", "Completed", "Verified", "Blockers",
                "Estimate", "next_steps", "user_input",
            },
        )
        self.assertEqual(checks["Task title"]["mode"], "descriptive")
        self.assertEqual(checks["Task title"]["sentence_word_counts"], [2])
        self.assertEqual(checks["Completed"]["mode"], "descriptive")
        self.assertEqual(checks["user_input"]["mode"], "procedural")
        self.assertEqual(checks["user_input"]["sentence_word_counts"], [4])
        self.assertEqual(checks["next_steps"]["sentence_word_counts"], [4])
        generated = checks["user_input"]["generated_requests"]
        self.assertEqual(
            [item["instruction"] for item in generated],
            ["Checkpoint 5 needs a file. Provide the JSON review report."],
        )
        self.assertEqual(generated[0]["target_checkpoint"], 5)
        self.assertEqual(generated[0]["kind"], "file")
        self.assertEqual(generated[0]["violations"], [])
        for value in checks.values():
            self.assertEqual(value["violations"], [])
        rendered = (
            Path(payload["html"]).read_text(encoding="utf-8") + json.dumps(sidecar)
        ).lower()
        for phrase in (
            "ste " + "compliant",
            "ste " + "certified",
            "asd " + "approved",
            "dictionary " + "compliant",
        ):
            self.assertNotIn(phrase, rendered)

    def test_legitimate_ste_prose_categories_accepted(self):
        result = self.run_renderer(self.make_args(
            task_dir="prose-ok", slug="prose-ok", checkpoint=4, denominator=5,
            next_steps=[(5, 'The "Next steps" review uses 10 kg and well-known terms.')],
            completed="Parentheses (two words) stay valid and U.S. docs use A2 identifiers.",
            verified="The notes mention url( and javascript: and <button> as prose.",
        ))
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        sidecar = json.loads(Path(payload["sidecar"]).read_text(encoding="utf-8"))
        self.assertEqual(sidecar["ste_checks"]["Completed"]["violations"], [])
        self.assertEqual(sidecar["ste_checks"]["next_steps"]["violations"], [])
        html_text = Path(payload["html"]).read_text(encoding="utf-8")
        self.assertIn("url(", html_text)
        self.assertIn("javascript:", html_text)
        self.assertIn("&lt;button&gt;", html_text)

    def test_visible_label_rule_violation_rejected(self):
        copied = self.copy_skill("copied-label-skill")
        template = copied / "templates" / "summary.html"
        text = template.read_text(encoding="utf-8")
        self.assertIn('<div class="label">Blockers</div>', text)
        template.write_text(
            text.replace(
                '<div class="label">Blockers</div>',
                '<div class="label">Blockers;</div>',
            ),
            encoding="utf-8",
        )
        result = self.run_renderer(script=copied / "scripts" / "render_checkpoint.py")
        self.assert_failed(result)
        combined = (result.stdout + result.stderr).lower()
        self.assertIn("8.1", combined)
        self.assertIn("visible label", combined)
        self.assertFalse((self.root / "task").exists())


    def test_b2_ste_counting_direct_and_rule_check(self):
        name = "Michael " + "Davies"
        fixtures = {
            "3.5 cm": 1,
            "U.S.": 1,
            "'" + name + "'": 1,
            "\u2018" + name + "\u2019": 1,
            '"' + name + '"': 1,
            "10 minutes": 1,
            "2 hours": 1,
            "3 days": 1,
            "45 degrees": 1,
        }
        for text, expected in fixtures.items():
            with self.subTest(text=text):
                self.assertEqual(render_checkpoint.ste_word_count(text), expected)
                checked = render_checkpoint.validate_ste_fields(
                    {"Probe": ("descriptive", [text])}
                )["Probe"]["sentence_word_counts"]
                self.assertEqual(checked, [expected])

    def test_b2_ste_contractions_wont_lets_and_possessive(self):
        for text in (
            "You won't do this.",
            "Let's start.",
            "We won\u2019t stop.",
            "Let\u2019s check.",
        ):
            with self.subTest(text=text):
                violations = render_checkpoint.ste_rule_check(
                    text, "procedural", field="Probe"
                )
                self.assertIn("4.2", {item["rule"] for item in violations})
        self.assertEqual(
            render_checkpoint.ste_rule_check("Michael's plan is ready.", "descriptive"),
            [],
        )

    def test_b2_user_instruction_text_and_generated_checks(self):
        result = self.run_renderer(self.make_args(
            task_dir="b2-instr", slug="b2-instr", checkpoint=1, denominator=5,
            next_steps=[(2, "The evidence review starts."), (3, "The report follows.")],
            user_inputs=[
                (2, "prompt", "Review the attached file."),
                (3, "file", "the JSON review report"),
                (3, "response", "continue"),
            ],
        ))
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        sidecar = json.loads(Path(payload["sidecar"]).read_text(encoding="utf-8"))
        readback = json.loads(Path(payload["readback"]).read_text(encoding="utf-8"))
        expected = [
            "Checkpoint 2 needs a prompt. Paste this prompt: Review the attached file.",
            "Checkpoint 3 needs a file. Provide the JSON review report.",
            'Checkpoint 3 needs a response. Reply with "continue".',
        ]
        html_text = Path(payload["html"]).read_text(encoding="utf-8")
        parser = ListParser()
        parser.feed(html_text)
        self.assertEqual(parser.items["What I need from you"], expected)
        self.assertEqual(
            [item["instruction"] for item in sidecar["user_inputs"]], expected
        )
        self.assertEqual(
            [
                (item["target_checkpoint"], item["kind"], item["text"])
                for item in sidecar["user_inputs"]
            ],
            [
                (2, "prompt", "Review the attached file."),
                (3, "file", "the JSON review report"),
                (3, "response", "continue"),
            ],
        )
        self.assertIn("Task title", sidecar["ste_checks"])
        self.assertTrue(all(readback["checks"].values()))
        generated = sidecar["ste_checks"]["user_input"]["generated_requests"]
        self.assertEqual([item["instruction"] for item in generated], expected)
        self.assertEqual(
            [item["target_checkpoint"] for item in generated], [2, 3, 3]
        )
        self.assertEqual(
            [item["kind"] for item in generated], ["prompt", "file", "response"]
        )
        for item in generated:
            self.assertEqual(item["violations"], [])
            self.assertTrue(item["sentence_word_counts"])
            self.assertEqual(
                render_checkpoint.ste_rule_check(
                    item["instruction"], "procedural", field="user_input"
                ),
                [],
            )
        quoted = self.run_renderer(self.make_args(
            task_dir="b2-quoted", slug="b2-quoted", checkpoint=4, denominator=5,
            next_steps=[(5, "The final report follows.")],
            user_inputs=[(5, "response", 'say "yes"')],
        ))
        self.assertEqual(quoted.returncode, 0, quoted.stderr)
        quoted_payload = json.loads(quoted.stdout)
        quoted_sidecar = json.loads(
            Path(quoted_payload["sidecar"]).read_text(encoding="utf-8")
        )
        instruction = quoted_sidecar["user_inputs"][0]["instruction"]
        self.assertEqual(
            instruction,
            'Checkpoint 5 needs a response. Reply with "say \\"yes\\"".',
        )
        quoted_parser = ListParser()
        quoted_parser.feed(
            Path(quoted_payload["html"]).read_text(encoding="utf-8")
        )
        self.assertEqual(quoted_parser.items["What I need from you"], [instruction])

    def test_b2_limits_task_title_and_generated_request_no_html(self):
        title = self.run_renderer(self.make_args(
            task_dir="b2-title", slug="b2-title", checkpoint=4, denominator=5,
            next_steps=[(5, "The final report follows.")],
            task_title=" ".join(["word"] * 26),
        ))
        self.assert_failed(title)
        combined = (title.stdout + title.stderr).lower()
        self.assertIn("6.3", combined)
        self.assertIn("task title", combined)
        self.assertFalse((self.root / "b2-title").exists())
        limit = self.run_renderer(self.make_args(
            task_dir="b2-limit", slug="b2-limit", checkpoint=4, denominator=5,
            next_steps=[(5, "The final report follows.")],
            user_inputs=[(5, "file", " ".join(["word"] * 20))],
        ))
        self.assert_failed(limit)
        combined = (limit.stdout + limit.stderr).lower()
        self.assertIn("5.1", combined)
        self.assertIn("user_input", combined)
        self.assertFalse((self.root / "b2-limit").exists())

    def test_b2_generated_instructions_in_house_word_cap(self):
        user_text = "Confirm the page copy."
        instruction = (
            "Checkpoint 2 needs a prompt. Paste this prompt: Confirm the page copy."
        )
        others = [
            "Test task",
            "Checkpoint 1/5",
            "test",
            "Readback passed.",
            "Next.",
            "Work.",
            "None.",
            "Planning judgement: 20% complete.",
        ]
        base = len(WORD_PATTERN.findall(" ".join([*others, user_text])))
        remaining = 149 - base
        sentences = []
        while remaining > 0:
            size = min(25, remaining)
            sentences.append(" ".join(["word"] * size) + ".")
            remaining -= size
        completed = " ".join(sentences)
        without_instruction = " ".join([completed, *others, user_text])
        self.assertEqual(len(WORD_PATTERN.findall(without_instruction)), 149)
        self.assertGreaterEqual(
            len(WORD_PATTERN.findall(" ".join([without_instruction, instruction]))),
            150,
        )
        result = self.run_renderer(self.make_args(
            task_dir="b2-cap", slug="b2-cap", checkpoint=1, denominator=5,
            next_steps=[(2, "Next."), (3, "Work.")],
            completed=completed,
            user_inputs=[(2, "prompt", user_text)],
        ))
        self.assert_failed(result)
        self.assertIn("150 words", result.stdout + result.stderr)
        self.assertFalse((self.root / "b2-cap").exists())

    def test_b2_url_prose_and_local_paths(self):
        url = "https://www.asd-ste100.org/assets/files/ASD-STE100_ISSUE9.pdf"
        self.assertFalse(render_checkpoint.contains_machine_local_path(url))
        local = "/" + "opt" + "/data/report.json"
        for path in (
            local,
            "file://" + local,
            "C" + ":" + "\\Users\\owner\\report.json",
            "\\\\server\\share\\report.json",
            "~/notes/report.json",
        ):
            with self.subTest(path=path):
                self.assertTrue(render_checkpoint.contains_machine_local_path(path))
        result = self.run_renderer(self.make_args(
            task_dir="b2-url", slug="b2-url", checkpoint=4, denominator=5,
            next_steps=[(5, "The final report follows.")],
            completed=url,
        ))
        self.assertEqual(result.returncode, 0, result.stderr)
        html_text = Path(json.loads(result.stdout)["html"]).read_text(encoding="utf-8")
        self.assertIn(url, html_text)
        self.assertNotIn("<a ", html_text)
        self.assertNotIn("<a>", html_text)
        rejected = self.run_renderer(self.make_args(
            task_dir="b2-path", slug="b2-path", checkpoint=4, denominator=5,
            next_steps=[(5, "The final report follows.")],
            completed=local,
        ))
        self.assert_failed(rejected)
        self.assertFalse((self.root / "b2-path").exists())

    def test_b2_ste_reference_topics(self):
        reference = (SKILL_ROOT / "references" / "ste.md").read_text(encoding="utf-8")
        lowered = reference.lower()
        rule_45 = [
            line.lower()
            for line in reference.splitlines()
            if "rule 4.5" in line.lower()
        ]
        self.assertTrue(
            any("article" in line or "demonstrative" in line for line in rule_45)
        )
        for topic in (
            "gr-1", "gr-2", "gr-3", "gr-4", "gr-5", "gr-6", "gr-7", "gr-8",
            "the conjunction that", "the preposition with", "pronouns",
            "the pronoun this", "false friends", "latin", "inclusive", "possessive",
        ):
            self.assertIn(topic, lowered)


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)

    def tearDown(self):
        self.temporary.cleanup()

    def copy_skill(self):
        destination = self.base / "repo" / "skills" / "productivity" / "checkpoints"
        shutil.copytree(
            SKILL_ROOT,
            destination,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        return destination

    def write_fixture_manifest(self, repository):
        from verify_manifest import iter_package_files

        files = {}
        for relative in iter_package_files(repository):
            data = (repository / relative).read_bytes()
            files[relative] = {
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        manifest = {
            "manifest_version": 1,
            "file_count": len(files),
            "files": files,
        }
        (repository / "MANIFEST.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def make_repo(self):
        skill = self.copy_skill()
        repository = skill.parents[2]
        self.assertEqual(repository.name, "repo")
        (repository / "LICENSE").write_bytes((skill / "references" / "license.md").read_bytes())
        (repository / "README.md").write_text(
            "# Checkpoints\n\n## Install\n\n## Verify\n\n"
            "## Safety boundaries\n\n## Licence\n",
            encoding="utf-8",
        )
        (repository / "VERIFICATION.md").write_text(
            SYNTHETIC_STATIC_VERIFICATION, encoding="utf-8"
        )
        self.write_fixture_manifest(repository)
        return repository, skill

    def make_repo_with_documents(self):
        shutil.rmtree(self.base / "repo", ignore_errors=True)
        repository, skill = self.make_repo()
        (repository / "README.md").write_text(
            "# Checkpoints\n\n## Install\n\nPOSIX and Windows notes.\n\n"
            "## Verify\n\nRun the validator.\n\n"
            "## Safety boundaries\n\nRead only.\n\n## Licence\n\nMIT.\n",
            encoding="utf-8",
        )
        (repository / "VERIFICATION.md").write_text(
            SYNTHETIC_STATIC_VERIFICATION, encoding="utf-8"
        )
        self.write_fixture_manifest(repository)
        return repository, skill

    def check(self, report, name):
        return next(item for item in report["checks"] if item["name"] == name)

    def test_valid_skill_and_repository(self):
        repository, skill = self.make_repo()
        report = validate_package.validate(skill, repository)
        failures = [item for item in report["checks"] if not item["passed"]]
        self.assertTrue(report["passed"], failures)

    def test_missing_required_section_rejected(self):
        skill = self.copy_skill()
        path = skill / "SKILL.md"
        path.write_text(path.read_text(encoding="utf-8").replace("## Verification", "## Checks"), encoding="utf-8")
        report = validate_package.validate(skill)
        self.assertFalse(report["passed"])
        self.assertFalse(self.check(report, "section:## Verification")["passed"])

    def test_unbalanced_fences_rejected(self):
        skill = self.copy_skill()
        path = skill / "references" / "install.md"
        path.write_text(path.read_text(encoding="utf-8") + "\n```bash\n", encoding="utf-8")
        report = validate_package.validate(skill)
        self.assertFalse(self.check(report, "balanced_fences:references/install.md")["passed"])

    def test_machine_local_path_rejected(self):
        skill = self.copy_skill()
        path = skill / "references" / "install.md"
        path.write_text(path.read_text(encoding="utf-8") + "\n" + "/opt" + "/data/private\n", encoding="utf-8")
        report = validate_package.validate(skill)
        self.assertFalse(self.check(report, "no_machine_local_or_lane_tokens")["passed"])

    def test_credit_outside_approved_files_rejected(self):
        skill = self.copy_skill()
        path = skill / "references" / "install.md"
        credit = "Michael " + "Davies"
        path.write_text(path.read_text(encoding="utf-8") + "\n" + credit + "\n", encoding="utf-8")
        report = validate_package.validate(skill)
        self.assertFalse(self.check(report, "credit_limited_to_approved_files")["passed"])

    def test_private_key_marker_rejected(self):
        skill = self.copy_skill()
        path = skill / "references" / "install.md"
        marker = "-----BEGIN " + "PRIVATE KEY-----"
        path.write_text(path.read_text(encoding="utf-8") + "\n" + marker + "\n", encoding="utf-8")
        report = validate_package.validate(skill)
        self.assertFalse(self.check(report, "no_private_key_material")["passed"])

    def test_em_dash_source_rejected(self):
        skill = self.copy_skill()
        path = skill / "references" / "install.md"
        path.write_text(path.read_text(encoding="utf-8") + "\n\u2014\n", encoding="utf-8")
        report = validate_package.validate(skill)
        self.assertFalse(self.check(report, "no_em_dash_in_package_source")["passed"])

    def test_licence_drift_rejected(self):
        repository, skill = self.make_repo()
        (repository / "LICENSE").write_text("MIT\n", encoding="utf-8")
        report = validate_package.validate(skill, repository)
        self.assertFalse(self.check(report, "repo_licence_matches_skill")["passed"])

    def test_windows_install_section_enforced(self):
        repository, skill = self.make_repo_with_documents()
        report = validate_package.validate(skill, repository)
        names = {item["name"] for item in report["checks"]}
        self.assertIn("install_windows_section", names)
        self.assertTrue(self.check(report, "install_windows_section")["passed"])
        self.assertTrue(self.check(report, "platforms")["passed"])
        path = skill / "references" / "install.md"
        path.write_text(
            path.read_text(encoding="utf-8").replace("## Windows PowerShell", "## Other shell"),
            encoding="utf-8",
        )
        report = validate_package.validate(skill, repository)
        self.assertFalse(self.check(report, "install_windows_section")["passed"])

    def test_template_css_fallbacks_enforced(self):
        repository, skill = self.make_repo_with_documents()
        report = validate_package.validate(skill, repository)
        names = {item["name"] for item in report["checks"]}
        self.assertIn("template_css_fallbacks", names)
        self.assertTrue(self.check(report, "template_css_fallbacks")["passed"])
        template = skill / "templates" / "summary.html"
        template.write_text(
            template.read_text(encoding="utf-8").replace(
                "var(--foreground, #1f2328)", "var(--foreground)"
            ),
            encoding="utf-8",
        )
        report = validate_package.validate(skill, repository)
        self.assertFalse(self.check(report, "template_css_fallbacks")["passed"])

    def test_component_limits_documented_enforced(self):
        repository, skill = self.make_repo_with_documents()
        report = validate_package.validate(skill, repository)
        names = {item["name"] for item in report["checks"]}
        self.assertIn("component_limits_documented", names)
        self.assertTrue(self.check(report, "component_limits_documented")["passed"])
        path = skill / "SKILL.md"
        path.write_text(
            path.read_text(encoding="utf-8").replace("LPT9", "LPTn"),
            encoding="utf-8",
        )
        report = validate_package.validate(skill, repository)
        self.assertFalse(self.check(report, "component_limits_documented")["passed"])

    def test_template_onclick_rejected_by_validator(self):
        repository, skill = self.make_repo_with_documents()
        template = skill / "templates" / "summary.html"
        template.write_text(
            template.read_text(encoding="utf-8").replace(
                "</main>", '<div onclick="go()"></div></main>'
            ),
            encoding="utf-8",
        )
        report = validate_package.validate(skill, repository)
        item = self.check(report, "template_static_only")
        self.assertFalse(item["passed"])
        self.assertIn("onclick", item["detail"])

    def test_template_meta_refresh_and_srcset_rejected_by_validator(self):
        for payload, token in (
            ('<meta http-equiv="refresh" content="0; url=/next">', "meta-refresh"),
            ('<source srcset="/next.png">', "srcset"),
        ):
            with self.subTest(token=token):
                repository, skill = self.make_repo_with_documents()
                template = skill / "templates" / "summary.html"
                template.write_text(
                    template.read_text(encoding="utf-8").replace(
                        "</head>", payload + "</head>"
                    ),
                    encoding="utf-8",
                )
                report = validate_package.validate(skill, repository)
                item = self.check(report, "template_static_only")
                self.assertFalse(item["passed"])
                self.assertIn(token, item["detail"])

    def test_missing_root_documents_rejected(self):
        for name, check_name in (
            ("README.md", "root_doc_exists:README.md"),
            ("VERIFICATION.md", "root_doc_exists:VERIFICATION.md"),
            ("MANIFEST.json", "root_doc_exists:MANIFEST.json"),
        ):
            with self.subTest(name=name):
                repository, skill = self.make_repo_with_documents()
                (repository / name).unlink()
                report = validate_package.validate(skill, repository)
                self.assertFalse(report["passed"])
                names = {item["name"] for item in report["checks"]}
                self.assertIn(check_name, names)
                self.assertFalse(self.check(report, check_name)["passed"])

    def test_unreadable_root_documents_rejected(self):
        for name in ("README.md", "VERIFICATION.md", "MANIFEST.json"):
            with self.subTest(name=name):
                repository, skill = self.make_repo_with_documents()
                document = repository / name
                document.chmod(0)
                try:
                    report = validate_package.validate(skill, repository)
                finally:
                    document.chmod(0o644)
                self.assertFalse(report["passed"])
                item = self.check(report, f"root_doc_read:{name}")
                self.assertFalse(item["passed"])

    def test_root_documents_hygiene(self):
        repository, skill = self.make_repo_with_documents()
        report = validate_package.validate(skill, repository)
        self.assertTrue(report["passed"], [c for c in report["checks"] if not c["passed"]])
        cases = (
            ("README.md", "\n" + "/opt" + "/data/private\n", "root_doc_local_tokens:README.md"),
            ("VERIFICATION.md", "\n\u2014\n", "root_doc_no_em_dash:VERIFICATION.md"),
            ("VERIFICATION.md", "\n-----BEGIN " + "PRIVATE KEY-----\n", "root_doc_private_material:VERIFICATION.md"),
            ("VERIFICATION.md", "\n```bash\n", "root_doc_fences:VERIFICATION.md"),
            ("MANIFEST.json", "\u2014\n", "root_doc_no_em_dash:MANIFEST.json"),
            ("MANIFEST.json", "{\n", "root_doc_json:MANIFEST.json"),
            ("MANIFEST.json", "/opt" + "/data\n", "root_doc_local_tokens:MANIFEST.json"),
        )
        for index, (name, addition, check_name) in enumerate(cases):
            with self.subTest(name=name, check=check_name):
                repository, skill = self.make_repo_with_documents()
                document = repository / name
                if name == "MANIFEST.json" and check_name != "root_doc_json:MANIFEST.json":
                    document.write_text(
                        json.dumps(
                            {"manifest_version": 1, "files": {"note": addition}},
                            ensure_ascii=False,
                        ),
                        encoding="utf-8",
                    )
                else:
                    document.write_text(
                        document.read_text(encoding="utf-8") + addition,
                        encoding="utf-8",
                    )
                report = validate_package.validate(skill, repository)
                names = {item["name"] for item in report["checks"]}
                self.assertIn(check_name, names)
                self.assertFalse(self.check(report, check_name)["passed"])


    def test_required_ste_reference_enforced(self):
        repository, skill = self.make_repo_with_documents()
        report = validate_package.validate(skill, repository)
        names = {item["name"] for item in report["checks"]}
        self.assertIn("file:references/ste.md", names)
        self.assertTrue(self.check(report, "file:references/ste.md")["passed"])
        self.assertTrue(self.check(report, "ste_reference_profile")["passed"])
        (skill / "references" / "ste.md").unlink()
        report = validate_package.validate(skill, repository)
        self.assertFalse(report["passed"])
        self.assertFalse(self.check(report, "file:references/ste.md")["passed"])

    def test_eval_schema_and_deferred_comparative(self):
        repository, skill = self.make_repo_with_documents()
        report = validate_package.validate(skill, repository)
        self.assertTrue(self.check(report, "eval_schema")["passed"])
        self.assertTrue(self.check(report, "eval_comparative_deferred")["passed"])
        path = skill / "evals" / "evals.json"
        evals = json.loads(path.read_text(encoding="utf-8"))
        evals["comparative_model_evals"]["status"] = "complete"
        path.write_text(json.dumps(evals, indent=2) + "\n", encoding="utf-8")
        report = validate_package.validate(skill, repository)
        self.assertFalse(self.check(report, "eval_comparative_deferred")["passed"])

    def test_compliance_claim_phrase_rejected(self):
        repository, skill = self.make_repo_with_documents()
        report = validate_package.validate(skill, repository)
        names = {item["name"] for item in report["checks"]}
        self.assertIn("no_compliance_claims", names)
        self.assertTrue(self.check(report, "no_compliance_claims")["passed"])
        path = skill / "references" / "install.md"
        phrase = "STE " + "compliant"
        path.write_text(
            path.read_text(encoding="utf-8") + "\n" + phrase + "\n",
            encoding="utf-8",
        )
        report = validate_package.validate(skill, repository)
        self.assertFalse(self.check(report, "no_compliance_claims")["passed"])
        repository, skill = self.make_repo_with_documents()
        readme = repository / "README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8") + "\n" + phrase + "\n",
            encoding="utf-8",
        )
        report = validate_package.validate(skill, repository)
        self.assertFalse(self.check(report, "root_doc_no_compliance_claims:README.md")["passed"])

    def test_b2_ste_reference_topics_enforced(self):
        repository, skill = self.make_repo_with_documents()
        report = validate_package.validate(skill, repository)
        names = {item["name"] for item in report["checks"]}
        self.assertIn("ste_reference_topics", names)
        self.assertTrue(self.check(report, "ste_reference_topics")["passed"])
        path = skill / "references" / "ste.md"
        path.write_text(
            path.read_text(encoding="utf-8").replace("GR-8", "GR-9"),
            encoding="utf-8",
        )
        report = validate_package.validate(skill, repository)
        self.assertFalse(self.check(report, "ste_reference_topics")["passed"])

    def test_template_stage_sections_and_placeholders(self):
        repository, skill = self.make_repo_with_documents()
        report = validate_package.validate(skill, repository)
        names = {item["name"] for item in report["checks"]}
        self.assertIn("template_stage_sections", names)
        self.assertTrue(self.check(report, "template_stage_sections")["passed"])
        self.assertTrue(self.check(report, "template_placeholders")["passed"])
        template = skill / "templates" / "summary.html"
        template.write_text(
            template.read_text(encoding="utf-8").replace(
                '<div class="label">Next steps</div>',
                '<div class="label">Next step</div>',
            ),
            encoding="utf-8",
        )
        report = validate_package.validate(skill, repository)
        self.assertFalse(self.check(report, "template_stage_sections")["passed"])

    @unittest.skipUnless(
        (SKILL_ROOT.parents[2] / "VERIFICATION.md").is_file(),
        "repository guide is not installed with the skill folder",
    )
    def test_b3_repository_guide_has_no_anticipatory_results(self):
        document = SKILL_ROOT.parents[2] / "VERIFICATION.md"
        text = document.read_text(encoding="utf-8")
        self.assertNotIn("## Local results", text)
        self.assertNotIn("Output SHA-256", text)
        self.assertIn("## Evidence index", text)
        self.assertIn("No test result is recorded in this document.", text)
        row = next(
            (line for line in text.splitlines() if line.startswith("| Technical checks |")),
            "",
        )
        self.assertTrue(row, "Technical checks row is missing")
        self.assertNotIn("passed", row.lower())
        self.assertIn("Recorded externally", row)
        for pointer in (
            "evidence/round-b5-run-summary.json",
            "evidence/final-evidence-index-b5.json",
            "evidence/round-b5/local-summary-1.json",
            "evidence/round-b5/final-checks-1.json",
        ):
            self.assertIn(pointer, text)

    def test_b3_static_guide_validator_synthetic_fixture(self):
        repository, skill = self.make_repo_with_documents()
        name = "root_doc_verification_static:VERIFICATION.md"
        report = validate_package.validate(skill, repository)
        names = {item["name"] for item in report["checks"]}
        self.assertIn(name, names)
        self.assertTrue(self.check(report, name)["passed"])
        document = repository / "VERIFICATION.md"
        static_text = document.read_text(encoding="utf-8")
        document.write_text(
            static_text
            + "\n## Local results\n\n| Check | Exit |\n| --- | --- |\n| Tests | 0 |\n",
            encoding="utf-8",
        )
        report = validate_package.validate(skill, repository)
        item = self.check(report, name)
        self.assertFalse(item["passed"])
        self.assertIn("dynamic Local results section", item["detail"])
        document.write_text(
            static_text.replace("Recorded externally", "Passed"), encoding="utf-8"
        )
        report = validate_package.validate(skill, repository)
        item = self.check(report, name)
        self.assertFalse(item["passed"])
        self.assertIn("Technical checks row claims a result", item["detail"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
