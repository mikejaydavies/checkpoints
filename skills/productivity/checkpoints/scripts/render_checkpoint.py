#!/usr/bin/env python3
"""Render one static milestone checkpoint and verify the written files."""

import argparse
import hashlib
import html
import json
import os
import re
import unicodedata
from datetime import datetime, timezone
from fractions import Fraction
from html.parser import HTMLParser
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = SKILL_ROOT / "templates" / "summary.html"
SKILL_VERSION = "0.3.1"
STE_OPT_IN = True
ALLOWED_EVIDENCE = ("static", "synthetic", "mechanism", "real", "acceptance")
ALLOWED_DELIVERY = ("emitted_unverified", "visibility_confirmed")
SAFE_COMPONENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
MAX_WORDS = 150
WORD_PATTERN = re.compile(r"\b[\w\u2019'-]+\b")
WINDOWS_RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{index}" for index in range(1, 10)}
    | {f"LPT{index}" for index in range(1, 10)}
)
FORBIDDEN_TAGS = frozenset({
    "button", "script", "iframe", "object", "embed", "form", "input",
    "video", "audio", "svg", "math", "base", "link", "img", "a", "source",
})
FORBIDDEN_ATTRIBUTE_TOKENS = frozenset({"srcset", "imagesrcset"})
FORBIDDEN_ATTRIBUTES = frozenset({"data-hermes-send", "formaction", "action"})
FORBIDDEN_URL_SCHEMES = ("javascript:", "vbscript:", "data:")
FORBIDDEN_CSS_TOKENS = ("javascript:", "@import", "url(", "expression(")
EVIDENCE_ERROR = (
    "Evidence path must be a readable regular file inside the approved output root"
)
NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
DIRECTORY_FLAG = getattr(os, "O_DIRECTORY", 0)
SUPPORTS_NO_FOLLOW = (
    os.open in os.supports_dir_fd
    and os.mkdir in os.supports_dir_fd
    and bool(NOFOLLOW)
    and bool(DIRECTORY_FLAG)
)

STE_PROFILE_ID = "ASD-STE100-ISSUE9-LOCAL-V1"
STE_SOURCE_URL = "https://www.asd-ste100.org/assets/files/ASD-STE100_ISSUE9.pdf"
STE_SOURCE_SHA256 = "d1f4ea9e7cd6e46b47aa9057209f99e78c0e9cfc4e27a5b07895b05c1a166431"
STE_MAX_DESCRIPTIVE_WORDS = 25
STE_MAX_PROCEDURAL_WORDS = 20
STE_MAX_PARAGRAPH_SENTENCES = 6
EM_DASH = "\u2014"
USER_INPUT_KINDS = ("prompt", "file", "response")
KIND_ORDER = {kind: index for index, kind in enumerate(USER_INPUT_KINDS)}
SAFE_MARKUP_KEYS = frozenset({"NEXT_STEPS_HTML", "USER_INPUT_HTML"})
NUMBER_UNIT_PATTERN = re.compile(
    r"\d+(?:[.,]\d+)?\s*"
    r"(?:minutes?|mins?|hours?|hrs?|days?|degrees?|deg|\u00b0|"
    r"kg|mg|\u00b5g|cm|mm|km|ms|min|mL|ml|GB|MB|kB|[gmshL%])"
    r"(?![A-Za-z0-9])"
)
WORD_CHARACTERS = frozenset("_.,'\u2019-/")
QUOTE_PAIRS = {
    '"': '"',
    "\u201c": "\u201d",
    "'": "'",
    "\u2018": "\u2019",
}
CONTRACTION_PATTERN = re.compile(
    r"\b(?:"
    r"(?:don|doesn|didn|isn|aren|wasn|weren|hasn|haven|hadn|couldn|shouldn|"
    r"wouldn|mustn|needn|can|ain|won)'t|"
    r"(?:i|you|we|they|he|she|it|that|there|who|what|here|let)'s|"
    r"(?:i|you|we|they|he|she|it|who|that|there)'re|"
    r"(?:i|you|we|they|who|that|there)'ve|"
    r"(?:i|you|we|they|he|she|it|who|that|there)'ll|"
    r"(?:i|you|we|they|he|she|it|who|that|there)'d|"
    r"(?:i|we|you)'m"
    r")\b",
    re.IGNORECASE,
)
URL_SPAN_PATTERN = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
ABBREVIATION_PATTERN = re.compile(r"\b(?:[A-Za-z]\.){2,}")
SHORT_ABBREVIATION_PATTERN = re.compile(
    r"\b(?:Dr|Mr|Mrs|Ms|No|Fig|vs|etc|approx|Prof|St)\."
)
DECIMAL_PATTERN = re.compile(r"\b\d+\.\d+\b")
INITIAL_PATTERN = re.compile(r"\b[A-Z]\.(?=\s)")
SENTENCE_END_PATTERN = re.compile(r"[.!?:]+(?:[\"')\]\u201d\u2019])*(?=\s|$)")
LABEL_PATTERN = re.compile(r'<div class="label">([^<]*)</div>')
STRONG_LABEL_PATTERN = re.compile(r"<strong>([^<]*)</strong>")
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


