---
name: meeting-to-issues
description: Turn the newest unprocessed meeting note in docs/meetings into GitHub issues (action items, decisions, risks) linked back to the note, update issues the note says are done, then write the next weekly status report in docs/status. Use when asked to process meeting notes, create issues from a meeting, or write the weekly status.
---

# Meeting notes to issues and weekly status

You are helping a TPM run the FieldVoice program (a mock project). Meeting notes are messy, typed or transcribed live. Your job is to turn them into tracked work and a status report a director can read in two minutes.

## 1. Find the note

- If the user named a file, use it.
- Otherwise list `docs/meetings/*.md` and pick the newest file whose front matter has `processed: false`.
- If none are unprocessed, say so and stop.
- Before editing, inspect `git status --short`, `git diff`, and `git diff --cached`.
  The approved workflow publishes the whole repository, including existing local
  changes, while respecting `.gitignore`. Do not discard any existing work.
- Voice standup saves a pre-demo baseline automatically. If running this skill
  directly, run `python scripts/demo_state.py begin` before any writes. Reuse an
  existing baseline so multiple turns/runs can be reset to the same starting point.
  Stop if baseline creation fails; do not proceed with mutations without it.

## 2. Extract

Read the whole note. Build four lists:

- **Action items**: a task with an owner. Owner is a first name from the note. Capture the due date if one is given (`by 12/14`). If something clearly needs doing but nobody owns it, list it as **Unowned** and flag it. Never invent an owner.
- **Decisions**: anything marked DECISION, or where the note says the group agreed.
- **Risks**: anything that threatens scope, date, quality, adoption or compliance. Give each a High / Med / Low impact with a one-line reason.
- **Updates to existing issues**: lines that reference an existing issue number (`#16 can close`, `(#13)`). Note whether it is done, progressing or blocked.

Also check for duplicates: run `gh issue list --state open --limit 100 --json number,title,labels` and do not create an issue that already exists. Comment on the existing one instead.

## 3. Show the plan before writing

Print one short table per list (title, owner, due, labels). Then ask: "Create these issues?" Wait for a yes, unless the user already said to go ahead without asking.

Include the proposed local note/report paths and say that ALL repository changes
will be committed and pushed at the end with `git add -A`, commit, and `git push`. In plan-first mode, explain or revise the
plan until execution is explicitly approved. A question, blank reply, or entering
follow-up mode is not approval. Do not modify issues or files, commit, or push while
only planning. If the user requests only a report, skip issue mutations and do not
mark issue processing complete. Honor requests to keep files local or not push.

## 4. Create the issues

Make sure the labels exist (safe to rerun):

```bash
gh label create action-item --color 1D76DB --description "Action item from a meeting" --force
gh label create decision    --color 5319E7 --description "Decision log"               --force
gh label create risk        --color D93F0B --description "Program risk"               --force
gh label create unowned     --color FBCA04 --description "Needs an owner"             --force
gh label create "meeting:YYYY-MM-DD" --color C5DEF5 --description "Source meeting" --force
```

Then for each item, use `gh issue create`. Title formats:

- Action item: `[Owner] Verb phrase` (for example `[Dev] Test two noise-cancelling headsets on band 3 audio`)
- Decision: `Decision: what was decided`
- Risk: `Risk: what could go wrong`
- Unowned: `[Unowned] What needs doing`, add the `unowned` label

Body template:

```markdown
**Owner:** Dev
**Due:** 2026-12-14
**Source:** [docs/meetings/<file>](../blob/main/docs/meetings/<file>) (<meeting title>, <date>)

<two or three sentences of context from the note, in plain words>
```

For a risk, add `**Impact:**` and `**Mitigation:**` lines. Labels: the type label plus `meeting:<date>`.

Decisions are a log, so close them right after creating:
`gh issue close <n> --comment "Logged as a decision in <meeting>."`

For updates to existing issues, add a comment with what the note says (`gh issue comment <n> --body "..."`). Close the issue only if the note says it is done.

### Add issues to the release roadmap and set real date fields

Use the existing project https://github.com/users/drlukeangel/projects/6/views/1.
Monthly Roadmap excludes `risk`; Monthly Risks at
https://github.com/users/drlukeangel/projects/6/views/4 includes only `risk`.
The issue's label determines which saved monthly view displays it.
After each newly created issue (including decisions after closing them), run:

