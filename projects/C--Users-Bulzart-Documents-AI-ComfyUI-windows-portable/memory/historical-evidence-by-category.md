---
name: historical-evidence-by-category
description: "When reconstructing how an earlier production was made, label every fact (verified / decision / tool limit / measured / unknown) and never read a missing tool as a creative choice"
metadata:
  type: feedback
---

On 2026-12-03 the owner asked to rebuild /create-video's audio craft from a model production's actual code, assets and records, keeping apart "Actual creative decisions", "Technical behavior and limitations of the historical tools", "Measurements derived from its original audio" and "Interpretations that cannot be conclusively verified". They said: "Do not mistake the absence of historical functionality—such as ducking—for an intentional creative choice", and "don't directly transfer historical dB settings into newer tools when their measurement methods differ".

**Why:** an earlier pass had read the model film's steady beds as a choice against ducking; its code showed a bed simply had one fixed gain then. Its planned levels used a whole-file reading that played differently from what was planned.

**How to apply:** label each fact with its source (file, commit, log time); re-run old code on copies to prove what it computed; restate old figures from what actually played, read the current way; keep the model's choices, improve on its tools' limits (e.g. its synthesised tone could only be placed as ambience). See [[sound-standard]] and [[score-direction]].
