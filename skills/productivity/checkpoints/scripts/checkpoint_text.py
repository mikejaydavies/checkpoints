#!/usr/bin/env python3
"""Write a plain-text checkpoint and one Markdown evidence record."""

import argparse
import hashlib
import html
import json
import os
import re
import unicodedata
from fractions import Fraction
from pathlib import Path

SKILL_VERSION = "0.3.1"
ALLOWED_EVIDENCE = ("static", "synthetic", "mechanism", "real")
SAFE_COMPONENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
MAX_WORDS = 150
WORD_PATTERN = re.compile(r"\b[\w\u2019'-]+\b")
WINDOWS_RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{index}" for index in range(1, 10)}
    | {f"LPT{index}" for index in range(1, 10)}
)
EVIDENCE_ERROR = "Evidence path must be a readable regular file inside the approved output root"
NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
DIRECTORY_FLAG = getattr(os, "O_DIRECTORY", 0)
SUPPORTS_NO_FOLLOW = (
    os.open in os.supports_dir_fd
    and os.mkdir in os.supports_dir_fd
    and bool(NOFOLLOW)
    and bool(DIRECTORY_FLAG)
)
EM_DASH = "\u2014"
USER_INPUT_KINDS = ("prompt", "file", "response")
URL_SPAN_PATTERN = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
MACHINE_LOCAL_PATTERNS = (
    re.compile(
        r"(?<![\w])/(?:opt|home|Users|tmp|var|etc|usr|data|mnt|media|srv|"
        r"root|private|Volumes|Applications|workspace)(?:/|\b)"
    ),
    re.compile(r"(?<![\w])/(?:[\w.-]+/)+[\w.-]+"),
    re.compile(r"(?<![\w])~[/\\]"),
    re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]"),
    re.compile(r"\\\\[A-Za-z0-9_.-]+\\"),
)


def sha256_bytes(content):
    return hashlib.sha256(content).hexdigest()


def escape_output_text(value):
    text = str(value).replace("\\", "\\\\")
    text = html.escape(text, quote=False)
    return text.replace("[", "\\[").replace("]", "\\]").replace("`", "\\`")


def validate_component(value, label):
    if not isinstance(value, str) or not SAFE_COMPONENT.fullmatch(value):
        raise ValueError(
            f"{label} must be 1 to 64 letters, numbers, underscores or hyphens and start with a letter or number"
        )
    if value.upper() in WINDOWS_RESERVED_NAMES:
        raise ValueError(f"{label} is a reserved Windows device name: {value.upper()}")


def validate_text(value, label, max_chars=2000):
    if not value.strip():
        raise ValueError(f"{label} must not be blank")
    if len(value) > max_chars:
        raise ValueError(f"{label} exceeds {max_chars} characters")
    if any(unicodedata.category(char) in {"Cc", "Cf"} for char in value):
        raise ValueError(f"{label} contains control or formatting characters")
    if "{{" in value or "}}" in value:
        raise ValueError(f"{label} contains a placeholder marker")
    if EM_DASH in value:
        raise ValueError(f"{label} contains an em dash (U+2014), which house style rejects")


def contains_machine_local_path(text):
    scrubbed = URL_SPAN_PATTERN.sub(" ", text)
    return any(pattern.search(scrubbed) for pattern in MACHINE_LOCAL_PATTERNS)


def count_words(text):
    return len(WORD_PATTERN.findall(text))


def checkpoint_percentage(checkpoint, denominator):
    if not 1 <= denominator <= 100:
        raise ValueError("Denominator must be between 1 and 100")
    if not 1 <= checkpoint <= denominator:
        raise ValueError("Checkpoint is outside the declared denominator")
    percent = int(Fraction(checkpoint * 100, denominator) + Fraction(1, 2))
    if not 0 <= percent <= 100:
        raise ValueError("Invalid percentage")
    if checkpoint < denominator and percent == 100:
        raise ValueError("Only the final checkpoint may report 100 percent")
    return percent


def resolve_task_dir(output_root, task_dir):
    validate_component(task_dir, "Task directory")
    validate_text(output_root, "Output root", 4096)
    root = Path(output_root).expanduser()
    try:
        if not root.is_dir():
            raise ValueError("Output root must be an existing directory")
        root = root.resolve(strict=True)
    except OSError as error:
        raise ValueError("Output root must be an existing directory") from error
    candidate = root / task_dir
    if candidate.is_symlink():
        raise ValueError("Task directory must not be a symbolic link")
    resolved = candidate.resolve(strict=False)
    if not resolved.is_relative_to(root) or resolved == root:
        raise ValueError("Task directory escapes the output root")
    return root, resolved


