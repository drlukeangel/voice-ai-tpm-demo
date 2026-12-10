# FieldVoice: hands-free work order logging (mock project)

> **This is a mock project built for an interview demo.** The company, team, numbers and meetings are all made up. Nothing here comes from a real employer or customer.

![FieldVoice flow: speak an update, transcribe locally with Whisper, process it through Python and Claude Sonnet using a reusable skill, optionally review and approve, update GitHub tasks, roadmap, risks and Markdown reports, then hear a local Piper summary and ask follow-up questions.](docs/assets/fieldvoice-flow.png)

**Say it. Track it. Hear it back.** Whisper and Piper run locally; Claude and
GitHub use your authenticated CLIs. Weekly reports are generated when requested
for standups, or as part of weekly-sync processing.

## What this repo shows

How I run a program with an AI assistant in the loop:

1. Meeting notes land in `docs/meetings/` as plain Markdown, the way they get typed during the meeting.
2. A Claude Code skill (`.claude/skills/meeting-to-issues/`) reads the newest note and turns it into GitHub issues: action items with owners, decisions, and risks, each linked back to the note.
3. The same skill writes the weekly status report in `docs/status/` from the notes plus the live issue board.

The newest meeting note (`2026-12-07-weekly-sync.md`) is intentionally unprocessed so the workflow can be run live.

## Mock spec

### Problem

Field technicians close out work orders on a phone or rugged handheld at the end of a job. They are often wearing gloves, standing on a ladder, or next to a running generator. Typing the notes takes 6 to 10 minutes per job, so notes get done late, in batches, or not at all. Dispatch and billing then work from incomplete records.

### Users

- **Field technicians** (primary): log the job by voice with push-to-talk, confirm, move on.
- **Dispatchers**: see job status and notes in near real time.
- **Field ops supervisors**: review quality of notes and flag rework.

### What we are building

Push-to-talk voice capture on the handheld. The tech says what they did ("replaced the compressor relay, unit is back online, customer signed"), the app turns it into structured work order fields (status, parts used, labor time, notes), reads back a short confirmation, and syncs to the work order system.

- Hybrid speech recognition: on-device for short command words, cloud for free-text notes when signal allows.
- PII redaction before anything is stored.
- Works offline and syncs when coverage returns.

### Success metrics (pilot)

| Metric | Baseline | Pilot target |
| --- | --- | --- |
| Time to close a work order | 8 min | under 3 min |
| Work orders closed same day | 61% | 90% |
| Field accuracy after tech confirmation | n/a | 95% |
| Word accuracy in loud environments (noise band 3) | n/a | 90% |
| Voice to confirmation latency, p90 | n/a | under 1.5 s |
| Tech adoption after 4 weeks | n/a | 70% of eligible jobs |

### Out of scope for the pilot

- Always-listening or wake-word capture
- Languages other than US English
- Voice biometrics or speaker identification
- Changes to the back-office work order system beyond the field mapping
- Customer-facing voice features

### Pilot plan

- 40 technicians at one Midwest depot, 45 handhelds (5 spares)
- Go / no-go gate: Jan 11, 2027

## Team (made up)

| Name | Role |
| --- | --- |
| Luke | Technical Program Manager |
| Maya | Product Manager |
| Dev | Speech / ML lead |
| Priya | Mobile engineering lead |
| Ren | Backend and integrations |
| Hannah | Security and privacy |
| Carlos | Field operations SME |
| Tom | QA |

## Repo layout

```
docs/meetings/   meeting notes, one file per meeting
docs/status/     weekly status reports
.claude/skills/  the meeting-to-issues skill
scripts/         setup and demo reset helpers
DEMO.md          run-through for the live demo
```

## Voice standup (optional, runs locally)

`scripts/voice_standup.py` records a spoken standup, transcribes it on your own GPU with Whisper, saves it as a dated note in `docs/meetings`, and runs Claude Code headless with the meeting-to-issues skill. Speech to text and text to speech run locally for free. The only paid piece is your normal Claude usage.

