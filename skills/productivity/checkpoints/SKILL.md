---
name: checkpoints
description: Report evidence-based checkpoints during multi-step work.
version: 0.3.1
author: "Michael Davies, Hermes Agent"
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Productivity, Progress, HTML]
    category: productivity
---

# Checkpoints

Use plain-text checkpoints by default. Ordinary updates use `scripts/checkpoint_text.py`, which writes one Markdown evidence record and prints a short report. Do not invoke `scripts/render_checkpoint.py` for ordinary checkpoints. HTML is only for an explicit status request. Human decisions use the clarify route.

Version 0.3.1 separates the delivery channel from the artefact format. STE is optional and never a delivery gate unless Michael explicitly assigns it to that artefact.

## When to Use

Use this skill when Michael has asked for milestone updates or has enabled it for the current lane.

Use it for interactive work with three or more dependent steps. Declare five meaningful checkpoints where practical. If five would be artificial, name the actual checkpoints and report the real fraction.

Do not use it for:

- One-step or mechanical work.
- Quiet routines, background watches or routine fires that should stay silent.
- Work needing live accounts, credentials or sensitive personal content.
- A checkpoint that needs Michael's decision. Use the clarify card first.
- Direct messages from subagents or other lanes. The owning lane reports to Michael.

## Prerequisites

- Python 3.9 or later. Both writers use only the standard library.
- An existing directory approved for task evidence. Neither writer creates the root.
- A readable evidence file inside that root before each checkpoint is reported.
- Install commands for POSIX shells and Windows PowerShell in `references/install.md`.
- A Hermes surface with inline previews only when HTML is explicitly requested. Always provide a plain-text fallback for HTML.

Load the Hermes `embedded-artifacts` reference before the first HTML artefact in a session when that reference is available. Load `references/ste.md` only when Michael explicitly requests STE for that artefact.

## How to Run

Set `TASK_ROOT` to the approved evidence root. For an ordinary checkpoint, run the text writer from this skill directory:

```bash
python3 scripts/checkpoint_text.py \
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
  --evidence-class real
```

The text writer prints the report and writes one `<lane>-<slug>-cp<numerator>-of-<denominator>-<percent>.md` record below the task directory. It creates no HTML, JSON sidecar or readback JSON. It does not import or call the HTML renderer. The evidence file is read and hashed before the record is written, then read again to confirm that it stayed unchanged.

`task-dir`, `lane` and `slug` accept letters, numbers, underscores and hyphens. Each component is 1 to 64 characters, starts with a letter or number and contains no path separators. Windows reserved device names are rejected in any letter case: CON, PRN, AUX, NUL, COM1 to COM9 and LPT1 to LPT9.

The evidence path must resolve to a readable regular file inside the approved output root. Symlinks are refused and evidence read failures return the same non-specific message. Output uses exclusive creation so an earlier checkpoint is not overwritten. Hosts with directory file descriptors and no-follow flags use those primitives. Older hosts use a checked exclusive-create fallback with the limitation recorded in `VERIFICATION.md`.

The report remains below 150 words. This house cap is independent of STE. UK English, unslop, Michael's voice and the house em dash ban still apply.

### HTML checkpoints, only on explicit request

When Michael explicitly asks for an HTML status report, run `scripts/render_checkpoint.py` with the same evidence declarations:

```bash
python3 scripts/render_checkpoint.py \
  --output-root "$TASK_ROOT" \
  --task-dir "website-relaunch" \
  --task-title "Website relaunch" \
  --lane "default" \
  --slug "website-relaunch-html" \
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
  --evidence-class real
```

The HTML renderer writes the card, JSON sidecar and readback JSON. It checks the evidence hash, artifact hash, percentage, dynamic text, DOM order and readback JSON. It adds no buttons, scripts, links, forms or approval controls. Put the preview directive and a plain-text fallback in the response only after the readback passes.

Without `--request-ste`, the sidecar stores `ste_profile` and `ste_checks` as `{"status": "not_requested"}`. Long sentences, contractions and semicolons do not block the card. The house em dash ban and word cap still apply.

## Structured stages and user input

For plain text, `--next-step TARGET SUMMARY` and `--user-input TARGET KIND TEXT` are optional and repeatable. Targets must be future checkpoints inside the denominator. Duplicate targets and duplicate target and kind pairs are rejected. There is no required next-two slice and no fixed kind ordering. Final checkpoints take empty arrays.

For HTML, the stronger card contract remains. Supply exactly the next two targets when at least two remain and exactly one when one remains. Every user-input target must name a displayed target. The card renders `Next steps` and `What I need from you` once each, with ordered lists and the documented final empty states.

User-input kinds are `prompt`, `file` and `response`. Instructions have these forms:

- `Checkpoint N needs a prompt. Paste this prompt: TEXT`
- `Checkpoint N needs a file. Provide TEXT.` with one terminal period
- `Checkpoint N needs a response. Reply with "TEXT".` with JSON string quoting