def resolve_confined_file(root, path_text):
    validate_text(path_text, "Evidence path", 4096)
    raw = Path(path_text).expanduser()
    candidate = raw if raw.is_absolute() else root / raw
    try:
        if candidate.is_symlink():
            raise ValueError(EVIDENCE_ERROR)
        resolved = candidate.resolve(strict=False)
        if not resolved.is_relative_to(root) or resolved == root:
            raise ValueError(EVIDENCE_ERROR)
        if resolved.is_symlink() or not resolved.is_file():
            raise ValueError(EVIDENCE_ERROR)
        content = resolved.read_bytes()
    except (OSError, RuntimeError):
        raise ValueError(EVIDENCE_ERROR) from None
    return resolved, sha256_bytes(content)


def parse_target(raw_target, label, checkpoint, denominator):
    try:
        target = int(str(raw_target))
    except (TypeError, ValueError):
        raise ValueError(f"{label} target_checkpoint must be an integer: {raw_target}") from None
    if target <= checkpoint or target > denominator:
        raise ValueError(
            f"{label} target_checkpoint {target} must be after {checkpoint} and within {denominator}"
        )
    return target


def build_user_instruction(target, kind, text):
    if kind == "prompt":
        return f"Checkpoint {target} needs a prompt. Paste this prompt: {text}"
    if kind == "file":
        body = text.rstrip()
        while body.endswith(".."):
            body = body[:-1]
        if not body.endswith("."):
            body += "."
        return f"Checkpoint {target} needs a file. Provide {body}"
    if kind == "response":
        return f"Checkpoint {target} needs a response. Reply with {json.dumps(text, ensure_ascii=False)}."
    raise ValueError(f"user_input kind must be prompt, file or response: {kind}")


def validate_entries(args):
    next_steps = []
    seen_targets = set()
    for raw_target, summary in args.next_steps or []:
        target = parse_target(raw_target, "next_steps", args.checkpoint, args.denominator)
        if target in seen_targets:
            raise ValueError(f"duplicate next_steps target_checkpoint: {target}")
        seen_targets.add(target)
        label = f"next_steps summary for checkpoint {target}"
        validate_text(summary, label)
        if contains_machine_local_path(summary):
            raise ValueError(f"{label} must not contain an absolute machine-local path")
        next_steps.append({"target_checkpoint": target, "summary": summary})
    user_inputs = []
    seen_pairs = set()
    for raw_target, kind, text in args.user_inputs or []:
        target = parse_target(raw_target, "user_input", args.checkpoint, args.denominator)
        if kind not in USER_INPUT_KINDS:
            raise ValueError(f"user_input kind must be prompt, file or response: {kind}")
        pair = (target, kind)
        if pair in seen_pairs:
            raise ValueError(f"duplicate user_input target_checkpoint and kind: checkpoint {target} kind {kind}")
        seen_pairs.add(pair)
        label = f"user_input {kind} text"
        validate_text(text, label)
        if contains_machine_local_path(text):
            raise ValueError(f"{label} must not contain an absolute machine-local path")
        instruction = build_user_instruction(target, kind, text)
        validate_text(instruction, "generated user instruction")
        user_inputs.append({
            "target_checkpoint": target,
            "kind": kind,
            "text": text,
            "instruction": instruction,
        })
    if args.checkpoint == args.denominator and (next_steps or user_inputs):
        raise ValueError("final checkpoint requires empty next_steps and user_input arrays")
    return next_steps, user_inputs


def open_root_directory(root):
    if SUPPORTS_NO_FOLLOW:
        return os.open(str(root), os.O_RDONLY | DIRECTORY_FLAG | NOFOLLOW)
    return os.open(str(root), os.O_RDONLY)


def create_task_directory(root_fd, root_path, name):
    if SUPPORTS_NO_FOLLOW:
        try:
            os.mkdir(name, 0o755, dir_fd=root_fd)
        except FileExistsError:
            pass
        try:
            return os.open(name, os.O_RDONLY | DIRECTORY_FLAG | NOFOLLOW, dir_fd=root_fd)
        except OSError as error:
            raise ValueError("Task directory must be a real directory inside the output root") from error
    target = root_path / name
    target.mkdir(exist_ok=True)
    if target.is_symlink() or not target.is_dir():
        raise ValueError("Task directory must be a real directory inside the output root")
    return None


def write_new_file(directory_fd, directory_path, name, content):
    if SUPPORTS_NO_FOLLOW:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | NOFOLLOW
        try:
            descriptor = os.open(name, flags, 0o644, dir_fd=directory_fd)
        except FileExistsError as error:
            raise FileExistsError(f"Checkpoint already exists: {name}") from error
        except OSError as error:
            raise ValueError("Could not create checkpoint safely") from error
    else:
        target = directory_path / name
        if target.is_symlink():
            raise ValueError("Could not create checkpoint safely")
        try:
            descriptor = os.open(str(target), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError as error:
            raise FileExistsError(f"Checkpoint already exists: {name}") from error
        except OSError as error:
            raise ValueError("Could not create checkpoint safely") from error
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)


