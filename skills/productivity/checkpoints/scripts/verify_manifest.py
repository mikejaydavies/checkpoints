#!/usr/bin/env python3
"""Verify or update the repository file manifest."""

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

EXCLUDED_DIRECTORIES = {".git", "__pycache__", "build", "dist"}
EXCLUDED_SUFFIXES = (".pyc",)
MANIFEST_NAME = "MANIFEST.json"


class ManifestError(Exception):
    """Raised when the manifest cannot be loaded or written."""


def default_repo_root():
    return Path(__file__).resolve().parents[4]


def iter_package_files(repo_root):
    root = Path(repo_root).resolve()
    paths = []
    for directory, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            name for name in dirnames if name not in EXCLUDED_DIRECTORIES
        )
        for filename in sorted(filenames):
            if filename.endswith(EXCLUDED_SUFFIXES):
                continue
            path = Path(directory) / filename
            relative = path.relative_to(root).as_posix()
            if relative == MANIFEST_NAME:
                continue
            if path.is_file():
                paths.append(relative)
    return sorted(paths)


def load_manifest(repo_root):
    manifest_path = Path(repo_root).resolve() / MANIFEST_NAME
    if not manifest_path.is_file():
        raise ManifestError(f"missing manifest: {MANIFEST_NAME}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ManifestError(f"malformed manifest: {error}") from error
    if not isinstance(manifest, dict):
        raise ManifestError("malformed manifest: top-level value is not an object")
    if not isinstance(manifest.get("files"), dict):
        raise ManifestError("malformed manifest: files is not an object")
    return manifest


def verify_repository(repo_root):
    root = Path(repo_root).resolve()
    try:
        manifest = load_manifest(root)
    except ManifestError as error:
        return [str(error)]

    listed = manifest["files"]
    actual = set(iter_package_files(root))
    listed_names = set(listed)
    problems = []

    for relative in sorted(listed_names - actual):
        problems.append(f"missing file: {relative}")
    for relative in sorted(actual - listed_names):
        problems.append(f"unexpected file: {relative}")

    for relative in sorted(actual & listed_names):
        entry = listed[relative]
        if not isinstance(entry, dict):
            problems.append(f"malformed manifest entry: {relative}")
            continue
        try:
            data = (root / relative).read_bytes()
        except OSError as error:
            problems.append(f"unreadable file: {relative}: {error}")
            continue
        actual_size = len(data)
        actual_hash = hashlib.sha256(data).hexdigest()
        expected_size = entry.get("bytes")
        expected_hash = entry.get("sha256")
        if expected_size != actual_size:
            problems.append(
                f"size mismatch: {relative} "
                f"(manifest {expected_size}, actual {actual_size})"
            )
        if expected_hash != actual_hash:
            problems.append(
                f"sha256 mismatch: {relative} "
                f"(manifest {expected_hash}, actual {actual_hash})"
            )

    expected_count = manifest.get("file_count")
    if expected_count != len(listed):
        problems.append(
            f"file_count mismatch: manifest {expected_count}, "
            f"entries {len(listed)}"
        )
    return problems


def update_manifest(repo_root):
    root = Path(repo_root).resolve()
    manifest_path = root / MANIFEST_NAME
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ManifestError(f"malformed manifest: {error}") from error
        if not isinstance(manifest, dict):
            raise ManifestError("malformed manifest: top-level value is not an object")
    else:
        manifest = {}

    files = {}
    for relative in iter_package_files(root):
        data = (root / relative).read_bytes()
        files[relative] = {
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }

    manifest["generated_at"] = datetime.now(timezone.utc).isoformat()
    manifest["file_count"] = len(files)
    manifest["files"] = files
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return len(files)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=default_repo_root())
    parser.add_argument("--update", action="store_true")
    args = parser.parse_args(argv)
    root = args.repo_root.resolve()

    if args.update:
        try:
            count = update_manifest(root)
        except (ManifestError, OSError) as error:
            print(f"MANIFEST FAIL: {error}")
            return 1
        print(f"MANIFEST UPDATED files={count}")
        return 0

    problems = verify_repository(root)
    if problems:
        for problem in problems:
            print(f"MANIFEST FAIL: {problem}")
        return 1
    print(f"MANIFEST PASS files={len(iter_package_files(root))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