class _ActiveContentParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tokens = []
        self.in_style = False

    def handle_starttag(self, tag, attrs):
        self._inspect(tag, attrs)
        if tag.lower() == "style":
            self.in_style = True

    def handle_startendtag(self, tag, attrs):
        self._inspect(tag, attrs)

    def handle_endtag(self, tag):
        if tag.lower() == "style":
            self.in_style = False

    def handle_data(self, data):
        if self.in_style:
            self._inspect_css(data)

    def _inspect(self, tag, attrs):
        lowered = tag.lower()
        if lowered in FORBIDDEN_TAGS:
            self.tokens.append(f"<{lowered}>")
        for raw_name, raw_value in attrs:
            name = (raw_name or "").lower()
            value = raw_value or ""
            if name in FORBIDDEN_ATTRIBUTES:
                self.tokens.append(name)
            if name in FORBIDDEN_ATTRIBUTE_TOKENS:
                self.tokens.append(name)
            if name == "http-equiv" and value.strip().lower() == "refresh":
                self.tokens.append("meta-refresh")
            if name.startswith("on"):
                self.tokens.append(name)
            if name == "style":
                self._inspect_css(value)
            if name in {"href", "src", "xlink:href"}:
                stripped = value.strip().lower()
                for scheme in FORBIDDEN_URL_SCHEMES:
                    if stripped.startswith(scheme):
                        self.tokens.append(scheme)

    def _inspect_css(self, value):
        lowered = value.lower()
        for token in FORBIDDEN_CSS_TOKENS:
            if token in lowered:
                self.tokens.append(token)


class _SectionListParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.section = None
        self.in_item = False
        self.current_item = []
        self.current_label = []
        self.in_label = False
        self.items = {"Next steps": [], "What I need from you": []}
        self.labels = []
        self.section_labels = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "section":
            self.section = attributes.get("aria-label")
            self.section_labels.append(self.section)
        elif tag == "li" and self.section in self.items:
            self.in_item = True
            self.current_item = []
        elif tag == "div" and "label" in attributes.get("class", "").split():
            self.in_label = True
            self.current_label = []

    def handle_endtag(self, tag):
        if tag == "li" and self.in_item:
            text = " ".join("".join(self.current_item).split())
            self.items[self.section].append(text)
            self.in_item = False
        elif tag == "div" and self.in_label:
            self.labels.append(" ".join("".join(self.current_label).split()))
            self.in_label = False
        elif tag == "section":
            self.section = None

    def handle_data(self, data):
        if self.in_item:
            self.current_item.append(data)
        if self.in_label:
            self.current_label.append(data)


def find_active_content(markup_text):
    parser = _ActiveContentParser()
    parser.feed(markup_text)
    parser.close()
    return sorted(set(parser.tokens))


def sha256_bytes(content):
    return hashlib.sha256(content).hexdigest()


def sha256(path):
    return sha256_bytes(path.read_bytes())


def _mask_abbreviations(text):
    text = ABBREVIATION_PATTERN.sub(
        lambda match: match.group(0).replace(".", "\u2024"), text
    )
    text = SHORT_ABBREVIATION_PATTERN.sub(
        lambda match: match.group(0).replace(".", "\u2024"), text
    )
    text = DECIMAL_PATTERN.sub(
        lambda match: match.group(0).replace(".", "\u2024"), text
    )
    text = INITIAL_PATTERN.sub(
        lambda match: match.group(0).replace(".", "\u2024"), text
    )
    return text


