---
name: milestone-summaries
description: Report evidence-based checkpoints during multi-step work.
version: 0.2.0
author: "Michael Davies, Hermes Agent"
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Productivity, Progress, HTML]
    category: productivity
---

# Milestone summaries

Give short progress reports at evidence-based checkpoints during approved interactive work. The bundled renderer creates a static HTML card, a JSON sidecar and a readback record. It does not approve actions, send messages or change routines. Version 0.2.0 adds an STE-aligned report contract, structured sections for future stages and required user input, clear generated user instructions and generated-request checks.

## When to Use

Use this skill when the user has asked for milestone updates or has enabled it for the current lane.

Use it for interactive work with three or more dependent steps. Declare five meaningful checkpoints where practical. If five would be artificial, name the actual checkpoints and report the real fraction.

Do not use it for:

- One-step or mechanical work.
- Quiet routines, background watches or routine fires that should stay silent.
- Work needing live accounts, credentials or sensitive personal content.
- A checkpoint that needs a user decision. Use the lane decision card first.
- Direct messages from subagents or other lanes. The owning lane reports to the user.

## Prerequisites

- Python 3.9 or later. The renderer uses only the standard library.
- An existing directory approved for task evidence. The renderer does not create the root.
- An evidence file inside that approved root that exists and is readable before each checkpoint is reported.
- A Hermes surface that supports inline previews. Always provide a plain-text fallback.
- Install commands for POSIX shells and Windows PowerShell. See `references/install.md`.
- The local style profile in `references/ste.md`, which travels with the skill.

Load the Hermes `embedded-artifacts` reference before the first HTML artefact in a session when that reference is available.

## How to Run

Set `TASK_ROOT` to the approved evidence root. Run the renderer from this skill directory with an explicit denominator and evidence class. `--next-step` and `--user-input` are repeatable:

```bash
python3 scripts/render_checkpoint.py \
  --output-root "$TASK_ROOT" \
  --task-dir "website-relaunch" \
  --task-title "Website relaunch" \
  --lane "default" \
  --slug "website-relaunch" \
  --checkpoint 1 \
  --denominator 5 \
  --completed "Checked the current page and test setup." \
  --verified "The test runner passed and the output was read back." \
  --next-step 2 "Draft the responsive page." \
  --next-step 3 "Run the visual checks." \
  --user-input 2 prompt "Confirm the page copy." \
  --blockers "None." \
  --estimate "Planning judgement: 20% complete." \
  --evidence-path "$TASK_ROOT/website-relaunch/checkpoint-1.json" \
  --evidence-class real \
  --delivery-status emitted_unverified
```

`task-dir`, `lane` and `slug` accept letters, numbers, underscores and hyphens. Each component is 1 to 64 characters, starts with a letter or number and contains no path separators. Windows reserved device names are rejected in any letter case: CON, PRN, AUX, NUL, COM1 to COM9 and LPT1 to LPT9. The task directory is created below `output-root` when needed.

The evidence path must resolve to a readable regular file inside the approved output root. Symlinks are refused and all evidence read failures return the same non-specific message. The renderer hashes the evidence file with SHA-256 and records that hash in the sidecar and the readback JSON. The renderer reads and validates the readback JSON after writing it and reports the readback hash in its JSON output.

Output files are created without following symlinks, with exclusive creation so an existing checkpoint is never overwritten or changed. The filename stem is `<lane>-<slug>-cp<numerator>-of-<denominator>-<percent>`, so the checkpoint numerator, the checkpoint denominator and the percentage are separate fields. Newer hosts with directory file descriptors and no-follow flags use those primitives; older hosts use a checked exclusive-create fallback and the limitation is documented in `VERIFICATION.md`.

The summary prose limit is below 150 words. A 149 word summary is accepted and a 150 word summary is rejected. This house cap uses its own counter and is separate from the STE sentence counter.

## Structured stages and user input

A stage is a declared checkpoint. Replace the old free-text next field with two repeatable structured arguments:

- `--next-step TARGET SUMMARY` declares one future stage. TARGET is an integer checkpoint number below the denominator.
- `--user-input TARGET KIND TEXT` declares one thing the user must supply for a displayed future stage. KIND is `prompt`, `file` or `response`. `prompt` is exact prompt text to paste. `file` is a file label and format without an absolute machine-local path. `response` is the exact response needed to continue.

For a non-final checkpoint, supply exactly the next two checkpoint targets when at least two remain, and exactly the next target when one remains. Keep the entries in order. Missing, duplicate, current, past and beyond-denominator targets fail with an error naming `target_checkpoint`. More than two stage entries are rejected. At the final checkpoint both arrays are empty, and any supplied entry fails with an error naming `final` and the rejected array.

