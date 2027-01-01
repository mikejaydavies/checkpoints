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

Keep `templates/summary.html`, `scripts/checkpoint_text.py`, `scripts/render_checkpoint.py`, both test files, `references/license.md` and `references/ste.md` with the skill. The licence travels inside the skill. The optional STE profile stays available for artefacts that explicitly request it.

## Verify the install

Run these commands from the installed skill directory. On Linux and macOS:

```bash
python3 scripts/validate_package.py
python3 scripts/test_render_checkpoint.py
python3 scripts/test_checkpoint_text.py
HERMES_HOME="$HOME/.hermes" hermes skills list --source local
```

On Windows:

```powershell
python scripts\validate_package.py
python scripts\test_render_checkpoint.py
python scripts\test_checkpoint_text.py
hermes skills list --source local
```

Use the actual active `HERMES_HOME` in the last command when it differs. Start a new session before relying on the skill index or slash command. Set `CHECKPOINTS_SKILL_ROOT` to override the skill root when running the tests from another checkout.

Repository and skill-only layouts report discovered, passed and skipped counts separately. A skill-only install does not include the root verification guide, so `test_b3_repository_guide_has_no_anticipatory_results` reports one explicit skip with the reason `repository guide is not installed with the skill folder`. Never replace that skip with a constant that claims to be the candidate guide.

## First use

For ordinary multi-step work, ask for plain-text checkpoints:

```text
Use checkpoints for this multi-step task. Put evidence in the approved task directory and use plain text unless I ask for a status card.
```

The default writer is `scripts/checkpoint_text.py`. It prints plain text and writes one Markdown evidence record. It does not call the HTML renderer. Raw HTML, Markdown links and backticks are escaped in both output forms.

When a status card is explicitly requested, use `scripts/render_checkpoint.py` and include a plain-text fallback. Add `--request-ste` only when STE is explicitly assigned to that artefact. Human blockers use the clarify card before any progress artefact.

Installation does not approve external messages, file writes outside the chosen evidence root, cron jobs or production changes.
