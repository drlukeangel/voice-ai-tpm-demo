---
name: meeting-to-issues
description: Turn the newest unprocessed meeting note in docs/meetings into GitHub issues (action items, decisions, risks) linked back to the note, update issues the note says are done, then write the next weekly status report in docs/status. Use when asked to process meeting notes, create issues from a meeting, or write the weekly status.
---

# Meeting notes to issues and weekly status

<!-- Demo walkthrough: the YAML header above identifies this skill and describes
when Claude should load it. The sections below are the workflow instructions.
These HTML comments explain the design for someone reading the source; Markdown
viewers hide them, but Claude can still see them when reading the raw file. -->

You are helping a TPM run the FieldVoice program (a mock project). Meeting notes are messy, typed or transcribed live. Your job is to turn them into tracked work and a status report a director can read in two minutes.

## Keep each turn focused

<!-- Purpose: reduce repeated discovery and avoid unsupported shell commands.
This section bounds the context Claude gathers and reuses fresh session evidence.
It exists to reduce latency without dropping approval, accuracy, or verification. -->

The voice demo uses a persisted Claude session. Reuse facts and successful tool
results already in that session; do not restart repository discovery for every
reply. Refresh live state when it could affect an action (especially after a
delay or before retrying a partially failed mutation).

- A named meeting file is the only note to process. Do not read other unprocessed
  rehearsals or ask whether to process them. For a requested weekly report, read
  the template, latest report, and only historical notes needed to support risk
  origins or milestone context. Those notes are context, not extra work to execute.
- Gather independent reads together when possible: the named note, Git status
  and diffs, the issue list below, and report context if requested. Fetch issue
  bodies in the initial list, rather than listing titles and then fetching every
  issue separately. Read comments only when the latest update is needed to resolve
  a conflict, a duplicate, or a risk trend.
- Use native Read/Glob/Grep for files. Use simple Bash commands that start with
  the allowed command, such as `gh issue list` or `git status`. The runner already
  sets the repository working directory. Avoid shell loops, variable expansion,
  nested commands, `cd` prefixes, and decorative `echo` chains: they can trigger
  approval checks that a headless turn cannot answer. After a rejected read,
  switch to the supported simple command; do not repeat equivalent rejected forms.
- Do not inspect Git history, tags, old reset commits, checkpoint JSON, or helper
  source merely to plan a normal standup. Use the documented helpers. Investigate
  those internals only when a real failure or conflicting evidence requires it.
- Present one compact plan and collect genuine ambiguities in one question set.
  If the user already specified owners, dates, report generation, and scope, use
  that information rather than asking again. Do not guess missing facts for speed.
- Keep the human approval gate, source links, duplicate checks, risk comparison,
  real roadmap dates, and publication verification. Never trade these for speed.

## 1. Find the note

<!-- Purpose: choose one source of truth before interpreting the meeting.
A named file wins; otherwise the processed flag identifies pending work.
Git inspection protects existing work, and baseline capture makes the demo
repeatable. No source note or failed baseline means there is no safe next step. -->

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

<!-- Purpose: translate conversation into four kinds of tracked work: tasks,
decisions, risks, and updates. Owners and dates come from evidence, not guesses.
The live issue lookup catches duplicates and distinguishes creating new work
from updating work that already exists. This stage gathers facts; it does not write. -->

Read the whole note. Build four lists:

- **Action items**: a task with an owner. Owner is a first name from the note. Capture the due date if one is given (`by 12/14`). If something clearly needs doing but nobody owns it, list it as **Unowned** and flag it. Never invent an owner.
- **Decisions**: anything marked DECISION, or where the note says the group agreed.
- **Risks**: anything that threatens scope, date, quality, adoption or compliance. Give each a High / Med / Low impact with a one-line reason.
- **Updates to existing issues**: lines that reference an existing issue number (`#16 can close`, `(#13)`). Note whether it is done, progressing or blocked.

Fetch board data if it is not already available and fresh in this session:

```bash
gh issue list --state all --limit 100 --json number,title,body,labels,state
```

Use that result for duplicate checks, referenced issue state, owners/dates, and
risk context. Do not create an issue that already exists; update the appropriate
existing one instead. If the result reaches the limit, extend the lookup before
concluding an item is absent. Fetch a specific issue separately only if it is
missing from the result or its comments are actually needed.

## 3. Show the plan before writing

<!-- Purpose: separate interpretation from execution so the user can correct
misheard names, missing owners, dates, or scope before anything is published.
Prior explicit execution approval can satisfy this gate; a question cannot.
The plan also exposes whole-repository publication, not just issue creation. -->

Print one short table per list (title, owner, due, labels). Then ask: "Create these issues?" Wait for a yes, unless the user already said to go ahead without asking.

