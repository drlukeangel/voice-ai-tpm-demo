#!/usr/bin/env bash
# One-time setup: create labels and the issues from the four processed meetings.
# Run once on an empty repo so the numbers match the notes (#1 to #20).
set -euo pipefail

lbl() { gh label create "$1" --color "$2" --description "$3" --force >/dev/null; }
lbl action-item 1D76DB "Action item from a meeting"
lbl decision    5319E7 "Decision log"
lbl risk        D93F0B "Program risk"
lbl unowned     FBCA04 "Needs an owner"
for d in 2026-11-09 2026-11-16 2026-11-23 2026-11-30 2026-12-07; do
  lbl "meeting:$d" C5DEF5 "Source meeting"
done

# type|title|owner|due|meeting file|context|state
while IFS='|' read -r type title owner due file context state; do
  [ -z "$type" ] && continue
  date="${file:0:10}"
  body="**Owner:** ${owner}"
  [ -n "$due" ] && body="${body}
**Due:** ${due}"
  body="${body}
**Source:** [docs/meetings/${file}](../blob/main/docs/meetings/${file}) (${date})

${context}"
  num=$(gh issue create --title "$title" --label "$type" --label "meeting:$date" --body "$body" | sed 's#.*/##')
  echo "#$num $title"
  if [ "$state" = "closed" ]; then
    if [ "$type" = "decision" ]; then
      gh issue close "$num" --comment "Logged as a decision in ${file}." >/dev/null
    else
      gh issue close "$num" --comment "Done, per a later meeting note." >/dev/null
    fi
  fi
done <<'ITEMS'
action-item|[Maya] Draft PRD v0.1|Maya|2026-11-13|2026-11-09-kickoff.md|Write the first PRD for voice close-out on the handheld. Pilot scope only.|closed
action-item|[Carlos] Collect 20 hours of field audio at the pilot depot|Carlos|2026-11-25|2026-11-09-kickoff.md|Real job audio, with tech consent, so we can measure accuracy in real conditions.|closed
action-item|[Dev] ASR bake-off plan, on-device vs cloud|Dev|2026-11-16|2026-11-09-kickoff.md|Compare vendors and an open source model on accuracy, latency and offline support.|closed
decision|Decision: Pilot at the Midwest depot with 40 techs|Luke||2026-11-09-kickoff.md|Carlos's region. Good mix of indoor and outdoor jobs.|closed
risk|Risk: Background noise lowers word accuracy|Dev||2026-11-09-kickoff.md|**Impact:** High. Techs will stop using it if they have to repeat themselves. **Mitigation:** Measure on real field audio split by noise band; denoise model; headset option.|open
action-item|[Ren] Map spoken fields to the work order schema|Ren|2026-11-23|2026-11-16-weekly-sync.md|Parts used is the hard one. Needs a lookup from spoken names to SKUs.|closed
action-item|[Hannah] Start the privacy impact assessment|Hannah||2026-11-16-weekly-sync.md|Required before any real customer data is stored.|open
decision|Decision: Push-to-talk only, no always-listening|Luke||2026-11-16-weekly-sync.md|Techs would see always-listening as monitoring, and it widens the privacy surface.|closed
action-item|[Priya] Latency budget and measurement on test devices|Priya|2026-11-23|2026-11-16-weekly-sync.md|Target is under 1.5 s from end of speech to confirmation, p90.|closed
action-item|[Luke] Get a pilot device quote from procurement|Luke||2026-11-16-weekly-sync.md|Procurement takes 3+ weeks, so start early.|closed
risk|Risk: Latency on weak cellular coverage|Priya||2026-11-23-risk-review.md|**Impact:** Med. Rural jobs and basements will blow the 1.5 s budget. **Mitigation:** On-device for commands, queue free text when signal is weak.|open
risk|Risk: Customer PII in free-text notes|Hannah||2026-11-23-risk-review.md|**Impact:** High. Techs will say names, phone numbers and gate codes. **Mitigation:** Redact before storage.|open
action-item|[Dev] Build the noise test set and report word accuracy by noise band|Dev|2026-12-04|2026-11-23-risk-review.md|Bands: 1 quiet indoor, 2 moderate, 3 loud (generator, compressor).|open
decision|Decision: Hybrid ASR, on-device for commands and cloud for free text|Dev||2026-11-23-risk-review.md|Balances speed and offline support with accuracy on free text.|closed
action-item|[Ren] Build PII redaction before storage|Ren||2026-11-23-risk-review.md|Spec from Hannah. Must be in place before pilot audio is stored.|open
action-item|[Luke] Finance approval for 45 handhelds|Luke||2026-11-30-weekly-sync.md|40 pilot techs plus 5 spares. On the critical path for provisioning.|open
risk|Risk: Field labor concerns about voice monitoring|Carlos||2026-11-30-weekly-sync.md|**Impact:** High. Could kill adoption even if the tech works. **Mitigation:** Steward briefing and a plain-language explainer.|open
action-item|[Carlos] Brief the union steward on what is and isn't recorded|Carlos||2026-11-30-weekly-sync.md|Two techs raised concerns that audio could be used in reviews.|open
action-item|[Carlos] Five-minute training video for techs|Carlos||2026-11-30-weekly-sync.md|Short how-to for push-to-talk close-out.|open
decision|Decision: Pilot go / no-go gate on Jan 11|Luke||2026-11-30-weekly-sync.md|Gives two weeks after the holidays.|closed
ITEMS
echo "Seeded. Open the Issues tab to check."
