---
name: create-video-audit-implementation
description: "Where the 26 Nov 2026 audit of /create-video, its implementation and the creative pass that followed live (trackers, reports, evidence, tags) and which decisions still wait for the owner"
metadata:
  node_type: memory
  type: project
  originSessionId: 4d079efa-65b5-4db3-ab36-f9ce5136a283
  modified: 2026-11-28T18:01:51.002Z
---

On 2026-11-26 the owner had the film `26_Nov_2026_v01.mp4` and the /create-video system audited, then ordered the
implementation ("Implementation Phase — Act on Your Independent Audit"), and the same evening a creative pass on the
whole reusable workflow ("maximize the creative intelligence and overall capabilities of our entire reusable production
workflow", with full freedom to redesign what the workflow itself had established).

- IN PROGRESS since 2026-11-27: the owner ordered the whole workflow pushed to its maximum and then a completely fresh
  film made by the director (paid narration authorised from the existing ElevenLabs balance; never buy credits or a
  service), judged hard afterwards. Tracker with the directive word for word and the state of the run:
  `C:\Users\Bulzart\Documents\create-video-dev\todo-full-run.md`. The fresh run is
  `C:\Users\Bulzart\.claude\static-studio\runs\20261127-014930-youtube`.
  HELD on 2026-11-27 before the narrator, on the owner's word ("when we reach "Narrator and paid narration, directed"
  phase stop and hold ... we'll continue the rest on Saturday", i.e. 28 Nov 2026). State at the hold: the film is
  "The Coldest City on Earth Is Afraid of Heat" (Yakutsk), script read cold three times and revised three times (third read
  run on the owner's "Run it now", 27 Nov evening), 15 minutes, nothing recorded, no credits spent, nothing committed
  since `8199361`. A fourth read ran the same night; four readers said the danger never reaches a person, so the
  owner chose "Search first": one bounded search found two documented houses (Babushkina Street 2011, Avtodorozhnaya
  8/4 2020), now in the script; a fifth read found no major problem. SCRIPT STAGE DONE: plan-check ready, the script
  box ticked. The script runs about 16 minutes at the planning pace; asked "Keep the script at about 16 minutes, or cut it
  back to 15?", the owner answered "Keep 16 minutes", so the length is re-locked at 960 s and plan-check is ready
  again (27 Nov, late). THE HOLD WAS LIFTED the same night: "run the whole process, we've already completed the job we
  mentioned about tokens/credits, no need to hold". Since then (28 Nov): narrator George chosen on paid trials (nobody
  has listened), all five parts recorded (15:48, 169 words a minute), audio-check ready, pauses decided, shot plan
  (118 shots, 81 pictures) and the look locked, 80 drawn overlays timed, ten sound effects bought (290 credits;
  about 8,900 left). The picture and music makers were stopped by the memory guard (they need 13 to 15 GB of free
  commit); on 28 Nov the owner chose "Bigger page file", so `C:\pagefile.sys` is now 24576/32768 MB (was
  12288/16384; I offered the command to set it back after the film) and they restarted the PC. Never loosen the
  guard or close their programs. After the restart (28 Nov): pictures, overlays, music, sound and thumbnail
  made; five exports, two cold reviews of the exported film, two revision rounds. THE FINAL CUT is CapCut project
  `28_Nov_2026_v01-7`, mastered file `...\runs\20261127-014930-youtube\80-deliverables\video-01\coldest-city-afraid-of-heat.mp4`
  (15:56; publishing package `80-deliverables\video-01-release.md`; six older CapCut projects left in the list on
  purpose). Nobody has listened to it or watched it move. That cut (export 5, project `-7`) IS SUPERSEDED: asked
  whether to record the last part again so the Institute's admission gets room, the owner answered "Re-record it"
  (28 Nov, evening). Done the same evening: L107 rewritten from the re-read source, part 5 recorded again (759
  credits), a 2 s silence after it, the "It works" picture brought back. THE FILM IS RELEASED ON RECORD: the sixth
  export, CapCut project `28_Nov_2026_v01-8`, 16:08, same file path; a third cold read of that file found no major
  problem of its own; `deliverable` says released, heard by a person: none on record. Offered to the owner and not
  done without their word: one further pass on drawings only (labels on the two pairs of blocks, bigger bars and
  labels, a study title typed too late, a silence one reader would halve); the list is in the run's `todo.md`. The page file is still
  24576/32768 MB (the picture and music makers need it; set back only if the owner asks). The scripts that write
  this film's plan are in the run itself since the integration audit of 28 Nov: `...\runs\20261127-014930-youtube\workbench\`
  (`script-workbench\build_script.py`, `picture-workbench\build_shots.py`, `build_drawings.py`, `build_images.py`,
  `stills.py`, `sound\build_sound.py`; its README has the order), on the installed kit
  `static-studio\scripts\director_kit.py`. Revise or re-record this film from there, never from the copies left in
  `create-video-dev\verification\2026-11-27-full-run\`. The run's stored stage is `exported` (corrected from
  `script_checked` by `status`). See [[lean-token-use]] and [[improvements-live-in-the-installed-system]].
- Trackers (read first when resuming): `C:\Users\Bulzart\Documents\create-video-dev\todo-creative-phase.md` (the creative
  pass: the owner's three directives word for word, the design, the progress log) and
  `C:\Users\Bulzart\Documents\create-video-dev\todo-audit-implementation.md` (the technical phase before it)
- Audit report: https://claude.ai/artifact/MTR9EBZrx4b1JL8VdadvPV (notes in
  `create-video-dev\audit-notes\2026-11-26_film-26Nov-v01_eval\`)
- Implementation report: https://claude.ai/artifact/UqQb9YuQhncvYdTE8eC3Z8
- Creative-pass report (27 Nov): https://claude.ai/artifact/UTwiJWGVkCHMhVBocm3pNk
- Full-run report with the film's evaluation (28 Nov): https://claude.ai/artifact/K16buMTEy8RZDNAtKot9rm ; the
  system changes of the full run are local commit `2cc46b5`, tag `static-studio-full-run-1` (never pushed)
- Integration audit (28 Nov, the owner's "Final Integration Audit"): local commit `af05205`, tag
  `static-studio-integration-1` (never pushed): the director's kit, its 25 tests, the lessons in manuals 02 to 09, the
  command file's rule that working scripts live in `RUN\workbench\`. The seven-point report was given in chat only.
  The two-pixel line of still S054 found then was fixed in the sixth export (framing 1.065; the edge scan no longer
  names it). A second local commit the same day, `34a28d6`, tag `static-studio-integration-2` (never pushed): the
  final review packet names the kind of bed in each held silence instead of always saying "the music". ElevenLabs
  balance read back on 28 Nov, evening: 8,052 of 40,000.
- PUSHED on 28 Nov 2026, late evening, on the owner's word ("git push to pc branch, everything seems okay"): branch
  `pc` of `C:\Users\Bulzart\.claude` to `origin/pc`, 70 commits, now level at `34a28d6`. So every "never pushed" in
  this note is true only up to that push. The tags (`static-studio-*`) were NOT pushed and stay local. That word
  covered that one push: any later push, and pushing tags or `main`, needs the owner's word again. The film's run
  folder is not in the repository (the runs are ignored), so the film and its `workbench\` exist only on the PC.
  My reading of "everything seems okay", not confirmed by the owner: the film stays as it is (no label pass, the
  2 s silence and 16:08 kept); the old CapCut projects were not deleted.
- Evidence: `create-video-dev\verification\2026-11-26-audit-implementation\` and
  `create-video-dev\verification\2026-11-26-creative-phase\` (each has a README; the second holds a real opening
  contest and a real script read on the last film's material)
- Local tags in `C:\Users\Bulzart\.claude` (never pushed): `static-studio-audit-impl-0` (before), `static-studio-audit-impl-1`
  (after the technical phase) = `static-studio-creative-0`; the creative pass ends at `static-studio-creative-1`
- The existing film's mastered copy and listening sheet: `create-video-dev\film-26Nov-v01\` (the production itself untouched)
- The manuals were pruned by 86 cuts on 2026-11-26 (list and every removed passage:
  `create-video-dev\manual-pruning\cut-list.md`, `cut-details.md`); any cut can be put back by its number

**Why:** the work spans several sessions and the owner's rulings on it live in another project's memory
(`C--Users-Bulzart-Documents\memory\create-video-*.md`: signals not verdicts, older directions advisory, verify on real
paths, check commands write, human review optional).

**How to apply:** before touching /create-video again, read the trackers and those rulings. The owner's own rules stay
theirs even under the "full freedom" directive (content rules, stills only, one still per worker run, never blur):
propose a change, never make it silently. Decisions that were put to the owner and may still be open: whether release
keeps requiring the sound measurement of the exact file, whether a person's listen stays optional, the 15 % script-growth
question, the outward look as a requirement, the three audio-tool proposals (Audiobox Aesthetics download, WhiStress
licence, paid Gemini audio), every creative fix of the existing film, one real YouTube Studio export for the
viewer-feedback import, the lettering-in-stills wording of manual 04, and whether to price a re-record of parts of the
last film (its first minute, half a minute of its middle, the "raised again" line; paid). Do not act on any of them
without the owner's answer.

**Decided by the owner on 2026-11-27**: asked "Keep all nine choices of this pass as they are?", they answered "Keep
all nine". So these stay as built; do not re-ask them and do not change them without a new word from the owner: a check
stops for a written reason when a film lies outside all its models; the story's own length is offered first; a length
the owner gives brings the question back to them when the subject needs more or less; the director may re-lock the
length before narration without asking; readers give no mark out of ten; the opening contest uses two fresh readers by
default; the 86 manual cuts stay; stills stay one per worker run; the run sheet keeps its line on the longest stretches
with no key moment.

Before saying what a finished film's checks did or did not catch, read that production's own review records
(`40-plans\video-NN\reviews\`, read only): on 27 Nov I had written that the last film's slow middle was "invisible in
every check" when six of its own reads had named it, and had to correct the report.
