---
title: FieldVoice weekly sync
date: 2026-12-07
type: weekly-sync
attendees: [Luke, Maya, Dev, Priya, Ren, Hannah, Carlos]
processed: false
---

# Weekly sync, Mon Dec 7

Tom out sick.

## Dev / accuracy
- WER results by noise band are in (#13). band 1 quiet: 96%. band 2: 92%. band 3: **78%**. target is 90.
- tried the denoise model, only got +3 on band 3. not enough.
- headsets? Carlos says techs already wear ear protection on gen jobs, a noise cancel headset w/ mic might be fine
- -> Dev to test 2 headset models on band 3 audio, by 12/14
- Maya: if headsets don't close the gap, pilot scope could exclude band 3 job types. decide next week

## Priya / latency
- p90 on LTE 1.3s (good). weak signal / 3G p90 1.9s, over budget
- DECISION: when signal is weak, save locally and confirm "saved, will sync" right away instead of waiting on cloud. Everyone agreed.
- Priya to build the offline confirm flow, target 12/18

## Hannah / privacy
- PIA draft done, sent to legal Fri
- legal wants raw audio kept 30 days, not 90. transcripts follow the normal work order retention
- Ren: change retention config + add the delete job. by 12/16
- Hannah: redaction (#15) has to be done before any pilot audio is stored. treat as a gate

## Luke / devices
- finance approved the 45 handhelds Thu!! (#16 can close)
- BUT vendor ship date slipped from 12/14 to 12/21. need ~1 wk to provision + MDM enroll. puts us right up against Jan 11 with the holidays
- Luke to ask vendor for a partial ship of 10 units early so Priya can start provisioning

## Carlos / field
- met the steward 12/3. generally ok IF audio is never used for performance reviews. wants that in writing
- Maya + Hannah to draft a one-page "what we record and why" for techs and the steward, by 12/11
- training video script done, filming 12/15 (#19)

## Ren
- integration test env flaky all week, lost ~2 days. platform team has a ticket. Ren to escalate if not fixed by Wed

## Parking lot
- who owns tech support during pilot week 1? nobody yet. need an owner
- Tom's pilot test plan, waiting on headset results
