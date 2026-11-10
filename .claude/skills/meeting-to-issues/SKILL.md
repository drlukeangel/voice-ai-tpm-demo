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

## 2. Extract

Read the whole note. Build four lists:

- **Action items**: a task with an owner. Owner is a first name from the note. Capture the due date if one is given (`by 12/14`). If something clearly needs doing but nobody owns it, list it as **Unowned** and flag it. Never invent an owner.
- **Decisions**: anything marked DECISION, or where the note says the group agreed.
- **Risks**: anything that threatens scope, date, quality, adoption or compliance. Give each a High / Med / Low impact with a one-line reason.
- **Updates to existing issues**: lines that reference an existing issue number (`#16 can close`, `(#13)`). Note whether it is done, progressing or blocked.

Also check for duplicates: run `gh issue list --state open --limit 100 --json number,title,labels` and do not create an issue that already exists. Comment on the existing one instead.

## 3. Show the plan before writing

Print one short table per list (title, owner, due, labels). Then ask: "Create these issues?" Wait for a yes, unless the user already said to go ahead without asking.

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
- Overall status rule: RED if any milestone date is now unreachable without a scope or date change. YELLOW if a milestone is at risk or a High risk trended up. Otherwise GREEN. State the reason in the first summary line.
- Summary is three lines for a director. Lead with what changed and what you need from them.
- Put unowned items and anything waiting on another team under "Asks and help needed".
- Plain language. No em dashes. No jargon a director would have to ask about.

## 7. Wrap up

Show the user:
- the issue numbers created and updated
- the new status file path
- `git status`

Do not commit or push. The TPM reviews the diff and commits.
