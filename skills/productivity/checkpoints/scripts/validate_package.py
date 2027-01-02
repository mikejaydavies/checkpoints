#!/usr/bin/env python3
"""Validate the portable checkpoints skill without network access."""

import argparse
import json
import re
from pathlib import Path

from render_checkpoint import (
    SKILL_VERSION,
    STE_PROFILE_ID,
    STE_SOURCE_SHA256,
    find_active_content,
)
from verify_manifest import verify_repository

REQUIRED_FILES = (
    "SKILL.md",
    "evals/evals.json",
    "references/install.md",
    "references/license.md",
    "references/ste.md",
    "scripts/checkpoint_text.py",
    "scripts/test_checkpoint_text.py",
    "scripts/render_checkpoint.py",
    "scripts/test_render_checkpoint.py",
    "scripts/validate_package.py",
    "templates/summary.html",
)
REQUIRED_SECTIONS = (
    "## When to Use",
    "## Prerequisites",
    "## How to Run",
    "## Procedure",
    "## Pitfalls",
    "## Verification",
)
EXPECTED_PLACEHOLDERS = {
    "TASK_TITLE", "CHECKPOINT_LABEL", "LANE", "PERCENT",
    "ARIA_VALUE_TEXT", "COMPLETED", "VERIFIED", "NEXT_STEPS_HTML",
    "USER_INPUT_HTML", "BLOCKERS", "ESTIMATE", "GENERATED_AT",
    "EVIDENCE_CLASS",
}
FORBIDDEN_CLAIM_PHRASES = (
    "ste " + "compliant",
    "ste " + "certified",
    "asd " + "approved",
    "dictionary " + "compliant",
)
FORBIDDEN_LOCAL_TOKENS = (
    "/opt" + "/data", "/home" + "/", "C:" + "\\", "bibby" + "bobby",
    "waf" + "fle", "pi" + "lot", "clinical " + "pharmacist",
)
CREDIT_NAME = "Michael " + "Davies"
CREDIT_FILES = {
    "SKILL.md", "references/license.md",
}
PRIVATE_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{36}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
)
ROOT_DOCUMENTS = ("README.md", "VERIFICATION.md", "MANIFEST.json")
VERIFICATION_DISCLAIMER = "No test result is recorded in this document."
VERIFICATION_POINTERS = (
    "evidence/round-b5-run-summary.json",
    "evidence/final-evidence-index-b5.json",
)
VERIFICATION_BINDING_POINTERS = (
    "evidence/round-b5/local-summary-1.json",
    "evidence/round-b5/final-checks-1.json",
)


def parse_frontmatter(text):
    if not text.startswith("---\n"):
        raise ValueError("Frontmatter must start at byte zero")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise ValueError("Frontmatter is not closed")
    data = {}
    for line in text[4:end].splitlines():
        if not line or line[0].isspace() or ":" not in line:
            continue
        key, value = line.split(":", 1)
        data[key.strip()] = value.strip().strip('"').strip("'")
    return data


def balanced_fences(text):
    count = sum(1 for line in text.splitlines() if line.startswith("```"))
    return count % 2 == 0


def css_variables_without_fallback(css_text):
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
        if depth != 0:
            missing.append(css_text[found:])
            break
        inner = css_text[found + 4:position - 1]
        parts = inner.split(",", 1)
        name = parts[0].strip()
        fallback = parts[1].strip() if len(parts) == 2 else ""
        if not name.startswith("--") or not fallback:
            missing.append(name or "var(")
        index = position
    return missing


def local_token_hits(text):
    lowered = text.lower()
    return [token for token in FORBIDDEN_LOCAL_TOKENS if token.lower() in lowered]


def private_pattern_hits(text):
    return [pattern.pattern for pattern in PRIVATE_PATTERNS if pattern.search(text)]


def verification_static_issues(text):
    issues = []
    if "## Local results" in text:
        issues.append("dynamic Local results section")
    if "Output SHA-256" in text:
        issues.append("dynamic output hash column")
    if "## Evidence index" not in text:
        issues.append("missing Evidence index section")
    if VERIFICATION_DISCLAIMER not in text:
        issues.append("missing static-result disclaimer")
    row = next(
        (line for line in text.splitlines() if line.startswith("| Technical checks |")),
        "",
    )
    if not row:
        issues.append("missing Technical checks row")
    else:
        if "passed" in row.lower():
            issues.append("Technical checks row claims a result")
        if "Recorded externally" not in row:
            issues.append("Technical checks row lacks Recorded externally")
    for pointer in VERIFICATION_POINTERS + VERIFICATION_BINDING_POINTERS:
        if pointer not in text:
            issues.append(f"missing external pointer {pointer}")
    return issues


