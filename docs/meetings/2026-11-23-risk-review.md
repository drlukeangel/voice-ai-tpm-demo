---
title: FieldVoice risk review
date: 2026-11-23
type: risk-review
attendees: [Luke, Maya, Dev, Priya, Ren, Hannah, Carlos, Tom]
processed: true
---

# Risk review, Mon Nov 23

**Attendees:** everyone. Ran this instead of the normal sync, 60 min.

## Status quick hits
- Carlos: 21 hrs audio collected, done (#2 closing this week)
- Ren: schema mapping draft done (#6). Parts still need a lookup table, Ren owns.
- Priya: latency on LTE p90 ~1.2s, ok. Haven't tested weak signal yet.
- Luke: device quote in, $ within budget, needs finance sign off (#10 done, approval is next step)

## Risk walk-through

**1. Noise / accuracy (#5)**
- Dev: early numbers on quiet audio look great, loud sites unknown. Need a real test set split by noise level.
- Proposed noise bands: 1 quiet indoor, 2 moderate (traffic, HVAC), 3 loud (generator, compressor running).
- Mitigation ideas: denoise model, headset, confirm-and-edit screen.

**2. Latency on weak coverage**
- Rural jobs, basements. Cloud ASR will blow the 1.5s budget.
- Dev + Priya: hybrid. On-device handles commands ("job done", "add part"), cloud for free text when signal allows, queue otherwise.

**3. PII in notes**
- Hannah: techs will say customer names, phone numbers, gate codes. Can't store raw.
- Needs redaction before storage. Ren builds, Hannah writes the spec.

**4. Accuracy of parts**
- Lower priority, lookup table should handle most. Not logging as a risk yet.

## Decisions
- Hybrid ASR: on-device for command words, cloud for free text when signal allows.

## Action items
- Dev: build noise test set from Carlos's audio, report WER by noise band by 12/4
- Ren: PII redaction before storage (spec from Hannah)

## Issues created
- #11 Risk: latency on weak coverage
- #12 Risk: PII in free-text notes
- #13 Noise test set and WER by band
- #14 Decision: hybrid ASR
- #15 PII redaction before storage