Include the proposed local note/report paths and say that ALL repository changes
will be committed and pushed at the end with `git add -A`, commit, and `git push`. In plan-first mode, explain or revise the
plan until execution is explicitly approved. A question, blank reply, or entering
follow-up mode is not approval. Do not modify issues or files, commit, or push while
only planning. If the user requests only a report, skip issue mutations and do not
mark issue processing complete. Honor requests to keep files local or not push.

## 4. Create the issues

<!-- Purpose: carry out the approved plan using consistent titles, labels, and
source links. These conventions make the board searchable and traceable back
to the meeting. Decisions are closed records; tasks/risks remain tracked work.
Existing issues get updates instead of duplicates, and failures must stay visible. -->

After approval, list labels once with `gh label list --limit 100 --json name`.
Reuse existing labels and create only missing labels needed by this plan. If
the result reaches the limit, check further before deciding a label is missing.
These commands are examples for missing labels; do not run all five every time:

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

<!-- Purpose: connect issue content to the actual GitHub Project visualization.
A due date in an issue body alone does not draw a Gantt bar. The helper writes
Start date, Target date, Release, and Status fields. Risk labels select the risk
view. Existing work retains its schedule/release when its state changes. -->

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

## 5. Organize the meeting note and mark it processed

<!-- Purpose: produce a readable record of who owns each update, not merely a
transcript dump. Issue links connect the narrative to execution, while the raw
transcript remains underneath as evidence. The processed flag prevents normal
newest-unprocessed selection from choosing this completed note again. -->

After approved issue processing, make a voice-transcript note readable as meeting
notes in the same edit that marks it processed. Do not perform this rewrite while
plan-first is awaiting execution approval or during a report-only request.
Use the transcript already read; no separate
model call, template, or additional approval is needed.

- Preserve the original front matter and meeting heading. Set `processed: true`
  only after completing issue processing, including an approved no-action result.
- Before the issue links, add `## Updates by owner` and a `### <Name>` section for
  each explicitly identified owner with relevant updates. Summarize what they
  completed, what they will do next, due dates, and blockers when actually stated.
  Use concise bullets and distinguish completed work from planned work.
- A named task owner is not necessarily the speaker. Do not invent speaker
  identity or assign work based only on team roles. Use `### Unassigned` for work
  with no clear owner; keep ambiguous names unresolved until clarified.
- Put shared updates under `## General updates`. If the only news is that everyone
  is out sick and there are no updates, say that here; do not manufacture individual
  owner sections, tasks, or risks. Include decisions/risks under relevant owner
  sections or separate headings when that makes the note clearer. Preserve every
  substantive update, and omit empty headings.
- Then include `## Issues created` and, when applicable, `## Issues updated`, with
  actual issue numbers/titles and outcomes. If none, state that no issues were
  created or updated. Do not claim a failed action succeeded.
- Move the original `## Transcript` section to the very bottom, BELOW all issue
  links. Preserve its existing text/bullets verbatim as the source record, even
  when the readable summary corrects wording using the user's clarifications.
  On a follow-up, update existing sections rather than duplicating them.

For already structured typed notes, retain their existing owner/topic sections;
do not invent a transcript. In either format, link actual workflow results:

```markdown
## Issues created
- #21 <title>
- ...
```

## 6. Write the weekly status report

<!-- Purpose: turn the meeting and board into a leadership-facing summary using
status-template.md as the output structure. Comparing with the prior report
shows risk trends rather than a disconnected list. The status rules tie colors
to schedule evidence. Standups only generate this report when explicitly asked. -->

Skip this step for a note with `type: standup` unless the user asks for a status report. Standups feed the board; the weekly sync feeds the report.

- File name: `docs/status/<Friday after the meeting>-week-<NN>.md`, where NN is one more than the latest report in `docs/status`.
- Follow `.claude/skills/meeting-to-issues/status-template.md` exactly.
- Use the open risk issues from the board data already gathered, incorporating
  confirmed changes from this execution. If that data is stale or a mutation's
  outcome is uncertain, refresh it with
  `gh issue list --label risk --state open --limit 100 --json number,title,body`.
  Do not fetch identical board data repeatedly within an unchanged planning turn.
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

<!-- Purpose: publish the Markdown records and other approved repository changes.
Issue changes are already remote; Git push is what publishes local files.
The staged diff is reviewed, a normal commit preserves history, and a normal
push avoids rewriting shared history. Checkpointing records what actually
happened so reset can handle full, partial, or local-only execution later. -->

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

<!-- Purpose: give the user an evidence-based receipt: actual issues, report,
and publication state. This distinguishes a proposed action from a saved file
or a successful push, and makes any remaining failure clear before the turn ends. -->

Show the user:
- the issue numbers created and updated
- the new status file path
- whether files were only proposed, saved locally, committed, or successfully pushed
- the commit ID and any publication error or reason publication was skipped
- `git status`
