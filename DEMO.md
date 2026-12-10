# Demo run-through (about 12 minutes)

Mock project. Say that up front, then keep moving.

## Before the call (15 minutes ahead)

```powershell
cd E:\dev\Motorola
git pull
gh auth status
claude --version
.\scripts\reset-demo.ps1        # only if you rehearsed
```

Open in this order, so you can tab between them:
1. VS Code (or Cursor) on the repo, with `docs/meetings/2026-12-07-weekly-sync.md` open
2. A terminal in the repo
3. The repo's **Issues** tab in the browser, filtered to open issues
4. `docs/status/2026-12-04-week-04.md` in a second editor tab

Backup if the live run stalls: `python scripts\voice_standup.py --text scripts\sample-standup.txt --plan-first --speak` works with no mic and no GPU transcription.

## 1. Set it up (1 minute)

> "Quick note before I share. This is a stand-in project because of confidentiality. I can't show Visa work, so I built a mock program that's close to the kind of thing you'd run here: a voice feature for field technicians. Everything in it is made up, but the workflow is exactly how I run my programs."

> "The idea is simple. Techs close out work orders by talking instead of typing. Push to talk, say what you did, it fills in the work order. The README has the one-page spec: problem, users, success metrics, out of scope."

Show `README.md` for about 20 seconds. Point at the success metrics table and the out-of-scope list.

## 2. Where the program lives (2 minutes)

> "Everything about the program lives in the repo, next to the code. Meeting notes, decisions, risks, status. Not in a slide deck somewhere."

Open `docs/meetings/`.

> "Every meeting gets a Markdown note. I type these live, so they're messy, that's fine. Kickoff, weekly syncs, and a risk review where we walked noise, latency and privacy."

Open the issues tab.

> "Each note becomes issues. Action items have an owner, decisions are logged and closed so we have a decision record, and risks stay open with an impact and a mitigation. Every issue links back to the meeting it came from, so six weeks later you can see why something was decided."

Click one decision issue, then one risk issue, to show the link back to the note.

## 3. The live part (5 minutes)

Open `docs/meetings/2026-12-07-weekly-sync.md`.

> "This is Monday's sync. I haven't processed it yet. A lot happened: accuracy in loud environments came in at 78 against a target of 90, latency is over budget on weak signal, legal changed the retention rule, and the device shipment slipped a week, which squeezes our go / no-go date."

> "Doing this by hand is about 45 minutes. Read the notes, write tickets, chase owners, update the status. Here's how I do it now."

In the terminal:

```powershell
claude
```

Then type:

```
process the newest meeting note
```

> "That's a Claude Code skill I wrote. It's just a Markdown file in the repo, so the whole team gets the same behavior and we can review changes to it like code."

Show `.claude/skills/meeting-to-issues/SKILL.md` while it reads.

When Claude shows the plan table:

> "First thing it does is show me the plan. I want a human in the loop before anything lands on the board. Notice it flagged the tech support item as unowned. Nobody owns that yet, and that's exactly the stuff that falls through the cracks in a real program."

> "It also caught that the finance approval is done, so it'll close that one instead of making a duplicate."

Say "yes" to create them. Flip to the Issues tab and refresh.

> "There they are. Owners, due dates, labels, and each one links back to Monday's note."

## 4. The status report (2 minutes)

Open the new file in `docs/status/` next to last week's.

> "Then it writes the weekly status. Same template every week, so leadership reads it in two minutes. It compared against last week, and the device slip against the January 11 gate is right at the top. The asks section has the two things I actually need help with: the vendor partial shipment and an owner for pilot support."

> "I still own the report. I read it, I fix the tone, I commit it. The AI does the transcription and the busywork. The judgment stays with me."

```powershell
git diff --stat
```

## 5. Optional: voice standup (1 to 2 minutes)

Only if there's time and they seem into it.

> "One more thing I've been playing with. For daily standups I don't even type. I record the standup, Whisper transcribes it locally on my GPU, and the same skill turns it into issues."

```powershell
python scripts\voice_standup.py --model large-v3 --plan-first --speak
```

### Sample standup text

Read [scripts/sample-standup.txt](scripts/sample-standup.txt) aloud. It contains the
complete mock update: close issues 16 and 18, add Luke's December 21 microphone
checklist and Tom's December 22 summary test, update existing risk 5 without
claiming measured improvement, and add the distinct single-headset-model risk
with two different models as mitigation. It also requests roadmap dates and a
weekly report. Use this after reset, not after processing the same update through
another demo path.

Press Enter to stop recording. Review the plan, then type your approval or
corrections at `You:`. After the approved work finishes, type `quit` and press
Enter. Wait for the final checkpoint to finish and PowerShell to return; do not
interrupt that save with Ctrl+C.

### Reset for another rehearsal

From `E:\dev\Motorola`, preview and then run:

```powershell
.\scripts\reset-demo.ps1 -DryRun
.\scripts\reset-demo.ps1
```

This deletes demo-created issues, restores baseline issue/file/project contents,
and pushes a normal restoration commit. Issue numbers and timeline history do
not rewind. If files were edited after the checkpoint, reset stops for review;
preserve those edits before retrying rather than forcing past the protection.

> "The speech to text runs on my machine, so nothing sensitive leaves the laptop until it's text I can see. That matters for a voice product too, and it's the same privacy question this mock program is wrestling with."

## 6. Close (30 seconds)

> "So that's the pattern. Notes in, tracked work and a status out, with me reviewing every step. On a real program this saves me a few hours a week, and more importantly nothing said in a meeting gets lost. Happy to go deeper on any part of it, the skill, how I'd run the pilot, or the risks."

## Likely follow-ups

- **"What if it gets something wrong?"** That's why I review the plan first. After approval, the workflow makes the changes and commits and pushes all repository changes; follow-up corrections can be requested in the same conversation.
- **"Does the team have to use Claude?"** No. The outputs are plain GitHub issues and Markdown. Anyone can read or edit them.
- **"How would this scale to a bigger program?"** One repo or folder per workstream, the same skill everywhere, and the status reports roll up into a program-level one.
- **"What about sensitive meetings?"** Those stay out of the repo, or I run the transcription locally like the standup script does.
