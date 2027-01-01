# Verification

Candidate: `checkpoints` 0.3.1 with text-first checkpoints, explicit HTML and opt-in STE. Licence: MIT.

## Acceptance verdict

The acceptance states are separate.

| Acceptance state | Status | Basis |
| --- | --- | --- |
| Technical checks | Recorded externally | Current commands, exit codes, counts and hashes live in `acceptance/task-2/evidence/local-summary.json` and `acceptance/task-2/evidence/final-checks.json` |
| Independent review | Pending | A fresh verdict must name the exact 0.3.1 manifest and tree |
| Human acceptance | Pending | Visibility, accuracy, usefulness and noise need Michael's verdict in real use |
| Public GitHub install | Unverified | No public hub installation is claimed |

## Evidence index

No test result is recorded in this document.

This file is a static guide to evidence, not a record of results. Current entry points are:

- `acceptance/task-2/evidence/local-summary.json` for commands, working directories, exit codes, raw output paths and hashes.
- `acceptance/task-2/evidence/final-checks.json` for the manifest, channel fixtures, mutation evidence and isolated-install readback.

A reader who needs a verdict must read those files or rerun the Reproduce commands. Earlier evidence does not cover this candidate.

## Historical evidence

The following pointers are historical and are not current acceptance evidence:

- `evidence/round-b5-run-summary.json`
- `evidence/final-evidence-index-b5.json`
- `evidence/round-b5/local-summary-1.json`
- `evidence/round-b5/final-checks-1.json`
- `evidence/checkpoints-rename/local-summary.json`
- `evidence/checkpoints-rename/final-checks.json`
- `evidence/text-first/local-summary.json`
- `evidence/text-first/final-checks.json`

The B5, 0.2.0 and 0.3.0 records remain preserved for provenance. They do not cover the 0.3.1 active-markup fix.

The repository-guide test remains `test_b3_repository_guide_has_no_anticipatory_results`. In a skill-only install it reports one named skip with the reason `repository guide is not installed with the skill folder`. The synthetic validator fixture remains separate and never substitutes a constant for the candidate guide.

## Evidence limits

- Comparative model evals are deferred. Static channel checks do not prove agent behaviour in a real chat.
- Five real interactive tasks and Michael's verdict on visibility, accuracy, usefulness and noise remain pending.
- Real Hermes host themes, inline delivery, screen readers, physical phones and physical Windows PowerShell remain unverified.
- Public hub installation and live profile installation remain unapproved.
- Formal STE dictionary, grammar and certification review remains manual when STE is explicitly requested.
- Hosts without no-follow and directory-descriptor primitives use the documented exclusive-create fallback.
- Filesystem races outside the covered fixtures remain outside the evidence boundary.
- Historical 0.2.0 browser and media evidence does not provide fresh browser clearance for this candidate.

The measurable claim remains fewer status-check interruptions without an increase in incorrect status claims. That claim needs real use and user feedback.

## Reproduce

From the skill directory:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 scripts/validate_package.py
PYTHONDONTWRITEBYTECODE=1 python3 scripts/test_render_checkpoint.py
PYTHONDONTWRITEBYTECODE=1 python3 scripts/test_checkpoint_text.py
```

From the package root:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 skills/productivity/checkpoints/scripts/validate_package.py --repo-root .
```

Current commands and their actual outputs are indexed externally in `acceptance/task-2/evidence/local-summary.json` and `acceptance/task-2/evidence/final-checks.json`.
