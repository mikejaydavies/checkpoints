# Verification

Candidate: `checkpoints` 0.2.0 (package and install-path rename on the Blood-style media candidate). Licence: MIT.

## Acceptance verdict

The three acceptance states are separate and must not be read as one combined sign-off.

| Acceptance state | Status | Basis |
| --- | --- | --- |
| Technical checks | Recorded externally | Current commands, exit codes, counts and output hashes live outside the package in `evidence/checkpoints-rename/local-summary.json` and `evidence/checkpoints-rename/final-checks.json` |
| Independent review | Bound to each candidate | Earlier B5 and media verdicts do not cover the package rename. A fresh verdict must name the exact new manifest and tree in the release PR |
| Human acceptance | Pending | Visibility, accuracy, usefulness and noise need the user's own verdict in real use |

## Evidence index

No test result is recorded in this document.

This file is a static guide to the evidence, not a record of it. The current entry points are:

- `evidence/checkpoints-rename/local-summary.json` for current commands, working directories, exit codes, raw output paths and SHA-256 hashes.
- `evidence/checkpoints-rename/final-checks.json` for the current manifest, media preservation, rename inventory and readback evidence.

A reader who needs a verdict must read those files or rerun the Reproduce commands below. This document makes no result claim of its own. The B5 pointers below are historical.

## Historical B5 evidence protocol

A static guide states what the release builder must bind, not whether a check has passed. The release builder must work in this order:

1. Settle this document, the install guide, the validator pointers and the tests before the final runs.
2. Run the source and skill-only installed checks and capture raw outputs outside the package. The acceptance rule requires 83 tests in the source layout with no skips. It requires 83 discovered tests in the installed layout with 82 passes and one explicitly named repository-guide skip.
3. Write the pre-manifest results into `evidence/round-b5/local-summary-1.json` and `evidence/round-b5/final-checks-1.json`. Those files hold results that exist at that point and carry no post-manifest key and no anticipatory exit code or path.
4. Rebuild `MANIFEST.json` with a fresh `generated_at` and the exact hashes of the package files and of the two bound evidence files.
5. Run `verify_manifest.py` and `verify_binding.py`, run `probe_b.py`, `probe_b2.py`, `probe_b3.py` and `probe_b5.py`, and produce `evidence/round-b5.diff` and `evidence/round-b5-final-cumulative.diff`.
6. Write `evidence/round-b5-run-summary.json`, then run `audit_b5_order.py` and save its JSON output as `evidence/round-b5/order-audit-1.json`.
7. Write `evidence/final-evidence-index-b5.json`, then run `verify_final_index.py` and save its output outside the index.

`probe_b4.py` and `audit_b4_order.py` check the rejected B4 fallback. They are historical checks and are not current acceptance gates. `check_b4.py` remains in the historical pipeline so the B4 disposition and its CHANGES_REQUESTED verdict stay visible.

## Historical evidence indices

The following entry points are historical and are not current evidence for this candidate:

- Round B3: `evidence/round-b3-run-summary.json` and `evidence/final-evidence-index.json`.
- Round B4: `evidence/round-b4-run-summary.json` and `evidence/final-evidence-index-b4.json`. The B4 independent review returned CHANGES_REQUESTED and B5 supersedes that candidate.

These pointers remain visible so earlier evidence can be read without confusing it with the historical B5 chain.

## Historical round-B5 review fixes

- The candidate-guide test is named `test_b3_repository_guide_has_no_anticipatory_results`. It reads the real repository guide and uses `@unittest.skipUnless` with the reason `repository guide is not installed with the skill folder`. It never substitutes a constant for that guide.
- The validator fixture is named `SYNTHETIC_STATIC_VERIFICATION` and its test is named `test_b3_static_guide_validator_synthetic_fixture`. The fixture is used only for synthetic validator checks, not for candidate-guide validation.
- The acceptance rule requires 83 source tests with zero skips. It requires 83 discovered installed tests with 82 passes and one named skip. An installed result must report that skip rather than claim 83 passes.
- The B4 disposition records CHANGES_REQUESTED and supersession by B5. The B5 independent review returned CLEARED for manifest `61a5f9848f55824c9f6ab43faf8ef3b83be08308b8755de9fb211d552801c579`. That verdict did not approve publication or live installation.

## Round-B4 portability addendum

This section is historical. The B4 fallback was rejected by independent review because it validated a constant instead of the candidate guide.

No test result is recorded in this addendum. The historical B4 commands, exit codes, counts and output hashes live in `evidence/round-b4-run-summary.json` and `evidence/final-evidence-index-b4.json`.

## Earlier feature history

Round B added structured `Next steps` and `What I need from you` sections. Round B2 added generated user instructions, STE counting checks and URL handling. Round B3 made this document a static evidence guide. These changes remain in the candidate and are covered by the historical probes.

## Historical browser evidence

Earlier Chromium layout, DOM, contrast, overflow, screenshot and zoom measurements belong to the cleared 0.1.0 candidate and are labelled historical in `evidence/browser-evidence-disposition.json`. No fresh browser clearance is claimed for any round.

## Evidence limits

The following remain outside the evidence boundary:

