---
name: create-video-real-things-judged
description: "/create-video, user 2026-12-08 - real objects and brands: the director judges how each is shown (precise words, a reference drawing, compositing); no reference by rule, never a generic stand-in, one look across stills and takes"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 8297beea-5414-43c3-a0eb-917979d2827b
  modified: 2026-12-09T12:32:05.149Z
---

For a recognisable real thing in `/create-video` (a product model, brand, logo, device, watch, vehicle), the agents judge thing by thing how to show it accurately: precise object-specific prompt words (`shown_as: precise_prompt`, with optional `prompt_words` carried word for word by every prompt), an accurate reference drawing handed to FLUX as `refs` and through the still into the LTX take, the drawing laid sharp over a painted ground, plain lettering, or not shown. The lightest way that gets it right, stepped up when the pictures say it does not.

**Why:** the user, 2026-12-08: "Remember the existing G-Shock rule... Do not rebuild or replace that system. Improve how intelligently the Creative Director and visual agents use it... don't settle for a generic digital watch when the actual model's appearance is important... Do not make reference preparation mandatory for every branded object... The goal is smarter use of existing capabilities, not more rigid rules or more code."

**How to apply:**
- Improve this by text at the decision point (manual 04 "Real things shown truly"), not by new scripts, validators or mandatory steps.
- A thing that returns looks the same in every still and every take: one record, the same describing words, one reference.
- The existing real-things record, the drawing system and the comparison step stay as they are.
- WIDENED 2026-12-09 ([[create-video-shown-accurately]]): direct generation by the thing's real name with its researched description gets the first serious try; a mark or a brand's lettering MAY be asked of the image model (exact words in quotation marks, place, shape). The old stop "asks the image model for brand lettering" is now only a warning when the shot names no real thing (`shows_real`).
- OPEN (asked 2026-12-09, twice, not answered): the owner's decision of 2026-12-06 says no logo file, product photo or screenshot is downloaded or placed in a film. The briefs say "find and use suitable real visual references" and "reference conditioning where the installed workflow supports it". Until the user answers, real photos are looked at in the browser and worked from, never saved into a run or handed to FLUX; the references given to FLUX are pictures made here (a reference drawing, a first accurate still).
- Related: [[create-video-every-composition-open]], [[create-video-levers-not-paperwork]], [[no-hardcoded-names-in-scripts]].
