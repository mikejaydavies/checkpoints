# Milestone summaries

A portable Hermes skill for evidence-based progress cards during interactive multi-step work. It bundles a standard-library Python renderer, a static HTML template with standalone CSS fallbacks, tests and installation notes for POSIX shells and Windows PowerShell. It needs no plugin, account, credential or network service.

## Status

Candidate package version 0.2.0 with Anomaly/Blood-styled preview media. The public repository is `mikejaydavies/checkpoints`. Installation, publication and production rollout require explicit approval from the repository owner. See `VERIFICATION.md` for the acceptance states and remaining gates.

Version 0.2.0 adds an STE-aligned report contract under local profile `ASD-STE100-ISSUE9-LOCAL-V1` and structured `Next steps` and `What I need from you` sections. Each user input produces a clear instruction sentence, and every generated request is checked in procedural mode under rule 5.1. Task title also has a descriptive STE check. The card declares STE-aligned only, with dictionary status not assessed, certification not claimed and manual review required. It makes no claim of full ASD-STE100 compliance or certification.

## Package layout

```text
skills/productivity/milestone-summaries/
├── SKILL.md
├── evals/evals.json
├── references/
│   ├── install.md
│   ├── license.md
│   └── ste.md
├── scripts/
│   ├── render_checkpoint.py
│   ├── test_render_checkpoint.py
│   └── validate_package.py
└── templates/summary.html
```

## Preview images

The rebuilt examples use synthetic card data and illustrative layouts styled after Anomaly staff's Blood product release imagery. Host themes and fonts vary. Checkpoint copy, data, renderer and template are unchanged.

![Repository preview](media/repository-contact-sheet.png)

![X carousel preview](media/x-carousel-contact-sheet.png)

See `media/README.md` for individual images, carousel order, hashes and evidence limits.

## Structured report contract

Replace the free-text next field with two repeatable arguments:

- `--next-step TARGET SUMMARY` for one declared future checkpoint. Supply the next two checkpoints when at least two remain, or the next one when one remains. The final checkpoint takes no entries.
- `--user-input TARGET KIND TEXT` for one user action tied to a displayed future checkpoint. KIND is `prompt`, `file` or `response`. At most one entry per target and kind, ordered by target and then prompt, file, response.

The card always renders `Next steps` and `What I need from you` once each with matching `aria-label` values. Final empty states are `No further stages.` and `No input is needed.`. When work remains without required input, the user section reads `No input is needed for the next stages.`. Each user-input entry stores `target_checkpoint`, `kind`, `text` and a generated `instruction` field. The instruction forms are `Checkpoint N needs a prompt. Paste this prompt: TEXT`, `Checkpoint N needs a file. Provide TEXT.` with one terminal period, and `Checkpoint N needs a response. Reply with "TEXT".` with JSON string quoting for the response text. The DOM list item text equals the instruction exactly. The sidecar stores ordered `next_steps` and `user_inputs` arrays, the `ste_profile` object and per-field `ste_checks` including `Task title` and `user_input.generated_requests`. The renderer reads back the DOM to prove list order and text match the sidecar.

## Install

See `skills/productivity/milestone-summaries/references/install.md` for local POSIX and Windows PowerShell install shapes, plus the public GitHub shape. A public install uses this form after the repository exists:

```bash
hermes skills install mikejaydavies/checkpoints/skills/productivity/milestone-summaries
```

The repository is public at `https://github.com/mikejaydavies/checkpoints`. Public hub installation remains unverified and requires the gates in `VERIFICATION.md`.

## Verify

From the skill directory:

```bash
python3 scripts/validate_package.py
python3 scripts/test_render_checkpoint.py
```

From the repository root, also run:

```bash
python3 skills/productivity/milestone-summaries/scripts/validate_package.py --repo-root .
```

## Safety boundaries

- Milestone updates require user opt-in for the current lane.
- Quiet routines stay silent.
- Decision cards remain separate from progress cards. User-input entries stay informational and add no buttons, links, forms, scripts, `data-hermes-send` or `window.hermes.send`.
- The renderer writes only below an existing approved output root.
- Evidence paths must resolve to readable regular files inside that root, and symlinks are refused.
- Output files are created exclusively without following symlinks, so earlier checkpoints are never overwritten.
- Sidecars and readbacks bind the evidence file by SHA-256, and the renderer validates the readback JSON after writing it.
- Cards contain no action controls, scripts or external content. Escaped prose that mentions forbidden-looking words stays valid, and active template content names the rejected token in its error.
- Absolute evidence paths and absolute machine-local paths stay out of visible HTML.
- Dynamic prose and visible labels reject em dash characters, semicolons and contractions, including won't and let's. The STE word, sentence and paragraph limits fail with the rule ID and field name and create no HTML. Generated user instructions are checked in procedural mode and count toward the house word cap.
- HTTP and HTTPS URL spans render as escaped prose and create no link. Absolute machine-local paths, file URLs, Windows drive paths, UNC paths and home-directory paths stay out of visible HTML and are rejected.
- Fixture passes do not prove host rendering, dictionary review, active voice or user acceptance.

## Licence

MIT. Copyright 2026 Michael Davies. The same licence travels in `references/license.md` so an installed skill retains it.
