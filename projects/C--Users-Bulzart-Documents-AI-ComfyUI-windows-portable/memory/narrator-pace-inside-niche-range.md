---
name: narrator-pace-inside-niche-range
description: "owner's rule 2026-12-06 — the narrator's pace must sit inside the locked niche's own measured range (core references' active wpm), never an invented slower figure"
metadata:
  node_type: memory
  type: feedback
  originSessionId: daca0bc9-80b0-4578-9e39-6de145fc40ba
  modified: 2026-12-06T10:24:18.774Z
---

The narrator speaks inside the pace range of the locked niche's core references (active wpm while speaking, e.g. N5: V004 170, V005 173; allowed 167–176 with 3 wpm noise). An explicit `--pace-wpm` outside it is refused unless the owner's own words go in `--user-approved`; plan-check reports `voice_pace_outside_the_niche_range` for a voice outside it.

**Why:** an agent had assumed 150 wpm "within the 20 percent the tool allows" — the 20 % is only the spread between references for averaging, not a band for the narrator. The owner asked where 150 came from, then said: change the rule to picking within the niche range, then pick something that fits.

**How to apply:** when casting, check a voice's measured active wpm against the niche range first (a preview's pace does not predict the real one). A faster pace shortens the film for the same words: say so, and compare the finished length with the niche's standard length before narration is paid for. See [[local-ai-setup]] and [[create-video-owns-quality-fix-dont-ask]].
