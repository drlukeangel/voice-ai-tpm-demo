# FieldVoice: hands-free work order logging (mock project)

> **This is a mock project built for an interview demo.** The company, team, numbers and meetings are all made up. Nothing here comes from a real employer or customer.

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

Not installed by pip, so set these up first: Python 3.10+, Git, the GitHub CLI (run `gh auth login`), Claude Code, and the NVIDIA driver if you have an NVIDIA GPU. Without a GPU, Whisper falls back to CPU.

Then one command installs every Python package, including the CUDA libraries Whisper uses:

```powershell
cd E:\Dev\Motorola\voice-ai-tpm-demo
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

The first run downloads the Whisper model (large-v3 is about 3 GB). Use `--model medium` or `--model small` on a smaller GPU.

The script adds the pip-installed CUDA libraries to the DLL path on Windows, so no PATH edits are needed.

Optional read-back with Piper: download the Piper Windows release and one English voice (`.onnx` plus its `.json`) into `voices\`, put `piper.exe` on PATH, then:

```powershell
$env:PIPER_MODEL = "E:\Dev\Motorola\voice-ai-tpm-demo\voices\en_US-lessac-medium.onnx"
```

### Run it

```powershell
python scripts\voice_standup.py                      # record, press Enter to stop
python scripts\voice_standup.py --plan-first         # show the plan, then type replies in this terminal
python scripts\voice_standup.py --speak              # read the summary back
python scripts\voice_standup.py --text scripts\sample-standup.txt   # no mic, no Whisper
```

For a spoken plan and an ongoing conversation:

```powershell
python scripts\voice_standup.py --model large-v3 --plan-first --speak
```

After the plan is displayed and read aloud, wait for `You:` and type your reply.
Each reply continues the same Claude session; entering this mode does not approve
issue creation. You can ask for the existing weekly status report here, for example:
"Write the weekly status report using the existing template. Do not create issues."
Blank replies are ignored. Type `quit` or `exit`, or press Ctrl+C, to finish.
With `--speak`, each successful reply's summary is read aloud. The script prints
a `claude --resume <session-id>` command for returning to the conversation later.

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

After finishing the conversation with `quit`, preview and then run the reset:

```powershell
.\scripts\reset-demo.ps1 -DryRun
.\scripts\reset-demo.ps1
```

Reset deletes the issues created during the recorded demo and their project cards,
restores pre-existing issue contents/state/comments and roadmap fields, and restores
the baseline files with a new commit and normal `git push`. It does not rewrite
history or reset issue numbers. Work added after the final checkpoint stops reset
for review rather than being discarded. GitHub and Git are not one transaction:
on a failure, the baseline is retained and the error must be resolved before retry.
Baseline file contents are restored, not the original staged/unstaged arrangement.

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
> Add the two tasks and the new risk to the next release roadmap and write the weekly status
> report using the existing template. Show me the plan first.

At `You:`, approve the plan when ready. The approved workflow also commits and
pushes all repository changes. After reset, the same mock update can be used again.