def build_report(args, percent, next_steps, user_inputs):
    safe = escape_output_text
    lines = [
        f"Checkpoint {args.checkpoint}/{args.denominator}: {safe(args.task_title)}",
        f"Completed: {safe(args.completed)}",
        f"Verified: {safe(args.verified)}",
    ]
    if next_steps:
        lines.append("Next steps:")
        lines.extend(
            f"- Checkpoint {entry['target_checkpoint']}: {safe(entry['summary'])}"
            for entry in next_steps
        )
    elif args.checkpoint == args.denominator:
        lines.append("Next steps: No further stages.")
    else:
        lines.append("Next steps: No further stages declared.")
    if user_inputs:
        lines.append("What I need from you:")
        lines.extend(f"- {safe(entry['instruction'])}" for entry in user_inputs)
    elif args.checkpoint == args.denominator:
        lines.append("What I need from you: No input is needed.")
    else:
        lines.append("What I need from you: No input is needed for the next stages.")
    lines.extend([
        f"Blockers: {safe(args.blockers)}",
        f"Estimate: {safe(args.estimate)}",
        f"Progress: {percent}% complete.",
    ])
    return "\n".join(lines)


def build_markdown(args, report, evidence_hash):
    return (
        f"# Checkpoint {args.checkpoint}/{args.denominator}: {escape_output_text(args.task_title)}\n\n"
        f"- Lane: {escape_output_text(args.lane)}\n"
        f"- Skill version: {SKILL_VERSION}\n"
        f"- Evidence class: {args.evidence_class}\n"
        f"- Evidence SHA-256: {evidence_hash}\n"
        "- Delivery status: emitted_unverified\n\n"
        f"{report}\n"
    )


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--task-dir", required=True)
    parser.add_argument("--task-title", required=True)
    parser.add_argument("--lane", required=True)
    parser.add_argument("--slug", required=True)
    parser.add_argument("--checkpoint", required=True, type=int)
    parser.add_argument("--denominator", required=True, type=int)
    parser.add_argument("--completed", required=True)
    parser.add_argument("--verified", required=True)
    parser.add_argument("--next-step", action="append", nargs=2, metavar=("TARGET", "SUMMARY"), dest="next_steps", default=None)
    parser.add_argument("--user-input", action="append", nargs=3, metavar=("TARGET", "KIND", "TEXT"), dest="user_inputs", default=None)
    parser.add_argument("--blockers", required=True)
    parser.add_argument("--estimate", required=True)
    parser.add_argument("--evidence-path", required=True)
    parser.add_argument("--evidence-class", required=True, choices=ALLOWED_EVIDENCE)
    parser.add_argument("--human-blocker", action="store_true")
    return parser.parse_args()


def main():
    args = parse_args()
    if args.human_blocker:
        print(f"Use the clarify card first: {args.blockers}", file=os.sys.stderr)
        return 2
    validate_component(args.lane, "Lane")
    validate_component(args.slug, "Slug")
    for label, value in (
        ("Task title", args.task_title),
        ("Completed", args.completed),
        ("Verified", args.verified),
        ("Blockers", args.blockers),
        ("Estimate", args.estimate),
    ):
        validate_text(value, label)
        if contains_machine_local_path(value):
            raise ValueError(f"{label} must not contain an absolute machine-local path")
    percent = checkpoint_percentage(args.checkpoint, args.denominator)
    next_steps, user_inputs = validate_entries(args)
    report = build_report(args, percent, next_steps, user_inputs)
    if count_words(report) >= MAX_WORDS:
        raise ValueError("Summary is not below 150 words")
    root, task_dir = resolve_task_dir(args.output_root, args.task_dir)
    evidence, evidence_hash = resolve_confined_file(root, args.evidence_path)
    stem = f"{args.lane}-{args.slug}-cp{args.checkpoint}-of-{args.denominator}-{percent}"
    record_path = task_dir / f"{stem}.md"
    if record_path.exists() or record_path.is_symlink():
        raise FileExistsError(f"Checkpoint already exists: {record_path.name}")
    record = build_markdown(args, report, evidence_hash)
    root_fd = open_root_directory(root)
    try:
        task_fd = create_task_directory(root_fd, root, args.task_dir)
        try:
            write_new_file(task_fd, task_dir, record_path.name, record)
        finally:
            if task_fd is not None:
                os.close(task_fd)
    finally:
        os.close(root_fd)
    readback = record_path.read_text(encoding="utf-8")
    record_hash = sha256_bytes(readback.encode("utf-8"))
    try:
        final_evidence, final_hash = resolve_confined_file(root, args.evidence_path)
        evidence_stable = final_evidence == evidence and final_hash == evidence_hash
    except ValueError:
        evidence_stable = False
    if readback != record or not evidence_stable or sha256_bytes(record_path.read_bytes()) != record_hash:
        raise RuntimeError("Markdown readback did not match the written record")
    print(report)
    print(f"Evidence record: {args.task_dir}/{record_path.name}")
    print(f"Evidence SHA-256: {record_hash}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
