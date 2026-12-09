---
name: ltx-takes-that-connect-continue-from-last-frame
description: "owner's standing rule (2026-12-06): LTX 2.5 takes that must read as one continuous scene are connected by extending, take 2 starting from take 1's last frame and ending on its own still, never cut or jumped between scenes; measure which way works better"
metadata:
  node_type: memory
  type: feedback
  originSessionId: daca0bc9-80b0-4578-9e39-6de145fc40ba
  modified: 2026-12-06T07:18:00.005Z
---

On 2026-12-06, during the N10 run (`20261205-023203-youtube`), the owner said: "if some ltx 2.5 videos need continuous
subsequential connecting to each other in order to avoid cutting and jumping into scenes then try extending each video,
whether by taking the last frame of the 1st video and then use it as a starting frame and the 2nd soon to be video as
the ending frame, or what works better, do not strictly forget this rule."

**Why:** takes of one scene that are cut together (or placed beside each other as separate takes) jump: the picture, the
light or the figure's place changes at the join. The owner wants the join to be continuous.

**How to apply:** whenever two or more takes (shots that move) belong to one continuous scene or action, do not just cut
between independent takes. Connect them: the next take's first frame is the previous take's last frame, and its ending
is the next shot's own still (a first-and-last-frame take), or whichever method measures better on the motion sheets
(first-and-last-frame between the two stills; a take that comes to rest and is held; a cut that is a real change of
shot). Decide by reading the sheets (drift of look and detail, steps, darkness at the join), not by habit.

This overrides the earlier manual line "never one take chained from another's last frame" (04, measured 2026-11-30):
that test chained with no end anchor and the look drifted link by link; the owner's version ends each take on a still of
the film, which may hold the look. The rule lives in `static-studio` (manual 04, kit and checks), see
[[create-video-improvements-must-be-permanent]] and [[local-ai-setup]].

**Measured 2026-12-06 and built in:** chain from the real last frame joins at about 4.5 grey levels (an ordinary step inside a take is about 5); a cut to a take that restarts on a still is 38 to 58; a frame three early gives 11. A chained take to a far end still whips; to a near one it barely moves and may paint an object in; direct first-to-last between two stills is the smoothest single move. Implemented as `start_from` on an flf shot (director_kit makes the source take first, cuts its last frame, makes the continuation, remakes it when the source is remade); manual 04 states the order: plan a chain of stills (flf end_still) first, `start_from` when a take already exists. Nobody has watched a chained join play yet: the figure is a measurement, not a viewing.