def _ste_sentence_texts(text):
    masked = _mask_abbreviations(text)
    sentences = []
    start = 0
    for match in SENTENCE_END_PATTERN.finditer(masked):
        segment = text[start:match.end()].strip()
        if re.search(r"[A-Za-z0-9]", segment):
            sentences.append(segment)
        start = match.end()
    segment = text[start:].strip()
    if re.search(r"[A-Za-z0-9]", segment):
        sentences.append(segment)
    return sentences


def ste_word_count(text):
    """Count words with the local STE Issue 9 word-count rules 8.4 to 8.7."""
    count = 0
    index = 0
    length = len(text)
    while index < length:
        character = text[index]
        if character.isspace():
            index += 1
            continue
        if character in QUOTE_PAIRS:
            closing = QUOTE_PAIRS[character]
            end = text.find(closing, index + 1)
            if end == index + 1:
                index = end + 1
                continue
            if end > index + 1 and text[index + 1:end].strip():
                count += 1
                index = end + 1
                continue
            index += 1
            continue
        if character == "(":
            depth = 1
            end = index + 1
            while end < length and depth:
                if text[end] == "(":
                    depth += 1
                elif text[end] == ")":
                    depth -= 1
                end += 1
            if depth == 0:
                if text[index + 1:end - 1].strip():
                    count += 1
                index = end
                continue
            index += 1
            continue
        if character.isdigit():
            match = NUMBER_UNIT_PATTERN.match(text, index)
            if match:
                count += 1
                index = match.end()
                continue
        if character.isalnum() or character == "_":
            end = index + 1
            while end < length and (
                text[end].isalnum() or text[end] in WORD_CHARACTERS
            ):
                end += 1
            count += 1
            index = end
            continue
        index += 1
    return count


def ste_sentence_count(text):
    return len(_ste_sentence_texts(text))


def ste_rule_check(text, mode="descriptive", field="text"):
    if mode not in {"descriptive", "procedural"}:
        raise ValueError("STE mode must be descriptive or procedural")
    violations = []
    if EM_DASH in text:
        violations.append({
            "rule": "HOUSE-EM-DASH",
            "message": (
                f"{field} contains an em dash (U+2014), which house style rejects"
            ),
        })
    if ";" in text:
        violations.append({
            "rule": "8.1",
            "message": (
                f"{field} contains a semicolon, which rule 8.1 rejects in "
                "dynamic prose and visible labels"
            ),
        })
    normalised = text.replace("\u2019", "'")
    contraction = CONTRACTION_PATTERN.search(normalised)
    if contraction:
        violations.append({
            "rule": "4.2",
            "message": (
                f"{field} contains the contraction {contraction.group(0)!r}, "
                "which rule 4.2 rejects"
            ),
        })
    sentences = _ste_sentence_texts(text)
    limit = (
        STE_MAX_DESCRIPTIVE_WORDS
        if mode == "descriptive"
        else STE_MAX_PROCEDURAL_WORDS
    )
    for position, sentence in enumerate(sentences, start=1):
        words = ste_word_count(sentence)
        if words > limit:
            if mode == "descriptive":
                violations.append({
                    "rule": "4.1",
                    "message": (
                        f"{field} sentence {position} has {words} STE words, "
                        f"which exceeds the limit of {limit} under rules 4.1 "
                        "and 6.3"
                    ),
                })
                violations.append({
                    "rule": "6.3",
                    "message": (
                        f"{field} sentence {position} has {words} STE words, "
                        f"which exceeds the limit of {limit} under rule 6.3"
                    ),
                })
            else:
                violations.append({
                    "rule": "5.1",
                    "message": (
                        f"{field} sentence {position} has {words} STE words, "
                        f"which exceeds the limit of {limit} under rule 5.1"
                    ),
                })
    if mode == "descriptive" and len(sentences) > STE_MAX_PARAGRAPH_SENTENCES:
        violations.append({
            "rule": "6.6",
            "message": (
                f"{field} has {len(sentences)} sentences, which exceeds the "
                f"limit of {STE_MAX_PARAGRAPH_SENTENCES} under rule 6.6"
            ),
        })
    return violations


def contains_machine_local_path(text):
    scrubbed = URL_SPAN_PATTERN.sub(" ", text)
    return any(pattern.search(scrubbed) for pattern in MACHINE_LOCAL_PATTERNS)