```
your voice -> faster-whisper (local GPU) -> docs/meetings/<date>-daily-standup.md
           -> claude -p + meeting-to-issues skill -> GitHub issues
           -> Piper (local, optional) reads the summary back
```

### Setup on Windows (PowerShell, one time)

Install Python 3.10+, Git, the GitHub CLI (`gh`), Claude Code (`claude`), and the
NVIDIA driver if you have an NVIDIA GPU. These are not installed by pip.
Without a GPU, Whisper falls back to CPU.

#### 1. Sign in to GitHub and Claude before launching the demo

Run these interactively in PowerShell and complete the sign-in prompts:

```powershell
# GitHub account for issues, project updates, and HTTPS Git pushes.
gh auth login --hostname github.com --git-protocol https --scopes project
gh auth setup-git --hostname github.com
gh auth status --active --hostname github.com

# Claude account/provider access for the headless Claude Code process.
claude auth login
claude auth status
```

For the normal Claude account login, use `claude auth login` above. If you use
an API-key or other supported provider configuration instead, configure and
verify that access in Claude Code before running this script. Signing into a
website alone does not configure the CLI. You can launch `claude` interactively
to confirm it works, then exit it before starting the voice demo.

**The demo assumes the CLIs are already authenticated.** Python launches the
installed `claude` command; the workflow uses `gh` and `git` for GitHub operations.
These processes inherit your terminal environment and existing CLI configuration.
The Python script does not store passwords/tokens, sign you in, switch accounts,
or isolate account access. Claude authentication and GitHub authentication are
separate; use the status commands above to verify the intended accounts. If you
have multiple GitHub accounts, `gh auth switch` selects the active one.

The GitHub account needs write access to the target repository and its Project;
the `project` scope enables Project operations for the normal GitHub CLI login.
The supplied helpers target this demo's repository and Project 6. Public access
lets others read them, but does not grant permission to edit them. When adapting
the demo to your own repository/project, update those targets and authenticate
with an account that can modify them.

The commands above configure HTTPS Git authentication through `gh`. If your
remote uses SSH instead, configure its SSH key separately. Git's commit name and
email identify the author; they are not login credentials. Keep authentication
in your CLI/provider configuration, not in meeting notes or repository files.

#### 2. Install the Python dependencies

Install the Python packages, including the CUDA libraries Whisper uses:

