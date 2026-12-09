---
name: create-video-owns-quality-fix-dont-ask
description: "In /create-video work, fix and re-check what meaningfully hurts the viewing yourself, check each fix in the exported file, know when to stop; ask the owner only about paid credits, owner-locked requirements or irreversible acts"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 9fad6529-7aa6-415d-a9ca-f838322c6f37
  modified: 2026-12-01T06:48:09.016Z
---

When a review or a measurement finds something that meaningfully affects the viewing (an unreadable label, an unclear
drawing, a place that changes between visits, a sound that competes with the narrator), find the cause, make the
fix, rebuild and check the fix in the new export before calling the film finished. Do not list it as "what a later
cut could change" and do not ask the owner whether to fix it.

**Why:** the owner (2026-11-30) wants the workflow to deliver its strongest finished version by default, without
supervising each correction; offering a fifth cut instead of making it was the trigger. On 2026-12-01, at the seventh
cut, they added: the correction loop must be effective but convergent ("take ownership of quality, but equally take
ownership of knowing when to stop"); a new AI reader's minor findings must not trigger another revision by themselves,
yet an important problem is never ignored because it was labelled minor or because the film had many cuts. Their own
report (effects too loud beside the narrator) is human listening evidence that a measurement inside its range never
dismisses. Corrections are verified in the actual exported file; a stored fingerprint or a filled checklist never
stands in for that.

**How to apply:** escalate only paid credits running short, a change to something the owner explicitly locked, or an
irreversible act. Stop on evidence, severity, remaining risk and viewer benefit, never on a cut count; then release
and hand the owner only the subjective questions for their own viewing and listening. After a final read, measure the
new export against the file that read saw (`static_core.py cut-diff`) and name every change, instead of commissioning
another full read; a broad change or a major finding still gets a read. Say plainly in the report what was measured,
what AI readers said (simulated) and that nobody has watched or listened. Every reusable fix goes into the permanent
workflow, see [[create-video-improvements-must-be-permanent]]. Audio: no fixed universal levels; sounds are levelled
per scene on two windows (400 ms loudness and 50 ms hits against the voice's own) and also where the words are
carried (1-4 and 4-8 kHz), and kept clear of the words (see [[local-ai-setup]] for the machine limits). The owner
heard wind, breeze and similar noise beds cover the narration at the same loudness distance where music was fine
(2026-12-01, eighth cut of the potato film): a noise spends its loudness in the speech bands, so loudness alone
cannot judge it.
