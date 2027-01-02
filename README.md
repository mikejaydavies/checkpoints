# Checkpoints

A portable Hermes skill for evidence-based progress during interactive multi-step work. Plain text is the default. HTML is available only for an explicit status request. The package uses only the Python standard library and needs no plugin, account, credential or network service.

## Status

Candidate package version 0.3.1. The public repository is `mikejaydavies/checkpoints`. Installation, publication and production rollout require explicit approval from the repository owner. See `VERIFICATION.md` for the separate acceptance states.

Version 0.3.1 makes the channel explicit:

- Ordinary checkpoints use `scripts/checkpoint_text.py` and produce plain text plus one Markdown evidence record.
- HTML is produced only when Michael explicitly requests a status report.
- Human blockers use the clarify decision route and create no progress artefact.
- STE is opt-in through `--request-ste` and is not a checkpoint delivery gate.

## Package layout

```text
skills/productivity/checkpoints/
├── SKILL.md
├── evals/evals.json
├── references/
│   ├── install.md
│   ├── license.md
│   └── ste.md
├── scripts/
│   ├── checkpoint_text.py
│   ├── test_checkpoint_text.py
│   ├── render_checkpoint.py
│   ├── test_render_checkpoint.py
│   ├── validate_package.py
│   ├── verify_manifest.py
│   └── test_verify_manifest.py
└── templates/summary.html
```

## Preview images

The images under `media/` are historical version 0.2.0 examples with synthetic card data and illustrative Blood-inspired styling. They are not evidence of real host acceptance and are not required for plain-text checkpoints. Host themes and fonts vary.

![Historical repository preview](media/repository-contact-sheet.png)

![Historical X carousel preview](media/x-carousel-contact-sheet.png)

See `media/README.md` for the historical image inventory and evidence limits.

## Output channels

For an ordinary checkpoint, run `scripts/checkpoint_text.py` with an approved output root and an existing evidence file. It prints the report and writes one Markdown record. It creates no HTML, JSON sidecar or readback JSON and does not call the HTML renderer.

For an explicit HTML status request, run `scripts/render_checkpoint.py`. It writes the card, JSON sidecar and readback JSON and checks the evidence hash, artifact hash, percentage, DOM order and readback JSON. Add `--request-ste` only when Michael explicitly assigns STE rules to that artefact.

A human blocker stops work for the clarify card. No progress artefact is created and no gated action runs before Michael answers.

## Install

See `skills/productivity/checkpoints/references/install.md` for local POSIX and Windows PowerShell install shapes, plus the public GitHub shape:

```bash
hermes skills install mikejaydavies/checkpoints/skills/productivity/checkpoints
```

The repository is public at `https://github.com/mikejaydavies/checkpoints`. Public hub installation remains unverified and requires the gates in `VERIFICATION.md`.

## Verify

From the skill directory:

```bash
python3 scripts/validate_package.py
python3 scripts/test_render_checkpoint.py
python3 scripts/test_checkpoint_text.py
```

From the repository root, also run:

```bash
python3 skills/productivity/checkpoints/scripts/validate_package.py --repo-root .
python3 skills/productivity/checkpoints/scripts/verify_manifest.py
```

## Safety boundaries

- Milestone updates require user opt-in for the current lane.
- Quiet routines and one-step mechanical work stay silent.
- Decision cards remain separate from progress reports. User-input entries add no buttons, links, forms, scripts or approval controls.
- Both writers write only below an existing approved output root.
- Evidence paths must resolve to readable regular files inside that root, and symlinks are refused.
- Output files use exclusive creation so earlier checkpoints are not overwritten.
- Evidence files are hashed before writing and read again to confirm that they stayed unchanged.
- Raw HTML, Markdown links and backticks are escaped in plain-text and Markdown output.
- Cards contain no action controls, scripts or external content.
- Absolute evidence paths and machine-local paths stay out of visible HTML.
- The house em dash ban and 150 word cap apply with or without STE. Other STE rules apply only after `--request-ste`.
- Fixture passes do not prove host rendering, dictionary review, agent channel compliance or user acceptance.

## Licence

MIT. Copyright 2026 Michael Davies. The same licence travels in `references/license.md` so an installed skill retains it.