```powershell
cd E:\dev\Motorola
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

The first use of each Whisper model downloads its weights; later runs reuse the
local cache. Install packages into the same Python environment used to launch
the script. On the already-configured demo machine, skip setup and use the run
commands below.

The script adds the pip-installed CUDA libraries to the DLL path on Windows, so no PATH edits are needed.

Optional local read-back uses Piper. The configured demo voice is **Ryan High**.
For a fresh environment, install Piper and download that voice:

```powershell
python -m pip install piper-tts
python -m piper_tts.download_voices en_US-ryan-high --data-dir "$env:LOCALAPPDATA\FieldVoice\voices"
$env:PIPER_MODEL = "$env:LOCALAPPDATA\FieldVoice\voices\en_US-ryan-high.onnx"
[Environment]::SetEnvironmentVariable('PIPER_MODEL', $env:PIPER_MODEL, 'User')
```

Keep the `.onnx` and matching `.onnx.json` together. The script finds Piper through
PATH or the installed Python module. If the terminal has no `PIPER_MODEL`, it reads
the persistent Windows user setting directly. An explicit terminal value takes
priority; remove a stale override with `Remove-Item Env:PIPER_MODEL` to use the
saved selection. Whisper transcription and Piper synthesis are local; Claude and
GitHub operations use remote services.

### Run it

Open PowerShell in the repository:

```powershell
cd E:\dev\Motorola
```

Choose a Whisper model. All three examples include spoken read-back and the
interactive approval step:

```powershell
python scripts\voice_standup.py --model small --plan-first --speak
python scripts\voice_standup.py --model medium --plan-first --speak
python scripts\voice_standup.py --model large-v3 --plan-first --speak
```

| Model | When to use it |
| --- | --- |
| `small` | Faster transcription and lower memory use; check names, dates, and noisy speech carefully. Spell it `small`, not `samll`. |
| `medium` | An intermediate model size to compare against your recordings. |
| `large-v3` | The demo's default model when `WHISPER_MODEL` is unset; prioritize transcription accuracy over speed/memory. |

Changing Whisper models affects transcription, not Claude's planning or GitHub
updates. Exact timings depend on the machine, audio, and model cache.
The script explicitly selects **Claude Sonnet** using the Claude CLI's `sonnet`
alias on both initial and resumed turns. This overrides the CLI's default model
for this workflow; the script's own `--model` argument still selects only Whisper.

Speak the standup, then **press Enter to stop recording**. Include
**"Update this week's status report too"** if you want a report: standups otherwise
skip weekly report generation. The complete read-aloud text is in
[scripts/sample-standup.md](scripts/sample-standup.md).

The initial saved note contains the raw transcript. After approved processing,
Claude organizes the readable updates by owner, followed by created/updated issue
links, with the original transcript preserved at the bottom. Unowned work stays
unassigned; a no-update standup gets a general update instead of invented tasks.
`--no-claude` leaves the raw transcript note as-is.

After the plan is displayed and read aloud, wait for `You:` and type your reply.
Each reply continues the same Claude session; entering this mode does not approve
issue creation. You can ask for the existing weekly status report here, for example:
"Write the weekly status report using the existing template. Do not create issues."
Blank replies are ignored. Type **`quit`** or **`exit`** and press Enter to finish.
Then wait for the reset checkpoint to save and the PowerShell prompt to return.
Do not press Ctrl+C during that final save; it can interrupt the GitHub snapshot.
With `--speak`, each successful reply's summary is read aloud. The script prints
a `claude --resume <session-id>` command for returning to the conversation later.

To request execution without the initial approval pause:

```powershell
python scripts\voice_standup.py --model small --speak
```

Omit "Show me the plan first" from the spoken text in this mode. The saved sample
may request a plan depending on its wording. Claude may still ask about ambiguous
details. Both modes now keep the same conversation open after the response.
At `You (follow-up, or quit/exit to finish):`, type another message to ask a
question or request a change, or type `quit` and press Enter to finish.
`--plan-first` controls initial approval, not whether follow-ups are available.

After you type `quit`, the script prints `Saving reset checkpoint from GitHub`.
It is finishing a network read, not waiting for an exit command. It then prints
`Reset checkpoint saved` and `Done. Returning to the terminal.` and exits
automatically. If you interrupt that save, it now exits without a traceback and
shows `python scripts/demo_state.py finish` to complete the checkpoint before
editing files or resetting. This recovery command does not rerun the meeting.

Reuse a recording or bypass the microphone and Whisper entirely:

```powershell
# Replace the example path with the exact path printed after "Saved audio to".
python scripts\voice_standup.py --audio "C:\path\to\standup.wav" --model small --plan-first --speak

# Rehearse using the saved sample text.
python scripts\voice_standup.py --text scripts\sample-standup.md --plan-first --speak

