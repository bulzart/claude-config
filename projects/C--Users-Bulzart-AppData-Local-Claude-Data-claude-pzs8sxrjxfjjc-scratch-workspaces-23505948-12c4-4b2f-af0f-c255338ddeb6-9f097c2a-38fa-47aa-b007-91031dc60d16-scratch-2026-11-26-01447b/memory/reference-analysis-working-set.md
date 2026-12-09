---
name: reference-analysis-working-set
description: "/create-video: the owner wants about 15 references analysed per run, not the whole references folder"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 4d079efa-65b5-4db3-ab36-f9ce5136a283
  modified: 2026-11-27T03:35:35.997Z
---

On 27 Nov 2026, while eight agents were analysing all 38 videos of the references folder for a fresh /create-video
run, the owner wrote: "only take 15 references do not lose all the resources on analysing the whole 38 of them".

**Why:** analysing every reference costs a lot of time and tokens (their words: "lose all the resources"); the
analysis is a means, the video is the goal.

**How to apply:** when the references folder holds more than about 15 videos, choose a working set of about 15 right
after `scan` and BEFORE `prepare` and the analysis agents (`static_core.py reference-set --run RUN --keep V...,... --why
"..." --user-words "..."`), unless they ask for every one or name another number. Choose for range (several audiences,
two or three references each, long-form first, the ones carried furthest), and say which were set aside. The rule is
written in manual 01 ("The working set") and in stage A of the command file since commit `8199361`.

My interpretation, not their words: it is a standing preference, not only for that run, and it also means "do not fan
out many parallel agents on exhaustive reading when a sample serves". If they later say it was for that run only,
change the wording in manual 01 and the command file. See [[create-video-audit-implementation]].
