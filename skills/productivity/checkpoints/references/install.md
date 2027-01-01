# Install checkpoints

Review the source before installing it. Hermes scans hub installs, but a scan does not replace reading the skill and its scripts.

## Local folder

POSIX shells on Linux and macOS copy the folder into the active Hermes home:

```bash
cp -a skills/productivity/checkpoints "$HOME/.hermes/skills/productivity/"
HERMES_HOME="$HOME/.hermes" hermes skills list --source local
```

If `HERMES_HOME` is already set, copy into that home instead of assuming `$HOME/.hermes`. Create the category directory first when it does not exist.

## Windows PowerShell

Windows uses PowerShell with the same folder layout:

```powershell
$hermesHome = Join-Path $env:USERPROFILE ".hermes"
$destination = Join-Path $hermesHome "skills\productivity"
New-Item -ItemType Directory -Force -Path $destination | Out-Null
Copy-Item -Recurse -Force "skills\productivity\checkpoints" $destination
$env:HERMES_HOME = $hermesHome
hermes skills list --source local
```

If `HERMES_HOME` points to another Hermes home, set `$hermesHome` to that path before copying. Create the category directory first when it does not exist.

## Public GitHub

The repository is public at `https://github.com/mikejaydavies/checkpoints`. The intended install form is:

```bash
hermes skills install mikejaydavies/checkpoints/skills/productivity/checkpoints
```

Public hub installation is unverified. Publication and live installation require separate approval.

Hermes copies `SKILL.md` and the support files it references. Keep `templates/summary.html`, `scripts/render_checkpoint.py`, `references/license.md` and `references/ste.md` with the skill. The licence travels inside the skill so a hub install retains it. The STE-aligned style profile in `references/ste.md` records the local rule checks and the manual review limits.

## Verify the install

Run these commands from the installed skill directory. On Linux and macOS:

```bash
python3 scripts/validate_package.py
python3 scripts/test_render_checkpoint.py -v
HERMES_HOME="$HOME/.hermes" hermes skills list --source local
```

On Windows:

```powershell
python scripts\validate_package.py
python scripts\test_render_checkpoint.py -v
hermes skills list --source local
```

Use the actual active `HERMES_HOME` in the last command when it differs. Start a new session before relying on the skill index or slash command. Set `CHECKPOINTS_SKILL_ROOT` to override the skill root when running the tests from another checkout.

A repository-layout run reads `VERIFICATION.md` and runs all 83 tests with no skips. A skill-only install does not include that root document, so `test_b3_repository_guide_has_no_anticipatory_results` reports one explicit skip with the reason `repository guide is not installed with the skill folder`. The acceptance rule for that layout is 83 discovered tests, 82 passes and one named skip. `test_b3_static_guide_validator_synthetic_fixture` still exercises the validator with its clearly named synthetic fixture. Never replace the skip with a constant that claims to be the candidate guide.

## First use

Ask for milestone updates explicitly:

```text
Use checkpoints for this multi-step task. Put evidence in the approved task directory and give me a plain-text fallback with each card.
```

For version 0.2.0, declare the next one or two checkpoints with `--next-step TARGET SUMMARY` and any user actions with `--user-input TARGET KIND TEXT`, where KIND is prompt, file or response. The card turns each user-input entry into a clear instruction sentence, checks every generated request under STE rule 5.1 and shows no extra stage or kind words in the What I need from you list. The STE-aligned profile in `references/ste.md` records rule 4.5, the GR-1 to GR-8 topics and the manual review limits.

Installation does not approve external messages, file writes outside the chosen evidence root, cron jobs or production changes.