```bash
python scripts/project_sync.py --issue <number> --new --meeting-date <YYYY-MM-DD>
```

The helper adds the issue to Project 6, sets Release to `v0.2 - Demo readiness`,
sets Start date to the meeting date as a **planned-start convention**, and sets
Target date from the issue body's explicit `**Due:** YYYY-MM-DD`. These are actual
project fields, not just description text. Do not invent due dates. Undated work
stays without a Target date and must be called out as unscheduled.

After updating/closing an existing issue, run
`python scripts/project_sync.py --issue <number>` to reflect Done/Todo while
preserving its existing release and date fields. A sync failure does not undo
issue creation: report it and retry sync, never create a duplicate issue.

`v0.1 - Pilot foundation` contains core ASR, accuracy, latency, and original
pilot decisions. `v0.2 - Demo readiness` also includes existing privacy review,
redaction, devices, adoption, training, and the logged pilot gate. These are planning
groups, not shipped releases. New demo tasks
belong to `v0.2 - Demo readiness`, planned for Dec 22, 2026, ahead of the Jan 11,
2027 pilot gate. For the agreed demo script, Luke's microphone checklist is due
Dec 21 and Tom's spoken-summary test Dec 22. Use the spoken note's actual dates;
do not rewrite historical meeting notes or publish GitHub Releases/tags.

## 5. Mark the note processed

In the note's front matter set `processed: true`. Append:

```markdown
## Issues created
- #21 <title>
- ...
```

## 6. Write the weekly status report

Skip this step for a note with `type: standup` unless the user asks for a status report. Standups feed the board; the weekly sync feeds the report.

- File name: `docs/status/<Friday after the meeting>-week-<NN>.md`, where NN is one more than the latest report in `docs/status`.
- Follow `.claude/skills/meeting-to-issues/status-template.md` exactly.
- Pull open risks from the board: `gh issue list --label risk --state open --json number,title,body`.
- Read the previous report and set each risk's Trend (up, flat, down, new) by comparing.
- For an existing risk, include its original meeting date/link in the Risk cell
  and distinguish planned mitigation from measured progress. The mock risk #5
  originated Nov 9, was reassessed Nov 30, and is High/flat in the Dec 4 report.
  A new test plan alone does not prove improvement. A distinct new hardware
  compatibility/single-model dependency risk is not the same as ambient-noise
  accuracy; deduplicate by substance and mark genuinely new risks as new.
- Overall status rule: RED if any milestone date is now unreachable without a scope or date change. YELLOW if a milestone is at risk or a High risk trended up. Otherwise GREEN. State the reason in the first summary line.
- Summary is three lines for a director. Lead with what changed and what you need from them.
- Put unowned items and anything waiting on another team under "Asks and help needed".
- Plain language. No em dashes. No jargon a director would have to ask about.

## 7. Commit all repository changes and push

After approved execution, publish the entire repository, not just generated notes
and reports. The user explicitly wants all local changes included. Do not ask for
another approval when execution was already approved. Honor an explicit request
to keep work local or not push.

1. Review `git status --short`, `git diff`, and `git diff --cached`. Run
   `git add -A` from the repository root. This includes tracked changes and
   non-ignored new files, while respecting `.gitignore`.
2. Review `git diff --cached`. If changes are staged, run
   `git commit -m "Update FieldVoice demo from meeting <date>"`.
   If nothing changed, skip the commit; do not create an empty one.
3. Run ordinary `git push` (also when there was no new commit, so pending commits
   can be published). Never force-push, amend, reset, or rebase to make it succeed.
   If the commit fails, stop before pushing. If a remote/upstream is missing or
   push fails, leave local work intact and report the exact error; do not claim
   publication succeeded or silently invent remote/upstream settings.
4. Show `git log -1 --oneline` and `git status --short --branch`. Say whether the
   commit and push actually succeeded. GitHub issues are already remote; Git push
   publishes the repository files.
5. Run `python scripts/demo_state.py finish` to checkpoint the demo for reset,
   including after partial execution or publication failure. Never run the reset
   helper unless the user explicitly requests resetting the demo.
   Also checkpoint approved local-only work when the user requested no push.

## 8. Wrap up

Show the user:
- the issue numbers created and updated
- the new status file path
- whether files were only proposed, saved locally, committed, or successfully pushed
- the commit ID and any publication error or reason publication was skipped
- `git status`