# Transcribe and save a note only, without invoking Claude or changing GitHub.
python scripts\voice_standup.py --audio "C:\path\to\standup.wav" --model small --no-claude
```

Approved meeting workflows publish **all repository changes** with `git add -A`,
a commit when needed, and ordinary `git push`. Gitignore still excludes recordings,
voices, and virtual environments. Plan-first waits for execution approval; it does
not ask for a second publishing approval. Missing remote/upstream settings and
commit/push failures are reported without claiming success.

### Release roadmap

[Monthly Roadmap](https://github.com/users/drlukeangel/projects/6/views/1) excludes
risk-labeled issues. [Monthly Risks](https://github.com/users/drlukeangel/projects/6/views/4)
shows only risks. Both saved views use monthly date bars and release grouping.
The project groups work into `v0.1 - Pilot foundation` and `v0.2 - Demo readiness`.
The second increment includes privacy review (#7), redaction (#15), devices (#16),
adoption/briefing (#17/#18), training (#19), and the logged pilot gate (#20), plus
newly approved demo tasks. Demo readiness targets Dec 22, 2026 before the Jan 11,
2027 pilot gate. These are planning groups, not shipped GitHub Releases or tags.

All 20 existing items have Gantt ranges. The six explicit due dates on #1, #2, #3,
#6, #9, and #13 are preserved. Other ranges are an authorized **proposed demo
schedule**, not historical actuals: source meeting dates anchor starts, privacy
review targets Dec 11, redaction/training Dec 18, adoption Dec 21, and the pilot
gate is Jan 11. The #20 issue is closed because the decision was logged, not because
the future pilot gate has already passed. Historical notes and issue bodies are unchanged.

The skill runs `scripts/project_sync.py` after creating/updating issues. New tasks
use their meeting date as a planned Start date and their explicit due date as
Target date. These are real Project fields. Missing deadlines stay unscheduled.
Existing issues keep their release/dates when their status changes to Done.

### Repeat the demo

Before a Claude-enabled voice run, the script saves the current non-ignored file
contents, issue contents/comments, and roadmap fields locally under `.git`.
Existing local work is included in this baseline; starting another run keeps the
same baseline until reset succeeds. Recordings remain ignored and are preserved.

After finishing the conversation with `quit` and waiting for PowerShell to
return, preview the reset (optional):

```powershell
cd E:\dev\Motorola
.\scripts\reset-demo.ps1 -DryRun
```

Run the actual reset:

```powershell
cd E:\dev\Motorola
.\scripts\reset-demo.ps1
```

Wait for the success message and the PowerShell prompt before starting another
recording. The next Claude-enabled run captures a fresh baseline automatically.

Reset deletes the issues created during the recorded demo and their project cards,
restores pre-existing issue contents/state/comments and roadmap fields, and restores
the baseline files with a new commit and normal `git push`. It does not rewrite
history or reset issue numbers. Work added after the final checkpoint stops reset
for review rather than being discarded. GitHub and Git are not one transaction:
on a failure, the baseline is retained and the error must be resolved before retry.
Baseline file contents are restored, not the original staged/unstaged arrangement.

If you see "Files changed after the demo checkpoint," stop and preserve/review
those newer edits before retrying. Committing them alone does not update the
saved baseline. If there is no saved baseline, the helper stops without resetting
anything. Do not delete the checkpoint or force-push to bypass these checks.

The baseline starts with your next run of the updated script. It cannot retroactively
undo older demos that ran before baseline capture was added. Do not delete original
issues/comments or project cards during a demo; their original identities cannot
be recreated by GitHub.

Example spoken update for this mock demo:

> Finance approved the 45 handhelds, so issue 16 is done and can close.
> Carlos completed the union steward briefing, so issue 18 is done and can close.
> Luke will finish the microphone checklist by December 21, 2026.
> Tom will test the spoken summary by December 22, 2026.
> Update existing risk issue 5 from last week's notes: noisy depot audio could
> cause spoken summaries to miss owners or deadlines. The impact remains high
> and the trend is flat because we have no new test results. Tom's December 22
> summary test will include three noisy samples, and we will review extracted
> fields before approval.
> There is also a new medium-impact risk: relying on a single headset model could
> block the demo if it is incompatible with the handheld or unreliable. Luke owns
> the mitigation: as part of the December 21 checklist, arrange evaluation of two
> different headset models so we have an alternative, not two units of one model.
> Luke owns the new risk; set its review date to December 21, 2026.
> Add the two tasks and the new risk to the next release roadmap and write the weekly status
> report using the existing template. Show me the plan first.

At `You:`, approve the plan when ready. The approved workflow also commits and
pushes all repository changes. After reset, the same mock update can be used again.