The card always renders the headings `Next steps` and `What I need from you` once each, with matching `aria-label` values and vertical lists. At the final checkpoint the Next steps section contains `No further stages.` and the user section contains `No input is needed.` When work remains and no input is required, the user section contains `No input is needed for the next stages.`

Every user-input entry names a displayed future target. Allow at most one entry per target and kind, ordered by target and then `prompt`, `file`, `response`. Unknown kinds, blank text, duplicate target and kind pairs and absolute machine-local paths fail with an error naming the rejected kind, blank text, duplicate pair or machine-local path. Approval decisions still use the lane decision route. The card adds no buttons, links, forms, scripts, `data-hermes-send` or `window.hermes.send`.

The sidecar stores ordered `next_steps` and `user_inputs` arrays. Each user input stores `target_checkpoint`, `kind`, `text` and a generated `instruction` field. The instruction forms are `Checkpoint N needs a prompt. Paste this prompt: TEXT`, `Checkpoint N needs a file. Provide TEXT.` with one terminal period, and `Checkpoint N needs a response. Reply with "TEXT".` with JSON string quoting for the response text. The What I need from you list item text equals the instruction exactly and adds no stage or kind words. The renderer checks every generated request in procedural mode under rule 5.1 and stores the results in `ste_checks.user_input.generated_requests` with `instruction`, `target_checkpoint`, `kind`, `sentence_word_counts` and `violations`. Generated instructions count toward the house word cap. The renderer reads back the DOM and proves that list order and text equal the sidecar arrays.

## STE-aligned prose

The local style profile is `ASD-STE100-ISSUE9-LOCAL-V1` in `references/ste.md`, aligned to ASD-STE100 Issue 9 dated 2025-01-15. Use the label STE-aligned only. The package makes no claim of full ASD-STE100 compliance or certification and records `dictionary_status: not_assessed`, `certification_status: not_claimed` and `manual_review_status: required` in the sidecar.

Automated checks cover descriptive sentences of at most 25 STE-counted words (rules 4.1 and 6.3), procedural sentences of at most 20 STE-counted words (rule 5.1) in user-input text and generated requests, at most six sentences per descriptive paragraph (rule 6.6), contraction rejection including won't and let's (rule 4.2), semicolon rejection (rule 8.1) and a U+2014 em dash rejection as a house rule. The STE word counter applies rules 8.4 to 8.7 for list colons, parenthesised text, numbers with units including minutes, hours, days and degrees, abbreviations, identifiers, double, single and curly quotations, labels, proper nouns and hyphenated words. Sentence boundary masking preserves the original text for word counting so decimals and abbreviations keep the same count in direct and rule-check paths. Possessive proper nouns such as Michael's plan stay available for editorial review while won't and let's fail under rule 4.2. Michael's UK English directive sits under rule 1.14, including UK -ise forms where a choice exists, and code identifiers, quoted interface text and proper nouns stay unchanged.

`ste_checks` stores `Task title`, `Completed`, `Verified`, `Blockers`, `Estimate`, `next_steps` and `user_input`, and readback validation requires all seven fields. HTTP and HTTPS URL spans render as escaped prose and are not classified as machine-local paths, while file URLs, absolute POSIX paths, Windows drive paths, UNC paths and home-directory paths stay rejected. The card adds no links or network behaviour.

The automated screen does not prove controlled-dictionary meanings, technical-noun status, active voice, imperative mood, one topic or one instruction. Those rules and the full editorial checklist remain manual. Unquoted multiword titles and proper nouns, unmatched quotation marks and ambiguous single quotations need manual resolution. See `references/ste.md` for the rule 4.5 wording, the GR-1 to GR-8 topics and the residual limits.

## Quick Reference

- `scripts/render_checkpoint.py`: render and read back one checkpoint.
- `scripts/test_render_checkpoint.py`: run positive and negative renderer tests.
- `scripts/validate_package.py`: check package structure and source rules.
- `templates/summary.html`: static card template with standalone CSS variable fallbacks.
- `references/install.md`: POSIX and Windows installation shapes.
- `references/ste.md`: STE-aligned profile, selected rules, automated checks, manual checklist and limits.
- `references/license.md`: the licence that travels with an installed skill.
- `evals/evals.json`: trigger evals, structured contract evals and deferred comparative evals.

## Procedure

