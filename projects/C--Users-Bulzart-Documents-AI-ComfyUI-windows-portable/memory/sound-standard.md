---
name: sound-standard
description: "/create-video's sound standard, traced from a film the owner held up; the workflow names standards, never films; the narration is never edited"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 9fad6529-7aa6-415d-a9ca-f838322c6f37
  modified: 2026-12-02T09:00:36.026Z
---

The owner (2026-12-02) held up a finished film as the example for the narration, music, beds, mixing and mastering of
every /create-video film (provenance only, never in the workflow: "The Coldest City on Earth Is Afraid of Heat", run
`20261127-014930-youtube`). Their rules, in their words: "do not edit anything about it, nor the volume, nor master,
not anything at all" (the narration); "no need to tell names though... make them a standard and not use names";
figures are "evidence-based starting points... not rigid universal creative constraints"; "do not let automatic EQ,
frequency ducking, or numerical audio standards compromise natural sound quality".

**Why:** the potato film's voice sounded "faded" beside the example. Both narrations went in untouched and were
mastered alike; the difference was under the words: the example's beds kept their energy below 1 kHz (the voice owned
1-8 kHz), the potato film's airs, stream, leaves and pencils sat 12-20 dB under the voice there.

**How to apply:**
- The workflow (code, manuals, command, templates, tests, commit messages) never names the example; it is "the sound
  standard" (static_core SOUND_STANDARD, manual 05 "The sound standard"). Records (ledger rows, owner quotes) keep names.
- Never touch the narration's sound; keep `master-sound` (the example's chain). If "nor master" is meant literally,
  tell the owner the film would play about 10 dB quieter than the example.
- Music about 20 under by body, whole; other beds 15+; departures need `standard_why`. The speech-band step-back
  (8 dB max, slow hold) is automatic only for non-music beds short of 29/23 dB; effects only with `bands=True`, never
  hits. Keep the duck under a light narrator. EQ only as the director's choice.
- Judge loudness on the mastered file, and say what measurements show apart from what needs listening.

Related: [[create-video-owns-quality-fix-dont-ask]], [[create-video-improvements-must-be-permanent]]
