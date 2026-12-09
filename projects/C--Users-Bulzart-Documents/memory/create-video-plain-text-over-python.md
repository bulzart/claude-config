---
name: create-video-plain-text-over-python
description: "user 2026-12-08 - creative reasoning and agent hand-offs live in Markdown/JSON files and short instructions; Python only for technical work and guarantees; no new scripts, validators, scores or status fields for creative judgement; no reckless refactor"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 7fc9d62e-0060-451b-ac57-51ba1b5e07fe
  modified: 2026-12-09T19:06:00.812Z
---

The owner, 2026-12-08: "we should not require Python scripts to dictate every creative decision, manage every small
reasoning step, or enforce what an intelligent Creative Director could handle more naturally through well-written
instructions." "Avoid developing new Python scripts wherever reasonably possible." "Can the agents accomplish this
intelligently through concise instructions and shared context, without adding another script? If yes, do that."
"Don't create Python scripts merely to manage agent communication, creative reasoning, editorial decisions, or
information that can be exchanged directly through Markdown or JSON." "Don't replace dependable engineering with
fragile instructions merely to reduce the number of Python lines." "The goal is not the smallest possible Python
codebase."

**Restated by the owner 2026-12-09** (a pasted requirement, "integrate without another planning round"): Python only
for "media processing, GPU management, deterministic calculations, technical automation, synchronization, or export
verification"; "Reuse existing reliable technical infrastructure. Avoid duplicating data across formats, adding
complex schemas unnecessarily, or creating new orchestration systems." Goal: "an intelligent, autonomous YouTube
production team whose agents collaborate through readable files and shared context, while code handles the technical
work." Written into manual 00 §7 (one sentence). The Demucs `sound-profile` follows it: a GPU worker, measurements to
one JSON per reference read by agents through the brief, and the existing meter, transcript and GPU lease reused.

**Why:** in the cruise run 7 of the director's 9 workbench scripts only filled briefs, wrote the direction or
answered readers; and a count in code (cuts a minute beside the models) had worked as a picture quota.

**How to apply:**
- A new creative requirement goes into a brief, the order of work or a manual sentence at the decision. Never a
  check, score, count, status field, review loop or orchestration layer.
- Hand-offs: Markdown/text for reasoning, notes, scripts, feedback; JSON for what several agents or a tool read the
  same way. Each thing once, in one format; no new schema unless a tool needs it.
- Python stays for: transcription, media, FFmpeg, GPU and memory protection, generation, run state and recovery,
  provenance, money, timing, CapCut, exports, regression tests. A guarantee is never removed to save lines.
- "Don't remove safeguards simply because they contain validation logic. Equally, don't introduce more creative
  validation rules merely because they're easy to program."
- No large refactor of `static_core.py` on my own; no second workflow engine. Remaining reasoning-form checks are
  the owner's call, one family at a time.
- Readers' briefs are text in `static-studio\reference\templates\reader-*.md` since 2026-12-08.
- Related: [[scripts-gather-agents-decide]], [[create-video-levers-not-paperwork]].