def validate_component(value, label):
    if not isinstance(value, str) or not SAFE_COMPONENT.fullmatch(value):
        raise ValueError(
            f"{label} must be 1 to 64 letters, numbers, underscores or hyphens "
            "and start with a letter or number"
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


def validate_house_prose(texts):
    for label, text in texts:
        if EM_DASH in text:
            raise ValueError(
                f"{label} contains an em dash (U+2014), which house style rejects"
            )


def validate_house_labels(template_text):
    labels = LABEL_PATTERN.findall(template_text)
    labels.extend(STRONG_LABEL_PATTERN.findall(template_text))
    validate_house_prose(("visible label", label) for label in labels)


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


def resolve_confined_file(root, path_text, label="Evidence path", max_chars=4096):
    validate_text(path_text, label, max_chars)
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


def required_stage_targets(checkpoint, denominator):
    if checkpoint >= denominator:
        return []
    return list(range(checkpoint + 1, min(checkpoint + 2, denominator) + 1))


def _parse_target(raw_target, label):
    try:
        value = int(str(raw_target))
    except (TypeError, ValueError):
        raise ValueError(
            f"{label} target_checkpoint must be an integer: {raw_target}"
        ) from None
    return value


def validate_next_steps(raw_entries, checkpoint, denominator):
    entries = []
    for raw_target, summary in raw_entries:
        target = _parse_target(raw_target, "next_steps")
        entries.append({"target_checkpoint": target, "summary": summary})
    if checkpoint == denominator:
        if entries:
            raise ValueError(
                "final checkpoint requires an empty next_steps array"
            )
        return []
    if len(entries) > 2:
        raise ValueError(
            "next_steps target_checkpoint allows at most two entries"
        )
    targets = [entry["target_checkpoint"] for entry in entries]
    seen = set()
    for target in targets:
        if target in seen:
            raise ValueError(
                f"duplicate next_steps target_checkpoint: {target}"
            )
        seen.add(target)
        if target <= checkpoint:
            raise ValueError(
                f"next_steps target_checkpoint {target} must be a future "
                f"checkpoint after {checkpoint}"
            )
        if target > denominator:
            raise ValueError(
                f"next_steps target_checkpoint {target} is beyond the "
                f"declared denominator {denominator}"
            )
    required = required_stage_targets(checkpoint, denominator)
    missing = [target for target in required if target not in targets]
    if missing:
        raise ValueError(
            "next_steps target_checkpoint must include the next declared "
            "checkpoints: " + ", ".join(str(target) for target in missing)
        )
    extra = [target for target in targets if target not in required]
    if extra:
        raise ValueError(
            "next_steps target_checkpoint is not one of the next declared "
            "checkpoints: " + ", ".join(str(target) for target in extra)
        )
    if targets != required:
        raise ValueError(
            "next_steps target_checkpoint must follow ascending checkpoint "
            "order: " + ", ".join(str(target) for target in required)
        )
    for entry in entries:
        label = f"next_steps summary for checkpoint {entry['target_checkpoint']}"
        validate_text(entry["summary"], label)
        if contains_machine_local_path(entry["summary"]):
            raise ValueError(
                f"{label} must not contain an absolute machine-local path"
            )
    return entries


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
        return (
            f"Checkpoint {target} needs a response. Reply with "
            f"{json.dumps(text, ensure_ascii=False)}."
        )
    raise ValueError(
        "user_input kind must be prompt, file or response: " + str(kind)
    )


def validate_user_inputs(raw_entries, checkpoint, denominator, displayed_targets):
    entries = []
    for raw_target, kind, text in raw_entries:
        target = _parse_target(raw_target, "user_input")
        if kind not in USER_INPUT_KINDS:
            raise ValueError(
                "user_input kind must be prompt, file or response: " + str(kind)
            )
        label = f"user_input {kind} text"
        validate_text(text, label)
        if contains_machine_local_path(text):
            raise ValueError(
                f"{label} must not contain an absolute machine-local path"
            )
        entries.append({
            "target_checkpoint": target,
            "kind": kind,
            "text": text,
            "instruction": build_user_instruction(target, kind, text),
        })
    if checkpoint == denominator:
        if entries:
            raise ValueError(
                "final checkpoint requires an empty user_input array"
            )
        return []
    seen = set()
    for entry in entries:
        pair = (entry["target_checkpoint"], entry["kind"])
        if pair in seen:
            raise ValueError(
                "duplicate user_input target_checkpoint and kind: "
                f"checkpoint {pair[0]} kind {pair[1]}"
            )
        seen.add(pair)
        if entry["target_checkpoint"] not in displayed_targets:
            raise ValueError(
                "user_input target_checkpoint must name a displayed future "
                f"target, got {entry['target_checkpoint']}"
            )
    entries.sort(
        key=lambda entry: (
            entry["target_checkpoint"],
            KIND_ORDER[entry["kind"]],
        )
    )
    return entries


def validate_ste_fields(field_texts, user_inputs=None):
    checks = {}
    messages = []
    for field, (mode, texts) in field_texts.items():
        counts = []
        violations = []
        for text in texts:
            sentences = _ste_sentence_texts(text)
            counts.extend(ste_word_count(sentence) for sentence in sentences)
            violations.extend(ste_rule_check(text, mode, field=field))
        checks[field] = {
            "mode": mode,
            "sentence_word_counts": counts,
            "violations": violations,
        }
        messages.extend(item["message"] for item in violations)
    if user_inputs is not None:
        generated = []
        for entry in user_inputs:
            instruction = entry["instruction"]
            sentences = _ste_sentence_texts(instruction)
            counts = [ste_word_count(sentence) for sentence in sentences]
            violations = ste_rule_check(instruction, "procedural", field="user_input")
            generated.append({
                "instruction": instruction,
                "target_checkpoint": entry["target_checkpoint"],
                "kind": entry["kind"],
                "sentence_word_counts": counts,
                "violations": violations,
            })
            messages.extend(item["message"] for item in violations)
        target = checks.setdefault(
            "user_input",
            {"mode": "procedural", "sentence_word_counts": [], "violations": []},
        )
        target["generated_requests"] = generated
    if messages:
        raise ValueError("STE rule check failed: " + "; ".join(messages))
    return checks


def validate_visible_labels(template_text):
    labels = LABEL_PATTERN.findall(template_text)
    labels.extend(STRONG_LABEL_PATTERN.findall(template_text))
    for label in labels:
        violations = ste_rule_check(label, "descriptive", field="visible label")
        if violations:
            raise ValueError(
                "STE rule check failed: "
                + "; ".join(item["message"] for item in violations)
            )


def _render_list(items, kind=None):
    if not items:
        return None
    rows = []
    for target, body, item_kind in items:
        if item_kind is None:
            rows.append(
                '<li><span class="stage">Checkpoint '
                f"{html.escape(str(target), quote=True)}</span> "
                f'<span class="body">{html.escape(body, quote=True)}</span></li>'
            )
        else:
            rows.append(
                '<li><span class="stage">Checkpoint '
                f"{html.escape(str(target), quote=True)}</span> "
                f'<span class="kind">{html.escape(item_kind, quote=True)}</span> '
                f'<span class="body">{html.escape(body, quote=True)}</span></li>'
            )
    return '<ul class="list">' + "".join(rows) + "</ul>"


def _render_instruction_list(entries):
    if not entries:
        return None
    rows = [
        '<li><span class="body">'
        f'{html.escape(entry["instruction"], quote=True)}</span></li>'
        for entry in entries
    ]
    return '<ul class="list">' + "".join(rows) + "</ul>"


def render_template(fields):
    rendered = TEMPLATE.read_text(encoding="utf-8")
    for key, value in fields.items():
        text = str(value)
        replacement = (
            text if key in SAFE_MARKUP_KEYS else html.escape(text, quote=True)
        )
        rendered = rendered.replace("{{" + key + "}}", replacement)
    if "{{" in rendered or "}}" in rendered:
        raise ValueError("Unreplaced placeholder")
    active = find_active_content(rendered)
    if active:
        raise ValueError(
            "Summary card contains forbidden active content: " + ", ".join(active)
        )
    return rendered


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
            raise ValueError(f"Could not create {name} safely") from error
    else:
        target = directory_path / name
        if target.is_symlink():
            raise ValueError(f"Could not create {name} safely")
        try:
            descriptor = os.open(str(target), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError as error:
            raise FileExistsError(f"Checkpoint already exists: {name}") from error
        except OSError as error:
            raise ValueError(f"Could not create {name} safely") from error
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)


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
    parser.add_argument(
        "--next-step",
        action="append",
        nargs=2,
        metavar=("TARGET", "SUMMARY"),
        dest="next_steps",
        default=None,
    )
    parser.add_argument(
        "--user-input",
        action="append",
        nargs=3,
        metavar=("TARGET", "KIND", "TEXT"),
        dest="user_inputs",
        default=None,
    )
    parser.add_argument("--blockers", required=True)
    parser.add_argument("--estimate", required=True)
    parser.add_argument("--evidence-path", required=True)
    parser.add_argument("--evidence-class", required=True, choices=ALLOWED_EVIDENCE)
    parser.add_argument("--delivery-status", default="emitted_unverified", choices=ALLOWED_DELIVERY)
    parser.add_argument("--request-ste", action="store_true")
    return parser.parse_args()


def _expected_next_dom(entries):
    return [
        " ".join(f"Checkpoint {entry['target_checkpoint']} {entry['summary']}".split())
        for entry in entries
    ]


def _expected_user_dom(entries):
    return [
        " ".join(entry["instruction"].split()) for entry in entries
    ]


def main():
    args = parse_args()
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
            raise ValueError(
                f"{label} must not contain an absolute machine-local path"
            )

    percent = checkpoint_percentage(args.checkpoint, args.denominator)
    next_steps = validate_next_steps(
        args.next_steps or [], args.checkpoint, args.denominator
    )
    displayed_targets = [entry["target_checkpoint"] for entry in next_steps]
    user_inputs = validate_user_inputs(
        args.user_inputs or [],
        args.checkpoint,
        args.denominator,
        displayed_targets,
    )

    next_summary_text = " ".join(entry["summary"] for entry in next_steps)
    user_text = " ".join(entry["text"] for entry in user_inputs)
    instruction_text = " ".join(entry["instruction"] for entry in user_inputs)
    field_texts = {
        "Task title": ("descriptive", [args.task_title]),
        "Completed": ("descriptive", [args.completed]),
        "Verified": ("descriptive", [args.verified]),
        "Blockers": ("descriptive", [args.blockers]),
        "Estimate": ("descriptive", [args.estimate]),
        "next_steps": (
            "descriptive",
            [entry["summary"] for entry in next_steps],
        ),
        "user_input": (
            "procedural",
            [entry["text"] for entry in user_inputs],
        ),
    }
    if args.request_ste:
        ste_checks = validate_ste_fields(field_texts, user_inputs=user_inputs)
        validate_visible_labels(TEMPLATE.read_text(encoding="utf-8"))
    else:
        house_texts = [
            (field, text)
            for field, (_, texts) in field_texts.items()
            for text in texts
        ]
        house_texts.extend(
            ("generated user instruction", entry["instruction"])
            for entry in user_inputs
        )
        validate_house_prose(house_texts)
        validate_house_labels(TEMPLATE.read_text(encoding="utf-8"))
        ste_checks = {"status": "not_requested"}

    root, task_dir = resolve_task_dir(args.output_root, args.task_dir)
    evidence, evidence_hash = resolve_confined_file(root, args.evidence_path)
    if args.evidence_class == "acceptance" and args.delivery_status != "visibility_confirmed":
        raise ValueError("Acceptance evidence requires visibility_confirmed delivery status")

    generated_at = datetime.now(timezone.utc).isoformat()
    next_rows = [
        (entry["target_checkpoint"], entry["summary"], None)
        for entry in next_steps
    ]
    next_steps_html = _render_list(next_rows) or (
        '<p class="empty">No further stages.</p>'
    )
    if user_inputs:
        user_input_html = _render_instruction_list(user_inputs)
    elif args.checkpoint == args.denominator:
        user_input_html = '<p class="empty">No input is needed.</p>'
    else:
        user_input_html = '<p class="empty">No input is needed for the next stages.</p>'
    fields = {
        "TASK_TITLE": args.task_title,
        "CHECKPOINT_LABEL": f"Checkpoint {args.checkpoint}/{args.denominator}",
        "LANE": args.lane,
        "PERCENT": str(percent),
        "ARIA_VALUE_TEXT": (
            f"Checkpoint {args.checkpoint} of {args.denominator}, "
            f"{percent} percent complete"
        ),
        "COMPLETED": args.completed,
        "VERIFIED": args.verified,
        "NEXT_STEPS_HTML": next_steps_html,
        "USER_INPUT_HTML": user_input_html,
        "BLOCKERS": args.blockers,
        "ESTIMATE": args.estimate,
        "GENERATED_AT": generated_at,
        "EVIDENCE_CLASS": args.evidence_class,
    }
    prose = " ".join(
        str(fields[key])
        for key in (
            "TASK_TITLE", "CHECKPOINT_LABEL", "LANE", "COMPLETED",
            "VERIFIED", "BLOCKERS", "ESTIMATE",
        )
    )
    prose = " ".join((prose, next_summary_text, user_text, instruction_text)).strip()
    if count_words(prose) >= MAX_WORDS:
        raise ValueError("Summary is not below 150 words")

    rendered = render_template(fields)
    evidence, evidence_hash = resolve_confined_file(root, args.evidence_path)
    stem = (
        f"{args.lane}-{args.slug}-cp{args.checkpoint}-of-{args.denominator}-{percent}"
    )
    html_path = task_dir / f"{stem}.html"
    sidecar_path = task_dir / f"{stem}.json"
    readback_path = task_dir / f"{stem}-readback.json"
    if any(path.exists() or path.is_symlink() for path in (html_path, sidecar_path, readback_path)):
        raise FileExistsError(f"Checkpoint already exists: {stem}")

    ste_profile = (
        {
            "profile_id": STE_PROFILE_ID,
            "source_url": STE_SOURCE_URL,
            "source_sha256": STE_SOURCE_SHA256,
            "dictionary_status": "not_assessed",
            "certification_status": "not_claimed",
            "manual_review_status": "required",
        }
        if args.request_ste
        else {"status": "not_requested"}
    )
    root_fd = open_root_directory(root)
    try:
        task_fd = create_task_directory(root_fd, root, args.task_dir)
        try:
            write_new_file(task_fd, task_dir, html_path.name, rendered)
            artefact_hash = sha256(html_path)
            sidecar = {
                "skill_version": SKILL_VERSION,
                "lane": args.lane,
                "task": args.task_title,
                "checkpoint_numerator": args.checkpoint,
                "checkpoint_denominator": args.denominator,
                "percentage": percent,
                "evidence_class": args.evidence_class,
                "evidence_sha256": evidence_hash,
                "artefact_sha256": artefact_hash,
                "renderer_sha256": sha256(Path(__file__).resolve()),
                "template_sha256": sha256(TEMPLATE),
                "timestamp": generated_at,
                "delivery_status": args.delivery_status,
                "estimate": args.estimate,
                "next_steps": next_steps,
                "user_inputs": user_inputs,
                "ste_profile": ste_profile,
                "ste_checks": ste_checks,
                "evidence_path": str(evidence),
                "output_root": str(root),
                "html_file": str(html_path),
            }
            sidecar_text = json.dumps(sidecar, indent=2, ensure_ascii=False) + "\n"
            write_new_file(task_fd, task_dir, sidecar_path.name, sidecar_text)
            sidecar_hash = sha256(sidecar_path)

            html_readback = html_path.read_text(encoding="utf-8")
            sidecar_readback = json.loads(sidecar_path.read_text(encoding="utf-8"))
            active_readback = find_active_content(html_readback)
            dom = _SectionListParser()
            dom.feed(html_readback)
            dom.close()
            headings_ok = (
                dom.labels.count("Next steps") == 1
                and dom.labels.count("What I need from you") == 1
                and dom.section_labels.count("Next steps") == 1
                and dom.section_labels.count("What I need from you") == 1
            )
            next_dom_ok = dom.items["Next steps"] == _expected_next_dom(
                sidecar_readback["next_steps"]
            )
            user_dom_ok = dom.items["What I need from you"] == _expected_user_dom(
                sidecar_readback["user_inputs"]
            )
            if sidecar_readback["next_steps"]:
                empty_states_ok = True
            else:
                empty_states_ok = "No further stages." in html_readback
            if sidecar_readback["user_inputs"]:
                empty_states_ok = empty_states_ok and len(
                    dom.items["What I need from you"]
                ) == len(sidecar_readback["user_inputs"])
            elif args.checkpoint == args.denominator:
                empty_states_ok = empty_states_ok and "No input is needed." in html_readback
            else:
                empty_states_ok = empty_states_ok and (
                    "No input is needed for the next stages." in html_readback
                )
            if args.request_ste:
                ste_profile_valid = (
                    sidecar_readback["ste_profile"] == ste_profile
                    and ste_profile["dictionary_status"] == "not_assessed"
                    and ste_profile["certification_status"] == "not_claimed"
                    and ste_profile["manual_review_status"] == "required"
                )
                ste_checks_present = (
                    set(sidecar_readback["ste_checks"]) == {
                        "Task title", "Completed", "Verified", "Blockers",
                        "Estimate", "next_steps", "user_input",
                    }
                    and all(
                        value["violations"] == []
                        for value in sidecar_readback["ste_checks"].values()
                    )
                    and "generated_requests" in sidecar_readback["ste_checks"]["user_input"]
                    and all(
                        item.get("violations") == []
                        for item in sidecar_readback["ste_checks"]["user_input"]["generated_requests"]
                    )
                )
            else:
                ste_profile_valid = sidecar_readback["ste_profile"] == {"status": "not_requested"}
                ste_checks_present = sidecar_readback["ste_checks"] == {"status": "not_requested"}
            checks = {
                "placeholder_free": "{{" not in html_readback and "}}" not in html_readback,
                "hash_match": sha256_bytes(html_readback.encode("utf-8")) == sidecar_readback["artefact_sha256"],
                "evidence_hash_match": sidecar_readback["evidence_sha256"] == evidence_hash,
                "percentage_match": (
                    sidecar_readback["percentage"] == percent
                    and f"{percent}% complete" in html_readback
                    and f'aria-valuenow="{percent}"' in html_readback
                    and f"width:{percent}%" in html_readback
                ),
                "checkpoint_match": (
                    sidecar_readback["checkpoint_numerator"] == args.checkpoint
                    and sidecar_readback["checkpoint_denominator"] == args.denominator
                ),
                "delivery_status_match": sidecar_readback["delivery_status"] == args.delivery_status,
                "renderer_hash_match": sidecar_readback["renderer_sha256"] == sha256(Path(__file__).resolve()),
                "template_hash_match": sidecar_readback["template_sha256"] == sha256(TEMPLATE),
                "evidence_path_not_visible": (
                    args.evidence_path not in html_readback and str(evidence) not in html_readback
                ),
                "no_active_or_action_content": not active_readback,
                "next_steps_sidecar_match": (
                    sidecar_readback["next_steps"] == next_steps
                ),
                "user_inputs_sidecar_match": (
                    sidecar_readback["user_inputs"] == user_inputs
                ),
                "next_steps_dom_matches_sidecar": next_dom_ok,
                "user_input_dom_matches_sidecar": user_dom_ok,
                "headings_once_with_aria_labels": headings_ok,
                "empty_states_match": empty_states_ok,
                "ste_profile_valid": ste_profile_valid,
                "ste_checks_present": ste_checks_present,
            }
            if not all(checks.values()):
                raise RuntimeError(json.dumps(checks))
            readback = {
                "html_file": str(html_path),
                "sidecar_file": str(sidecar_path),
                "html_sha256": artefact_hash,
                "sidecar_sha256": sidecar_hash,
                "evidence_sha256": evidence_hash,
                "checks": checks,
                "readback_passed": True,
                "readback_json_readback": True,
                "dom_matches_sidecar": next_dom_ok and user_dom_ok,
            }
            readback_text = json.dumps(readback, indent=2, ensure_ascii=False) + "\n"
            write_new_file(task_fd, task_dir, readback_path.name, readback_text)
        finally:
            if task_fd is not None:
                os.close(task_fd)
    finally:
        os.close(root_fd)

    readback_text_back = readback_path.read_text(encoding="utf-8")
    readback_loaded = json.loads(readback_text_back)
    readback_hash = sha256_bytes(readback_text_back.encode("utf-8"))
    try:
        final_evidence, final_hash = resolve_confined_file(root, args.evidence_path)
        evidence_stable = final_evidence == evidence and final_hash == evidence_hash
    except ValueError:
        evidence_stable = False
    verified = (
        readback_loaded == readback
        and readback_loaded.get("readback_passed") is True
        and readback_loaded.get("html_sha256") == artefact_hash
        and readback_loaded.get("sidecar_sha256") == sidecar_hash
        and readback_loaded.get("evidence_sha256") == evidence_hash
        and sha256(html_path) == artefact_hash
        and sha256(sidecar_path) == sidecar_hash
        and evidence_stable
        and all(readback_loaded.get("checks", {}).values())
    )
    if not verified:
        raise RuntimeError("Readback JSON did not match the written artefacts")
    print(json.dumps({
        "html": str(html_path),
        "sidecar": str(sidecar_path),
        "readback": str(readback_path),
        "percentage": percent,
        "evidence_sha256": evidence_hash,
        "readback_sha256": readback_hash,
        "readback_json_readback": True,
        "checks": checks,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