Approval decisions always use the clarify route. User-input text is informational and adds no action control.

## Optional STE

Pass `--request-ste` to `scripts/render_checkpoint.py` only when Michael explicitly requests STE for that artefact. Load `references/ste.md` at the same time. The flag preserves the selected Issue 9 word, sentence, contraction and semicolon checks and stores the full profile and generated-request checks in the sidecar.

Do not pass the flag for ordinary checkpoint messages or requested status cards. Formal technical and procedural documents follow `technical-writing` and the separately settled document standard. Automated checks do not prove dictionary meanings, grammar quality or certification. Manual review remains required.

## Quick Reference

- `scripts/checkpoint_text.py`: write plain text and one Markdown evidence record.
- `scripts/test_checkpoint_text.py`: test channels, blocker routing and opt-in STE.
- `scripts/render_checkpoint.py`: render and read back an explicitly requested HTML card.
- `scripts/test_render_checkpoint.py`: run renderer and validator fixtures.
- `scripts/validate_package.py`: check package structure, channel contract and source rules.
- `templates/summary.html`: static card template with standalone CSS fallbacks.
- `references/install.md`: POSIX and Windows installation shapes.
- `references/ste.md`: optional STE profile, selected rules and manual limits.
- `references/license.md`: the licence that travels with an installed skill.
- `evals/evals.json`: channel, card and deferred comparative evals.

## Procedure

1. Confirm that milestone updates are wanted in this lane. Installation alone does not approve writes, external messages, cron jobs or production changes.
2. At planning, name the checkpoints in the first response. Base them on observable acceptance evidence, not elapsed time or tool calls.
3. Track the declared denominator and completed numerator. Use a tool for percentage calculations.
4. Complete the work and gather readback or test evidence before claiming a checkpoint.
5. Keep each evidence file inside the approved output root as a regular readable file. Do not pass a symlink.
6. For an ordinary checkpoint, run `scripts/checkpoint_text.py` and inspect the Markdown record and plain-text output. Do not emit a preview directive.
7. For an explicit HTML request, run `scripts/render_checkpoint.py`, inspect the HTML, sidecar and readback JSON, then emit the preview directive and plain-text fallback.
8. If wording needs correction, preserve the first record and use a fresh slug. Never edit or emit a superseded checkpoint.
9. If the scope changes, state the old and new checkpoint lists and explain the revised fraction. Use a fresh slug so earlier evidence stays intact.
10. If Michael must decide something, stop and use the clarify card. Do not disguise that decision as a progress summary or create a progress artefact.
11. At 100 percent, confirm that every technical acceptance check and final readback passed. Keep technical completion separate from Michael's acceptance verdict.

## Pitfalls

- `emitted_unverified` means an artefact was emitted. It does not prove chat delivery or visibility.
- Use `visibility_confirmed` only after Michael confirms what he saw. Record acceptance in a separate verdict record.
- Summary cards must not contain buttons, scripts, external content, event handlers, `data-hermes-send`, `window.hermes.send` or approval language.
- Dynamic text is escaped in HTML. Raw HTML, Markdown links and backticks are also escaped in plain-text and Markdown output. Control and formatting characters, placeholder markers and absolute machine-local paths are rejected.
- Both writers confine output and evidence to the chosen root and refuse to overwrite an earlier checkpoint.
- Absolute evidence paths stay out of visible HTML. Markdown evidence records stay inside the approved root.
- The house em dash ban applies with or without STE. Semicolons, contractions and long sentences are allowed unless STE was explicitly requested.
- An HTTPS URL in prose creates no link. File URLs and absolute local paths remain rejected.
- A passing automated STE screen does not prove dictionary meanings, active voice or certification.
- Static and fixture passes do not prove Hermes host rendering, screen-reader behaviour or user acceptance.
- Do not turn quiet routines into noisy checkpoint reporters.

## Verification

Run the package checks from this skill directory:

```bash
python3 scripts/validate_package.py
python3 scripts/test_render_checkpoint.py
python3 scripts/test_checkpoint_text.py
```

When validating a repository checkout, also pass `--repo-root` to `validate_package.py`.

Channel fixtures prove that the text writer emits Markdown without card assets, a human blocker creates no progress artefact, and a long or contracted checkpoint message is delivered without an STE request. Renderer fixtures prove that STE is opt-in and that `--request-ste` preserves the earlier gate. Validator fixtures check the documented channel contract.

Comparative model evals remain deferred. Static contract checks do not prove that an agent follows the channel in a real chat. Five real interactive tasks and Michael's verdict on visibility, accuracy, usefulness and noise remain the acceptance evidence.

The measurable claim is fewer status-check interruptions without an increase in incorrect status claims. Compare clarification requests, user ratings and token cost where the runtime provides them. Missing token fields stay null.