1. Confirm that milestone updates are wanted in this lane. Installation alone does not approve writes, external messages, cron jobs or production changes.
2. At planning, name the checkpoints in the first response. Base them on observable acceptance evidence, not elapsed time, token counts or numbers of tool calls. Asking the user to approve the checkpoint list is unnecessary.
3. Track the declared denominator and completed numerator. Use a tool for percentage calculations.
4. Complete the work and gather readback or test evidence before claiming a checkpoint. A tool call finishing is not proof that its intended effect landed.
5. Keep each evidence file inside the approved output root as a regular readable file. Do not pass a symlink.
6. Run `scripts/render_checkpoint.py` with the approved output root and an existing evidence path. Require an explicit `--denominator` and `--evidence-class` so the caller declares both. Pass the next one or two declared checkpoints as `--next-step` entries and any required user actions as `--user-input` entries.
7. Inspect the HTML, sidecar and readback JSON. Check that no placeholder remains, the hashes match, the evidence hash matches the evidence file, the declared checkpoint and percentage match the evidence, and the Next steps and What I need from you lists match the sidecar arrays.
8. If wording needs correction, preserve the first file set and render a fresh slug. Never edit or emit a superseded card.
9. Put this directive alone on its own line in assistant commentary, using the absolute HTML path:

   ```text
   ::preview{file="/absolute/path/to/checkpoint.html"}
   ```

10. Add one plain-text line containing the checkpoint, verified result and next stage for clients that do not render inline previews.
11. If the scope changes, state the old and new checkpoint lists and explain the revised fraction. The filename records the new denominator, and a fresh slug still keeps earlier evidence intact.
12. If the user must decide something, stop and use the lane decision route. Do not disguise that decision as a progress summary.
13. At 100 percent, confirm that every technical acceptance check and final readback passed. Keep technical completion separate from the user's acceptance verdict in `VERIFICATION.md` and in the final report.

## Pitfalls

- `emitted_unverified` means the renderer emitted an artefact. It does not prove chat delivery or user visibility.
- Use `visibility_confirmed` only after the user confirms they saw the card. Use the `acceptance` evidence class only when the user supplies the required acceptance verdict.
- Summary cards must not contain buttons, scripts, external content, event handler attributes, `data-hermes-send`, `window.hermes.send` or approval language. The check inspects HTML structure, so escaped prose that mentions words such as `url(`, `javascript:` or button text stays valid. Active template content fails and the error names the rejected token.
- Dynamic text is HTML-escaped. Control and bidirectional formatting characters are rejected, and placeholder markers such as `{{` and `}}` are rejected in each field.
- The renderer confines output and evidence to the chosen root and refuses to overwrite an earlier checkpoint. Symlinked task directories and symlinked output files are refused.
- Absolute evidence paths stay in the sidecar and out of visible HTML so shared screenshots do not expose local paths.
- Em dash characters, semicolons and contractions are rejected in dynamic prose and visible labels. Over-limit sentences fail with the rule ID and the field name and write no card.
- User instructions are generated from the target, kind and text. The DOM list text, sidecar `instruction` field and `generated_requests` checks match exactly. A 20 word file description becomes a 21 word instruction that fails under rule 5.1 and creates no card.
- An HTTPS URL in prose stays prose and creates no link. Absolute local paths and file URLs still fail with a machine-local error.
- A pass on the automated STE screen does not prove dictionary meanings, active voice or full compliance. Keep the STE-aligned label and record manual review as required.
- The template includes standalone CSS fallback values for every host variable, so the card remains readable without host theme variables. Previous browser screenshots and theme measurements predate the round-A template change and are historical only.
- The template labels are English. Translate the template and skill text together when another language is needed.
- Follow the user's language and house style, with Michael's UK English directive as the local style choice.
- Do not turn quiet routines into noisy milestone reporters.

## Verification

Run the package checks from this skill directory:

```bash
python3 scripts/validate_package.py
python3 scripts/test_render_checkpoint.py
```

When validating a repository checkout, also pass `--repo-root` to `validate_package.py` so it checks the root licence, readme, verification document and manifest.

Read `VERIFICATION.md` for the acceptance verdict. It keeps technical checks, independent review status and human acceptance status in separate rows.

The measurable claim is fewer status-check interruptions without an increase in incorrect status claims. Compare clarification requests, user ratings and token cost where the runtime provides them. Missing token fields stay null.

Static and fixture passes do not prove Hermes host rendering, screen-reader behaviour or user acceptance. Record those separately. A real acceptance check needs the user's verdict on visibility, accuracy, usefulness and noise.

This 0.2.0 candidate applies the selected Issue 9 rules in `references/ste.md` under profile `ASD-STE100-ISSUE9-LOCAL-V1`. It is STE-aligned only. Dictionary review, grammar review and certification stay manual and unclaimed.
