#!/usr/bin/env python3
"""Tests for repository manifest verification."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SOURCE_ROOT = Path(__file__).resolve().parents[4]
SCRIPTS = Path("skills/productivity/checkpoints/scripts")
VERIFY_SCRIPT = SCRIPTS / "verify_manifest.py"
VALIDATE_SCRIPT = SCRIPTS / "validate_package.py"


class VerifyManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name) / "repo"
        shutil.copytree(
            SOURCE_ROOT,
            self.root,
            ignore=shutil.ignore_patterns(
                ".git", "__pycache__", "*.pyc", "build", "dist"
            ),
        )
        self.manifest_path = self.root / "MANIFEST.json"

    def run_script(self, relative_script, *args):
        environment = dict(os.environ)
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            [sys.executable, str(self.root / relative_script), *map(str, args)],
            cwd=str(self.root),
            env=environment,
            text=True,
            capture_output=True,
            check=False,
        )

    def run_verify(self, *args):
        return self.run_script(VERIFY_SCRIPT, *args)

    def load_manifest(self):
        return json.loads(self.manifest_path.read_text(encoding="utf-8"))

    def write_manifest(self, manifest):
        self.manifest_path.write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )

    def test_clean_repo_passes(self):
        result = self.run_verify("--repo-root", self.root)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.strip(), "MANIFEST PASS files=27")

    def test_one_byte_change_names_path(self):
        target = self.root / "README.md"
        data = bytearray(target.read_bytes())
        data[0] = ord("Y") if data[0] != ord("Y") else ord("X")
        target.write_bytes(data)
        result = self.run_verify("--repo-root", self.root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("MANIFEST FAIL", result.stdout)
        self.assertIn("README.md", result.stdout)

    def test_missing_file_fails(self):
        (self.root / "LICENSE").unlink()
        result = self.run_verify("--repo-root", self.root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("MANIFEST FAIL", result.stdout)
        self.assertIn("LICENSE", result.stdout)
        self.assertIn("missing", result.stdout.lower())

    def test_unexpected_file_fails(self):
        extra = self.root / "unexpected-extra.txt"
        extra.write_text("extra\n", encoding="utf-8")
        result = self.run_verify("--repo-root", self.root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("MANIFEST FAIL", result.stdout)
        self.assertIn("unexpected-extra.txt", result.stdout)
        self.assertIn("unexpected", result.stdout.lower())

    def test_wrong_size_fails(self):
        manifest = self.load_manifest()
        manifest["files"]["LICENSE"]["bytes"] += 1
        self.write_manifest(manifest)
        result = self.run_verify("--repo-root", self.root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("MANIFEST FAIL", result.stdout)
        self.assertIn("LICENSE", result.stdout)
        self.assertIn("size", result.stdout.lower())

    def test_missing_manifest_fails(self):
        self.manifest_path.unlink()
        result = self.run_verify("--repo-root", self.root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("MANIFEST FAIL", result.stdout)
        self.assertIn("manifest", result.stdout.lower())

    def test_update_repairs_stale_manifest(self):
        manifest = self.load_manifest()
        manifest["custom_metadata"] = {"keep": True}
        self.write_manifest(manifest)
        extra = self.root / "added.txt"
        extra.write_text("new file\n", encoding="utf-8")
        (self.root / "LICENSE").write_bytes(b"changed")
        before = self.run_verify("--repo-root", self.root)
        self.assertEqual(before.returncode, 1)
        update = self.run_verify("--repo-root", self.root, "--update")
        self.assertEqual(update.returncode, 0, update.stdout + update.stderr)
        self.assertIn("MANIFEST UPDATED files=28", update.stdout)
        after = self.run_verify("--repo-root", self.root)
        self.assertEqual(after.returncode, 0, after.stdout + after.stderr)
        self.assertIn("MANIFEST PASS files=28", after.stdout)
        repaired = self.load_manifest()
        self.assertEqual(repaired["file_count"], 28)
        self.assertIn("added.txt", repaired["files"])
        self.assertEqual(repaired["custom_metadata"], {"keep": True})

    def test_validate_package_reports_drift(self):
        clean = self.run_script(VALIDATE_SCRIPT, "--repo-root", self.root)
        self.assertEqual(clean.returncode, 0, clean.stdout + clean.stderr)
        clean_report = json.loads(clean.stdout)
        clean_check = next(
            check for check in clean_report["checks"]
            if check["name"] == "manifest_hashes"
        )
        self.assertTrue(clean_check["passed"])
        (self.root / "README.md").write_text("drifted\n", encoding="utf-8")
        drift = self.run_script(VALIDATE_SCRIPT, "--repo-root", self.root)
        self.assertNotEqual(drift.returncode, 0)
        drift_report = json.loads(drift.stdout)
        drift_check = next(
            check for check in drift_report["checks"]
            if check["name"] == "manifest_hashes"
        )
        self.assertFalse(drift_check["passed"])
        self.assertIn("README.md", drift_check["detail"])


if __name__ == "__main__":
    unittest.main()
