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

