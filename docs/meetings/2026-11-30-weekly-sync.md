---
title: FieldVoice weekly sync
date: 2026-11-30
type: weekly-sync
attendees: [Luke, Maya, Dev, Priya, Ren, Hannah, Carlos, Tom]
processed: true
---

# Weekly sync, Mon Nov 30

Short week (Thanksgiving). 30 min.

**Attendees:** Luke, Maya, Dev, Priya, Ren, Hannah, Carlos, Tom

## Updates
- Dev: noise test set built, labeling 60% done. Results next week. (#13)
- Priya: latency budget doc done (#9 closed). Weak signal test still pending.
- Ren: redaction spec received from Hannah, starting build. (#15)
- Hannah: PIA in progress, draft next week. (#7)
- Luke: device approval request sitting with finance. Following up Tue.

## Discussion
- Carlos heard from 2 techs at the depot: worried audio gets used against them in reviews. Union steward asking questions.
- Maya: we need a clear one-liner on what's recorded and why. Not a legal doc, a plain one.
- Tom: wants a test plan for the pilot week, not just the lab. Agreed, Tom to draft after headset/noise results.
- Go/no-go date: everyone ok with Jan 11. Gives 2 wks after holidays.

## Decisions
- Pilot go/no-go gate is Jan 11.

## Action items
- Luke: get finance approval for 45 handhelds (40 + 5 spares)
- Carlos: brief union steward on what is and isn't recorded
- Carlos: 5-minute training video for techs

## Risks
- Field labor concerns about voice monitoring. Could kill adoption even if the tech works.
- Mock demo history for existing risk #5: background noise can also make a spoken
  standup summary omit an owner or deadline, leading to missed follow-up. This is
  an impact of the noise-accuracy risk first logged at the Nov 9 kickoff, not a new
  risk. Impact remains High and trend is flat: field labeling is only 60% complete
  and there is no evidence yet that this extraction failure is controlled. Dev
  owns the risk; Tom will define noisy-summary checks after the noise results.
  Review extracted owners and dates before approving tracked work.

## Issues created
- #16 Finance approval for 45 handhelds
- #17 Risk: field labor concerns
- #18 Brief union steward
- #19 Training video
- #20 Decision: go/no-go gate Jan 11
