---
name: create-video-listening-relay
description: "user 2026-12-10 (got lost watching the Byzantium film): /create-video judges followability itself with a listening relay; fresh listener per beat, memory handed on in json; repeat until clean; 3 strikes to the owner; director re-reads owner-words.md before deciding"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 7fc9d62e-0060-451b-ac57-51ba1b5e07fe
  modified: 2026-12-10T12:56:04.365Z
---

The owner watched the finished Byzantium film and got lost; they needed the story explained. Their brief, in their
words: "make the system smart enough to be able to judge and evaluate on its own and also able relook the context of
the conversation so it won't get lost, also we need to make sure the script is 100% easily followable and compelling
and the whole story is delivered without any missings or left in half or non understandable pieces or boring pieces,
try avoiding rigid scripts, and keep connection and data sharing between agents in md or json files".
Their choices: "relook" = both (listeners track what the viewer knows; the director re-reads the owner's words and the
run's history before deciding); repeat until clean (this overrides the 2026-12-07 read cap for followability: see
[[create-video-levers-not-paperwork]]); a spot that fails three times goes to the owner; "this film too".

**Why:** every reader before read text at its own pace with perfect memory. The script readers had flagged the
1203-04 stretch; 55 lines were repaired with no fresh read under the cap, and I later disputed the final reader's
followability finding with that reader's own accurate retelling. A retelling by an agent with the page in front of it
proves nothing about a viewer.

**How to apply:**
- `director_kit.py paper-cut --relay --name relay-N` writes one packet per beat outside the run; one fresh
  static-cold-reader per stop, run one after another; each gets only the previous `memory.json`. A keeper retells the
  whole from the last memory. `--collect` gives relay.md, result.json, relay-answers.json. `--relay-state` says clean.
- Every mark is the film's fault: answer it `revised` (cause + what changed) or `owner_decision` (owner_said). Never
  dispute or keep it. Re-relay starts at the first changed stop and reuses the memory before it.
- The relay runs before any paid recording and once on the real clock after it; after recording, held silences first,
  re-records only after the owner sees parts and credits.
- `RUN/owner-words.md`: the owner's words in the run, read first with todo.md and before answering any finding.
- The aim (user 2026-12-10: "the relay should have context about our niche length, range, preferences, audience and
  content and know what to ask for and what we're aiming for"): every packet opens with this kind of video (the
  niche profile's minutes, pace, what it gives, where it loses viewers) and this video (title, promise, length).
  "length is not a limit": length is information, a fix may add time. Two steps: blind answer + memory first, then
  the stretch's job / the film's aim (`aim_check`). Faults vs not: snag, curious_about and a skip the aim does not
  need are shown, never marked. Clean = no marks and every keeper aim item carried.
- It comes last in the writing and only confirms: see [[create-video-followable-at-the-desk]].
- Related: [[create-video-cold-reader-blind]], [[scripts-gather-agents-decide]], [[create-video-plain-text-over-python]].