- Manual controlled-dictionary review, technical-noun review, active voice, imperative mood, one topic per paragraph, one instruction per sentence and the remaining Issue 9 editorial checklist in `references/ste.md`.
- Unquoted multiword titles and proper nouns, unmatched quotation marks and single quotation marks that overlap apostrophes in the STE word counter, which need a manual decision.
- Real Hermes host themes, inline delivery visibility or real host delivery.
- Fresh browser rendering of the current template.
- Screen-reader behaviour.
- Physical iOS rendering.
- Physical Windows and PowerShell installation: not run, not tested, fixtures only.
- Performance profiling.
- Public GitHub hub installation and publication of `checkpoints`, which require separate approval.
- Real browser chrome zoom, which differs from the CSS zoom mechanism.
- Comparative model evals for the STE-aligned report contract, which remain deferred and unrun.
- Fresh independent review of this package rename, media and documentation candidate.
- Human acceptance of visibility, accuracy, usefulness and noise.
- Full ASD-STE100 dictionary, grammar or certification review. The package records not assessed and not claimed.
- The no-follow and directory-descriptor guarantees on hosts that do not provide those primitives.
- Filesystem races outside the synchronized post-validation evidence swap fixture and the covered pre-planted symlink cases.
- Live installation, publication or live profile changes, which remain unapproved. Isolated installation evidence is indexed externally.
- The test root override is `CHECKPOINTS_SKILL_ROOT`. The earlier unreleased override name is not retained.

The measurable claim remains fewer status-check interruptions without an increase in incorrect status claims. That claim needs real use and user feedback.

## Reproduce

From the skill directory:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 scripts/validate_package.py
PYTHONDONTWRITEBYTECODE=1 python3 scripts/test_render_checkpoint.py -v
```

From the package root:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 skills/productivity/checkpoints/scripts/validate_package.py --repo-root .
```

From the round working directory:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 probe_b.py
PYTHONDONTWRITEBYTECODE=1 python3 probe_b2.py
PYTHONDONTWRITEBYTECODE=1 python3 probe_b3.py
PYTHONDONTWRITEBYTECODE=1 python3 probe_b5.py
PYTHONDONTWRITEBYTECODE=1 python3 check_b.py
PYTHONDONTWRITEBYTECODE=1 python3 check_b2.py
PYTHONDONTWRITEBYTECODE=1 python3 check_b4.py
PYTHONDONTWRITEBYTECODE=1 python3 check_dispositions.py --final
PYTHONDONTWRITEBYTECODE=1 python3 check_preservation.py evidence/round-b5-preservation.json
PYTHONDONTWRITEBYTECODE=1 python3 verify_manifest.py
PYTHONDONTWRITEBYTECODE=1 python3 verify_binding.py
PYTHONDONTWRITEBYTECODE=1 python3 audit_b5_order.py
PYTHONDONTWRITEBYTECODE=1 python3 verify_final_index.py
```

The B5 `MANIFEST.json` bound the exact 12-file package path set and hashes plus `evidence/round-b5/local-summary-1.json` and `evidence/round-b5/final-checks-1.json`. Those verification outputs and diffs are historical and are indexed by `evidence/round-b5-run-summary.json` and `evidence/final-evidence-index-b5.json`. The current checkpoints candidate rebuilds the manifest for the complete renamed inventory and binds `evidence/checkpoints-rename/local-summary.json` and `evidence/checkpoints-rename/final-checks.json`.

## Media release candidate addendum

Candidate: `checkpoints` 0.2.0 with Anomaly/Blood-styled media and `checkpoints` install paths. Licence: MIT.

### Acceptance states

| Acceptance state | Status | Basis |
| --- | --- | --- |
| Technical checks | Recorded externally | Historical B5 code evidence is separated above. Current rename tests, Blood-3 media composition, Chromium and contact-sheet readbacks are indexed in the release PR |
| Independent review | Bound to each candidate | Earlier B5 and media verdicts do not cover this candidate. A fresh verdict must name the exact new manifest and tree in the release PR |
| Human acceptance | Pending | Visibility, accuracy, usefulness and noise still need the user's own verdict in real use |
| Public GitHub install | Unverified | The repository exists, but no public hub installation is claimed |

### Media inventory

The candidate restyles ten PNG files under `media/` and updates `media/README.md`. The release manifest covers those files and the corrected documentation. The media guide lists every image hash, the carousel order and the evidence limits.

### Current media evidence

- `compose-verification-blood-3.json`, SHA-256 `3430f68bbd5e0a7b90b6d08bb56b5f3ab7619610fccd0e045fd21967a808edc2`, records eight compositions with visible copy, renderer and template unchanged.
- `verify-media-report-blood-3.json`, SHA-256 `d9f1c3f80b754fc34531ceae703d97ab2ec55a063c0052ce97de2cb01fc8521f`, records eight passing Chromium checks.
- `spacing-after.json`, SHA-256 `fbfc39588f58ef5703517e3b55e8abfa3df5d3c221de423366498fc3035985b1`, records the 10px footer gap and unchanged disclosure position.
- `contact-sheets-self-test.json`, SHA-256 `a2d4259eca0283082e389f5ecba27f5fccde03ad62e2ee7a459e24c59ad51097`, records one positive and two negative fixtures.
- `contact-sheets.json`, SHA-256 `0b54d156e3fe31cf2d8c4dc312255d6c305d4cd571903670cf8ec2d0c76363a2`, records both contact-sheet readbacks.

These are local evidence entry points, not independent clearance.

### Repository status

The public repository is `https://github.com/mikejaydavies/checkpoints`. A branch, push, pull request, merge, tag and GitHub release remain separate decisions. No tag or release is created by this document.

### Additional evidence limits

Actual X feed cropping, physical phones, screen readers, performance profiling, real host themes and human acceptance remain unverified. Hashes and micro-labels are intended for expand-to-read viewing. The local evidence pack is not included in the public images.