def validate(skill_root, repo_root=None):
    root = Path(skill_root).resolve()
    repository = Path(repo_root).resolve() if repo_root else None
    checks = []

    def record(name, passed, detail=""):
        checks.append({"name": name, "passed": bool(passed), "detail": str(detail)})

    for relative in REQUIRED_FILES:
        path = root / relative
        record(f"file:{relative}", path.is_file(), path)

    symlinks = [str(path) for path in root.rglob("*") if path.is_symlink()]
    record("no_symlinks", not symlinks, symlinks)

    texts = {}
    for path in root.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            try:
                texts[path.relative_to(root).as_posix()] = path.read_text(encoding="utf-8")
            except UnicodeDecodeError as error:
                record(f"utf8:{path.relative_to(root)}", False, error)

    skill_text = texts.get("SKILL.md", "")
    try:
        frontmatter = parse_frontmatter(skill_text)
        record("frontmatter_parse", True)
    except ValueError as error:
        frontmatter = {}
        record("frontmatter_parse", False, error)

    description = frontmatter.get("description", "")
    record("skill_name", frontmatter.get("name") == "checkpoints", frontmatter.get("name"))
    record(
        "description",
        0 < len(description) <= 60 and description.endswith("."),
        f"{len(description)} characters",
    )
    record("version", frontmatter.get("version") == SKILL_VERSION, frontmatter.get("version"))
    record("licence", frontmatter.get("license") == "MIT", frontmatter.get("license"))
    record(
        "author_credit",
        CREDIT_NAME in frontmatter.get("author", "")
        and "Hermes Agent" in frontmatter.get("author", ""),
        frontmatter.get("author"),
    )
    platforms = frontmatter.get("platforms", "")
    record(
        "platforms",
        all(platform in platforms for platform in ("linux", "macos", "windows")),
        platforms,
    )
    record("skill_size", len(skill_text) <= 100_000, len(skill_text))
    for section in REQUIRED_SECTIONS:
        record(f"section:{section}", section in skill_text)
    record(
        "component_limits_documented",
        "1 to 64" in skill_text and "COM1" in skill_text and "LPT9" in skill_text,
        "Component limits and reserved names must be documented in SKILL.md",
    )

    for relative in ("SKILL.md", "references/install.md"):
        text = texts.get(relative, "")
        record(f"balanced_fences:{relative}", balanced_fences(text))
    install_text = texts.get("references/install.md", "")
    for section in ("## Local folder", "## Public GitHub", "## Verify the install", "## First use"):
        record(f"install_section:{section}", section in install_text)
    record(
        "install_windows_section",
        "## Windows PowerShell" in install_text
        and "Copy-Item" in install_text
        and "Join-Path" in install_text
        and "USERPROFILE" in install_text,
        "Install guide must include Windows PowerShell copy and verify commands",
    )

    template = texts.get("templates/summary.html", "")
    placeholders = set(re.findall(r"\{\{([A-Z_]+)\}\}", template))
    record(
        "template_placeholders",
        placeholders == EXPECTED_PLACEHOLDERS,
        {"missing": sorted(EXPECTED_PLACEHOLDERS - placeholders), "unexpected": sorted(placeholders - EXPECTED_PLACEHOLDERS)},
    )
    template_stage_sections = (
        template.count('aria-label="Next steps"') == 1
        and template.count('aria-label="What I need from you"') == 1
        and '<div class="label">Next steps</div>' in template
        and '<div class="label">What I need from you</div>' in template
        and 'aria-label="Next step"' not in template
    )
    record("template_stage_sections", template_stage_sections)
    active_template = find_active_content(template)
    record("template_static_only", not active_template, active_template)
    missing_fallbacks = css_variables_without_fallback(template)
    record("template_css_fallbacks", not missing_fallbacks, missing_fallbacks)
    record("template_no_external_urls", "http://" not in template.lower() and "https://" not in template.lower())

    for relative in (
        "scripts/checkpoint_text.py",
        "scripts/test_checkpoint_text.py",
        "scripts/render_checkpoint.py",
        "scripts/test_render_checkpoint.py",
        "scripts/validate_package.py",
    ):
        source = texts.get(relative, "")
        try:
            compile(source, relative, "exec")
            record(f"compile:{relative}", True)
        except SyntaxError as error:
            record(f"compile:{relative}", False, error)

    renderer = texts.get("scripts/render_checkpoint.py", "")
    ste_functions = all(
        f"def {name}(" in renderer
        for name in ("ste_word_count", "ste_sentence_count", "ste_rule_check")
    )
    record("renderer_ste_functions", ste_functions)
    ste_reference = texts.get("references/ste.md", "")
    record(
        "ste_reference_profile",
        STE_PROFILE_ID in ste_reference
        and STE_SOURCE_SHA256 in ste_reference
        and "STE-aligned" in ste_reference
        and "not_assessed" in ste_reference
        and "not_claimed" in ste_reference,
        "references/ste.md must record the STE profile, source hash and claim statuses",
    )
    ste_reference_lower = ste_reference.lower()
    rule_45_lines = [
        line.lower() for line in ste_reference.splitlines() if "rule 4.5" in line.lower()
    ]
    gr_topics = (
        "gr-1", "gr-2", "gr-3", "gr-4", "gr-5", "gr-6", "gr-7", "gr-8",
        "false friends", "latin", "inclusive", "possessive",
    )
    record(
        "ste_reference_topics",
        any("article" in line or "demonstrative" in line for line in rule_45_lines)
        and all(topic in ste_reference_lower for topic in gr_topics),
        "references/ste.md must describe rule 4.5 as articles and demonstrative adjectives and list GR-1 to GR-8",
    )
    record(
        "renderer_no_network",
        not any(token in renderer for token in ("import requests", "import socket", "import urllib", "from urllib", "import http.client")),
    )
    record(
        "renderer_no_dynamic_execution",
        not any(token in renderer for token in ("eval(", "exec(", "base64", "runInThisContext")),
    )

    evals_text = texts.get("evals/evals.json", "")
    text_renderer = texts.get("scripts/checkpoint_text.py", "")
    record(
        "channel_text_default",
        "Use plain-text checkpoints by default" in skill_text
        and "Do not invoke `scripts/render_checkpoint.py` for ordinary checkpoints" in skill_text
        and "scripts/checkpoint_text.py" in skill_text,
        "SKILL.md must make plain text the default and name the independent text writer",
    )
    record(
        "channel_html_explicit",
        "HTML checkpoints, only on explicit request" in skill_text,
        "SKILL.md must limit HTML to an explicit status request",
    )
    record(
        "channel_blocker_clarify",
        "Use the clarify card" in skill_text and "human blocker routes to clarify" in evals_text,
        "Human blockers must route through clarify before a progress artefact",
    )
    record(
        "renderer_ste_opt_in",
        'parser.add_argument("--request-ste"' in renderer
        and "STE_OPT_IN = True" in renderer
        and 'ste_checks = {"status": "not_requested"}' in renderer,
        "STE must be opt-in with a not_requested default",
    )
    record(
        "channel_eval_contract",
        all(
            marker in evals_text
            for marker in (
                "plain text is the default",
                "HTML requires an explicit request",
                "human blocker routes to clarify",
                "long or contracted checkpoint message",
            )
        ),
        "Evals must cover the default channel, explicit HTML, blockers and long messages",
    )
    record(
        "text_renderer_independent",
        "import render_checkpoint" not in text_renderer and "subprocess" not in text_renderer,
        "The default text writer must not import or invoke the HTML renderer",
    )
    record(
        "text_renderer_escapes_active_content",
        "def escape_output_text(" in text_renderer
        and "html.escape" in text_renderer
        and 'replace("[",' in text_renderer
        and 'replace("`",' in text_renderer,
        "Text output must escape raw HTML, Markdown links and backticks",
    )
    record(
        "text_renderer_no_network",
        not any(token in text_renderer for token in ("import requests", "import socket", "import urllib", "from urllib", "import http.client")),
    )

    try:
        evals = json.loads(texts.get("evals/evals.json", ""))
        entries = evals.get("evals", [])
        ids = [entry.get("id") for entry in entries]
        record(
            "eval_schema",
            evals.get("skill_name") == "checkpoints"
            and 2 <= len(entries) <= 20
            and len(ids) == len(set(ids))
            and all(
                entry.get("prompt")
                and entry.get("expected_output")
                and entry.get("expectations")
                for entry in entries
            ),
            f"{len(entries)} evals",
        )
        comparative = evals.get("comparative_model_evals", {})
        record(
            "eval_comparative_deferred",
            isinstance(comparative, dict) and comparative.get("status") == "deferred",
            comparative.get("status") if isinstance(comparative, dict) else comparative,
        )
    except (json.JSONDecodeError, AttributeError) as error:
        record("eval_schema", False, error)
        record("eval_comparative_deferred", False, error)

    local_hits = []
    credit_hits = []
    private_hits = []
    em_dash_hits = []
    claim_hits = []
    for relative, text in texts.items():
        for token in local_token_hits(text):
            local_hits.append({"file": relative, "token": token})
        if CREDIT_NAME in text and relative not in CREDIT_FILES:
            credit_hits.append(relative)
        for pattern in PRIVATE_PATTERNS:
            if pattern.search(text):
                private_hits.append(relative)
        if "\u2014" in text:
            em_dash_hits.append(relative)
        lowered = text.lower()
        for phrase in FORBIDDEN_CLAIM_PHRASES:
            if phrase in lowered:
                claim_hits.append({"file": relative, "phrase": phrase})
    record("no_machine_local_or_lane_tokens", not local_hits, local_hits)
    record("credit_limited_to_approved_files", not credit_hits, credit_hits)
    record("no_private_key_material", not private_hits, private_hits)
    record("no_em_dash_in_package_source", not em_dash_hits, em_dash_hits)
    record("no_compliance_claims", not claim_hits, claim_hits)

    if repository:
        readme = repository / "README.md"
        licence = repository / "LICENSE"
        record("repo_readme", readme.is_file(), readme)
        record("repo_licence", licence.is_file(), licence)
        if readme.is_file():
            try:
                readme_text = readme.read_text(encoding="utf-8")
                record("repo_readme_read", True)
            except OSError as error:
                readme_text = None
                record("repo_readme_read", False, error)
            if readme_text is not None:
                for section in ("## Install", "## Verify", "## Safety boundaries", "## Licence"):
                    record(f"repo_section:{section}", section in readme_text)
        if licence.is_file():
            record(
                "repo_licence_matches_skill",
                licence.read_bytes() == (root / "references/license.md").read_bytes(),
            )
        for name in ROOT_DOCUMENTS:
            document = repository / name
            exists = document.is_file()
            record(f"root_doc_exists:{name}", exists, document)
            if not exists:
                record(f"root_doc_read:{name}", False, "missing")
                continue
            try:
                raw = document.read_bytes()
            except OSError as error:
                record(f"root_doc_read:{name}", False, error)
                continue
            record(f"root_doc_read:{name}", True)
            try:
                text = raw.decode("utf-8")
                record(f"root_doc_utf8:{name}", True)
            except UnicodeDecodeError as error:
                record(f"root_doc_utf8:{name}", False, error)
                text = raw.decode("utf-8", errors="replace")
            token_hits = local_token_hits(text)
            record(f"root_doc_local_tokens:{name}", not token_hits, token_hits)
            secret_hits = private_pattern_hits(text)
            record(f"root_doc_private_material:{name}", not secret_hits, secret_hits)
            record(f"root_doc_no_em_dash:{name}", "\u2014" not in text)
            lowered_root = text.lower()
            root_claim_hits = [
                phrase for phrase in FORBIDDEN_CLAIM_PHRASES
                if phrase in lowered_root
            ]
            record(f"root_doc_no_compliance_claims:{name}", not root_claim_hits, root_claim_hits)
            if name.endswith(".md"):
                record(f"root_doc_fences:{name}", balanced_fences(text))
                if name == "VERIFICATION.md":
                    static_issues = verification_static_issues(text)
                    record(
                        "root_doc_verification_static:VERIFICATION.md",
                        not static_issues,
                        static_issues,
                    )
            else:
                try:
                    json.loads(text)
                    record(f"root_doc_json:{name}", True)
                except json.JSONDecodeError as error:
                    record(f"root_doc_json:{name}", False, error)

        manifest_problems = verify_repository(repository)
        record(
            "manifest_hashes",
            not manifest_problems,
            "; ".join(manifest_problems),
        )

    return {
        "passed": all(check["passed"] for check in checks),
        "skill_root": str(root),
        "repo_root": str(repository) if repository else None,
        "checks": checks,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--repo-root", type=Path)
    args = parser.parse_args()
    report = validate(args.skill_root, args.repo_root)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
