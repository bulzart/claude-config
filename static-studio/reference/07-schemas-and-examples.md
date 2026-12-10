# 07 — Durable hand-offs and CLI examples

This package intentionally relies on **on-disk contracts** rather than agents remembering a chat. The program enforces structural and duration invariants; the creative agent owns nuance, story quality, proof checking and real CapCut work. File paths are UTF-8; use quoted absolute paths (especially Windows paths containing spaces).

## Steps that must run

```bash
# The user has named a references directory.
python "$HOME/.claude/static-studio/scripts/static_core.py" doctor
python "$HOME/.claude/static-studio/scripts/static_core.py" init --references "C:/videos/references" --slug history
# Copy the returned RUN path; the following examples use literal RUN as a placeholder.
python "$HOME/.claude/static-studio/scripts/static_core.py" scan --run "RUN"
# Every reference of the folder is used. Only when the user asks for a subset in their own words (01, "Every reference is used"):
#   python "$HOME/.claude/static-studio/scripts/static_core.py" reference-set --run "RUN" --keep V001,V004,V007 --why "..." --user-words "..."
python "$HOME/.claude/static-studio/scripts/static_core.py" prepare --run "RUN" --dry-run
python "$HOME/.claude/static-studio/scripts/static_core.py" prepare --run "RUN" --whisper-model medium
# Watch the references as films: measurements + one watch sheet per minute (frames with their words).
python "$HOME/.claude/static-studio/scripts/static_core.py" av-profile --run "RUN" --refs V001,V002,V003
# One frame of every shot, for every reference (the content review needs them; analysis-plan counts them).
python "$HOME/.claude/static-studio/scripts/static_core.py" content-review --run "RUN" --ref V001 --shot-sheets
# Split the analysis between agents by reading work alone (01): batches, one brief and one to-do file per agent.
python "$HOME/.claude/static-studio/scripts/static_core.py" analysis-plan --run "RUN"
#   -> spawn one analysis agent per batch, all at once, each with its spawn_prompt only.
# Each agent, per reference: where to look closer, then the content review (01): what is excluded and what stays useful.
python "$HOME/.claude/static-studio/scripts/static_core.py" content-review --run "RUN" --ref V001 --signals
python "$HOME/.claude/static-studio/scripts/static_core.py" inspect-window --run "RUN" --ref V001 --from 12:03 --to 12:09 --why "a fast insert"
python "$HOME/.claude/static-studio/scripts/static_core.py" content-review --run "RUN" --ref V001 --file "RUN/20-analysis/content/V001-draft.json"
# Agents write evidence-grounded 20-analysis/cards/V###.json, notes and content reviews. Then the niches (01):
python "$HOME/.claude/static-studio/scripts/static_core.py" niche-evidence --run "RUN"
#   -> read 20-analysis/niche-evidence.md whole; write 20-analysis/niche-map.json and niche-synthesis.md.
python "$HOME/.claude/static-studio/scripts/static_core.py" niche-check --run "RUN"
#   -> present the niches; the user picks one (or delegates the pick).
python "$HOME/.claude/static-studio/scripts/static_core.py" niche-lock --run "RUN" --niche N2 \
  --user-words "the engineering one"
# The length (03): an ESTIMATE until the voice is recorded; the recording then sets the film's length and its exact
# timeline. Standard from one comparable cohort of the locked niche (its why_comparable goes in as forms_why): the
# lock says basis "estimate" with expected_range_s, and no later check holds the film to its seconds.
# Never pass --pace-wpm here: length computes it automatically from the references' own
# Whisper transcripts (pure narration time, timestamps stripped). A manual number is a guess: it needs --pace-why (03).
python "$HOME/.claude/static-studio/scripts/static_core.py" length --run "RUN" --video 1 \
  --mode standard --cohort-id "engineering-investigations-12min" --refs V001,V002 --language en
# Own length: --mode own --minutes 18 (its references from the locked niche): the user's own figure, a commitment
# the checks hold the film to, as before. A run made before niche discovery
# (no niche_discovery in state.json) still matches labels: --niche "..." --story-form "..." or --cohort-id.
# A committed length changes only on the user's approval: the same command with --revise "why" --user-approved
# "<their own words>" (the old lock is kept in the new one's history; 03). A length the story set is the director's
# to re-lock before narration is recorded: length --mode story --minutes N --revise "why" (an estimate too: it is
# re-locked when the story's size changed, never to chase a new guess of the pace).
# Creative direction FIRST (10): 40-plans/video-01/direction.json (evidence, two or more approaches, strategy,
# the treatments with sample moments: two to four on record), a blind read of them, the decision, the lock.
python "$HOME/.claude/static-studio/scripts/static_core.py" review-packet --run "RUN" --video 1 --kind treatment
#   -> spawn ONE fresh agent: "Read only <packet> and follow it exactly." It writes the findings file.
python "$HOME/.claude/static-studio/scripts/static_core.py" review-record --run "RUN" --video 1 --kind treatment
#   -> answer every finding in reviews/treatment-r1-answers.json; write direction.json -> decision.
#   -> where the story sets the length (03): lock the chosen treatment's own length now; tell the user the figure.
python "$HOME/.claude/static-studio/scripts/static_core.py" length --run "RUN" --video 1 --mode story
python "$HOME/.claude/static-studio/scripts/static_core.py" direction-lock --run "RUN" --video 1
# Agent writes blueprint, beat-map (with each beat's direction), script and editorial-review from the treatment.
# The opening contest (10 §4): opening.json holds the openings that begin somewhere really different (two to four on
# record, or single_opening_why); one blind packet per fresh reader.
python "$HOME/.claude/static-studio/scripts/static_core.py" opening-packet --run "RUN" --video 1 --readers 2
python "$HOME/.claude/static-studio/scripts/static_core.py" opening-read --run "RUN" --video 1      # or one static-cold-reader agent per packet
python "$HOME/.claude/static-studio/scripts/static_core.py" opening-record --run "RUN" --video 1    # then opening.json -> decision
# The cold read: a fresh agent reads only the bare script.
python "$HOME/.claude/static-studio/scripts/static_core.py" review-packet --run "RUN" --video 1 --kind script
python "$HOME/.claude/static-studio/scripts/static_core.py" review-record --run "RUN" --video 1 --kind script
#   -> answer every finding; a major one: revise, then a round-2 packet for a NEW agent.
python "$HOME/.claude/static-studio/scripts/static_core.py" plan-check --run "RUN" --video 1
#   -> a script more than 15% above its first whole draft is asked what the added lines carry (never "the length"):
#      plan-check --run "RUN" --video 1 --grew-for "the second depot move could not be followed without them"
# The film on one page, beat by beat, and the places to look (reads the run; later also its pictures and sound):
python "$HOME/.claude/static-studio/scripts/static_core.py" run-sheet --run "RUN" --video 1 --out "RUN/40-plans/video-01/run-sheet.md"
# How the comparable narrators speak and pause (same yardstick later used on the voice):
python "$HOME/.claude/static-studio/scripts/static_core.py" pace-profile --run "RUN" --video 1
# Voice: five candidates described by the narrator this story needs (character, register, age,
# accent: the locked treatment's narrator). A preview's pace does not predict the real pace; the agents
# can't listen: compare descriptions, transcripts and measured_delivery; the user may listen and overrule.
python "$HOME/.claude/static-studio/scripts/static_core.py" voice-candidates --run "RUN" --video 1 \
  --count 5 --design 2 --design-description "<the locked treatment's narrator: character, register, age, accent, delivery>" \
  --design-text "A sample of the actual script, 100-1000 characters, read exactly as it will be sent."
#   (Voice Design is billed: without --execute the designs are only priced.)
# The narrator for THIS video's treatment: voice, model, both settings and the reason (the settings are ElevenLabs'
# narration preset, 0.7 / 0.5; another value only for a reason heard on this narrator: 05).
python "$HOME/.claude/static-studio/scripts/static_core.py" voice-pick --run "RUN" --video 1 \
  --voice-id "ID_FROM_CANDIDATES_JSON" --name "Narrator name" --settings '{"stability":0.7,"similarity_boost":0.5}' \
  --reason "the treatment's narrator: warm, dry, unhurried; this voice holds that register without strain"
# Optional, billed, approved first: a controlled trial (each question changes one thing). Priced without --execute.
python "$HOME/.claude/static-studio/scripts/static_core.py" narration-trial --run "RUN" --video 1 \
  --plan "RUN/60-voice/video-01/trials/trial-01/plan.json" --check-balance
# After the user's yes: one take at a time; the same command again continues after any stop.
python "$HOME/.claude/static-studio/scripts/static_core.py" narration-trial --run "RUN" --video 1 \
  --plan "RUN/60-voice/video-01/trials/trial-01/plan.json" --execute [--takes P1-A,P1-B]
# Dry run NEVER charges money. Voice, model and settings come from the video's voice lock.
python "$HOME/.claude/static-studio/scripts/static_core.py" tts --run "RUN" --video 1
# Only after the user has approved the voice and the credit cost: the first paid recording is a
# representative calibration (05, step 3): part 1 when it shows the whole performance (paid once, kept),
# else a short narration-trial of chosen passages first. The tool refuses more parts before the voice is measured.
#   tts ... --max-parts 1 --execute
python "$HOME/.claude/static-studio/scripts/static_core.py" narration-measure --run "RUN" --video 1
#   -> it also writes what this narrator did with each cue and each punctuation mark into the shared voice record.
# What is known about every cue on this narrator, and how long they pause at each mark (reads only; free):
python "$HOME/.claude/static-studio/scripts/static_core.py" voice-cues --run "RUN" --video 1
#   its "catalogue" lists every tag by kind beside what this narrator did with it (tried or untried); before a narrator
#   is chosen, the same list alone: voice-cues --catalogue
#   a person's listening, in their own words: voice-cues ... --heard "[deadpan]" --verdict works|no_effect|wrong --words "..."
#   the lines a trial's listening page collected, whole (each pick read against the answer key and kept as the pick it was):
#   voice-cues --run "RUN" --video 1 --answers @answers.txt
#   what a finished, measured narration showed about its narrator, added to the shared record (the run is only read):
#   voice-cues --run "RUN" --video 1 --learn [--name "Narrator name"]
#   what a recorded trial showed (each way of pausing, each cue, what two identical takes differ by), added the same way:
#   voice-cues --run "RUN" --video 1 --learn --trial TRIAL_ID [--name "Narrator name"]
python "$HOME/.claude/static-studio/scripts/static_core.py" plan-check --run "RUN" --video 1   # the length from the real pace
#   tts ... --execute                      (the rest; finished parts are kept)
#   tts ... --rerecord-changed --execute   (after editing lines, a pronunciation change, a voice revision or a
#                                           narrator change: only those parts)
#   tts ... --rerecord-parts 2 --reason "L105 not heard on its own window either" --execute
python "$HOME/.claude/static-studio/scripts/static_core.py" audio-check --run "RUN" --video 1
python "$HOME/.claude/static-studio/scripts/static_core.py" narration-measure --run "RUN" --video 1   # line times, every line heard
#   narration-measure ... --confirm L105 --reason "the user listened at 07:01 and heard the line"
# Every planned pause next to the gap the voice really left there; previews of one moment for the user's ears:
python "$HOME/.claude/static-studio/scripts/static_core.py" holds --run "RUN" --video 1
python "$HOME/.claude/static-studio/scripts/static_core.py" holds --run "RUN" --video 1 --preview L042 --totals 1.1,1.8
# Each one decided: the WHOLE silence after the line (the voice's own gap included), or --no-hold, and why.
python "$HOME/.claude/static-studio/scripts/static_core.py" hold-decide --run "RUN" --video 1 --line L042 \
  --stage narration --total 1.4 --reason "the map finishes drawing the route; longer and the next line waits"
# The size this film is made at (04, "The film's size"): 2560x1440, or 1920x1080 when the user asks, before the run's first picture.
python "$HOME/.claude/static-studio/scripts/static_core.py" film-size --run "RUN" [--size 1920x1080]
# The look every still carries, after direction-lock and the style bible (example words, not a default; a change: --why):
python "$HOME/.claude/static-studio/scripts/static_core.py" style-lock --run "RUN" --video 1 \
  --style-prompt "gouache illustration, warm muted palette" --departs-when "photorealistic, flat vector, neon" \
  --palette "#8A5A3C,#D9C7A3"
python "$HOME/.claude/static-studio/scripts/static_core.py" shot-check --run "RUN" --video 1   # before stills; retime-shots refuses a failing plan
# The real things the film shows (a person, a brand, a product, a logo, a building, a place, a machine, a map, an
# interface, a document, a historical object; 04):
# written once in 30-research/video-01/real-things.json, then listed with what each still needs. --compared records a
# reference drawing looked at beside the real thing. Nothing is downloaded and no authentic file is placed in a film.
python "$HOME/.claude/static-studio/scripts/static_core.py" real-things --run "RUN" --video 1
python "$HOME/.claude/static-studio/scripts/static_core.py" real-things --run "RUN" --video 1 --compared R01 \
  --how "beside the maker's own product page in the browser pane, at the same size" --differences "none seen"
# The paper of every drawn scene (a shot with `ground` in place of a prompt; 04), made by the drawing tool, never by
# the image model, and recorded as that shot's still:
python "$HOME/.claude/static-studio/scripts/static_core.py" ground-stills --run "RUN" --video 1
# This film beside its models (10 §1): the picture plan now, the mix after sound-review, a finished file with --file.
python "$HOME/.claude/static-studio/scripts/static_core.py" beside-models --run "RUN" --video 1 [--file "C:/videos/final.mp4"]
# The same gate the image and music workers run before they load anything (free), and the direction each item carries out:
python "$HOME/.claude/static-studio/scripts/static_core.py" media-check --job "RUN/60-visuals/video-01/stills-job.json" --kind stills
# Only when the shot plan has shots that move (04): one take per shot from its own finished, looked-at still (the same
# gate, --kind clips), a motion sheet read for each, and after retime-shots each kept take cut to its shot (no GPU).
python "$HOME/.claude/static-studio/scripts/director_kit.py" clip-jobs --run "RUN" --video 1
python "$HOME/.claude/static-studio/scripts/director_kit.py" clips --run "RUN" --video 1 run --todo 3
python "$HOME/.claude/static-studio/scripts/director_kit.py" clips --run "RUN" --video 1 sheets
python "$HOME/.claude/static-studio/scripts/director_kit.py" clips --run "RUN" --video 1 cut      # after retime-shots
# After a meaningful direction change (direction-lock --revise lists outdated_now): update each piece, or keep it on record:
python "$HOME/.claude/static-studio/scripts/static_core.py" direction-reapprove --run "RUN" --video 1 \
  --artifact shot-plan --reason "why it still serves the locked treatment"
python "$HOME/.claude/static-studio/scripts/static_core.py" retime-shots --run "RUN" --video 1   # only decided holds
# With the stills: each held silence decided again with its shot (holds --preview shows the still); then
# retime-shots again: the edit plan carries each decision's length, bed and transition, and capcut-build refuses a
# plan timed before the decisions in force.
python "$HOME/.claude/static-studio/scripts/static_core.py" hold-decide --run "RUN" --video 1 --line L042 \
  --stage picture --total 1.4 --bed continues --reason "the route is still being drawn for the whole silence; it holds"
# Agent makes/records CapCut project (edit-plan narration_for_edit at 0 s, speed 1, untrimmed; stills at the retimed
# shot times) and writes project-derived timeline.json, naming the project in capcut_draft.
python "$HOME/.claude/static-studio/scripts/static_core.py" timeline-check --run "RUN" --video 1
# The sound of the checked project, measured from the run's own files (no model, no verdict): each piece of music
# against the voice where it plays, cut-offs, the air at the turns, names heard differently. Look before exporting.
python "$HOME/.claude/static-studio/scripts/static_core.py" sound-review --run "RUN" --video 1
# The export's sound to the loudness the references are mastered at (the picture copied, the export kept):
python "$HOME/.claude/static-studio/scripts/static_core.py" master-sound --run "RUN" --video 1 \
  --file "RUN/80-deliverables/video-01/export/final.mp4" --out "C:/videos/final.mp4" --target-lufs -14 \
  --refs V006,V030 --why "both length-lock references are mastered at -14 LUFS; the export plays at -23.5"
# Only after an actual MP4 is accessible:
python "$HOME/.claude/static-studio/scripts/static_core.py" export-check \
  --run "RUN" --video 1 --file "C:/videos/final.mp4" --deep
# The sound measured in THIS file (what the audience gets), and the listening sheet for the user: the few passages
# where only a person's ears can decide. release-check asks for it. (--out DIR on a finished run: the run is only read.)
python "$HOME/.claude/static-studio/scripts/static_core.py" sound-review --run "RUN" --video 1 --file "C:/videos/final.mp4"
# The final watch review of THIS file: watch sheets, a fresh reviewer, answers, then every gate at once.
python "$HOME/.claude/static-studio/scripts/static_core.py" av-profile --run "RUN" --video 1 --file "C:/videos/final.mp4"
python "$HOME/.claude/static-studio/scripts/static_core.py" review-packet --run "RUN" --video 1 --kind final --file "C:/videos/final.mp4"
python "$HOME/.claude/static-studio/scripts/static_core.py" review-record --run "RUN" --video 1 --kind final
python "$HOME/.claude/static-studio/scripts/static_core.py" release-check --run "RUN" --video 1 --file "C:/videos/final.mp4" --record
# Which file is the deliverable and what stands between the project and it (reads only; --file F: what that file is):
python "$HOME/.claude/static-studio/scripts/static_core.py" deliverable --run "RUN" --video 1
# What a person did with that file, in their own words (never written for them):
python "$HOME/.claude/static-studio/scripts/static_core.py" human-review --run "RUN" --video 1 --file "C:/videos/final.mp4" \
  --kind listened --user-words "the words the user said" --answers "RUN/80-deliverables/video-01/listening-sheet.json"
python "$HOME/.claude/static-studio/scripts/static_core.py" status --run "RUN"
```

`status` reports each video's stage from its recorded gates, never a stored guess: `planning`, `direction_locked`,
`script_checked`, `narration_recorded`, `narration_measured`, `stills`, `edit_checked`, `exported`, `released`. It sets
`state.json`'s `stage` to what the records say (the run's stage is its least advanced video's), both ways: a film
rebuilt after its release no longer reads `released` (`stage_was` and `stage_note` say what changed; `status --look`
reports the same and writes nothing). A passing `plan-check` advances it too. `released` means a mastered file passed
`release-check --record`; `deliverable` says which file that is.

## Content review (agent written; `content-review` checks and saves it)

`20-analysis/content/V###.json`, one per reference, timestamps in `mm:ss` (or `h:mm:ss`, or seconds):

```json
{"looked_at": "every watch sheet and shot sheet, the whole transcript, full frames where it mattered; a closer look at 12:03-12:09",
 "segments": [
   {"id": "S1", "from": "12:03", "to": "12:41", "kind": "religion_superstition", "category": "superstition",
    "what": "a soldier reads an omen in the crows before the attack", "role": "sets up the dread of the night attack",
    "evidence": "said at 12:05-12:20; frames 12:10-12:30 show the birds", "confidence": "sure", "action": "exclude",
    "depends": [{"from": "18:40", "to": "18:55", "why": "the payoff recalls the omen"}],
    "avoid": ["omen", "crows foretelling death"]},
   {"id": "S2", "from": "25:10", "to": "25:30", "kind": "safety", "category": "graphic_injury", "severity": "high",
    "what": "a close view of a wounded soldier's injury", "role": "shows the cost of the crossing",
    "evidence": "frames 25:12-25:26 and a closer look at 10 fps", "confidence": "sure", "action": "restrict_visuals",
    "why": "the cost is told by the count and the faces, never the wound"}],
 "story_without_exclusions": {"status": "bridged", "note": "the dread before the attack comes from the weather and the silence instead"},
 "usable": "the cold open, the 6-second hold before each reveal, the map transitions"}
```

`kind` is `safety` (with a `category`: graphic_injury, distressing, self_harm, dangerous_acts,
sexual_violence_exploitation, sexual_content_minors (sexual content involving a minor, always excluded; a child in an
ordinary scene is not a safety segment by itself, since every person this pipeline pictures is a clearly adult
figure), hate_extremism, nudity_indecency, other; and a `severity`) or one of the user's
creative exclusions, `religion_superstition` (religious or superstition) and `holiday` (holiday), which carry no
severity: they are not harm. `action`: `exclude` (with `avoid`; `depends` for what goes with it), `restrict_visuals`
(safety only) or `keep`, each with `why` (an exclusion: why restricting is not enough, or why it is a device and not a
plain fact). `avoid` is required on an exclusion and optional on a restriction (what must never be shown); both are
then flagged in script lines and picture prompts (the readers get only the standing house rules, never these). Optional `not_segments`:
`[{"at": "mm:ss", "what": "...", "why": "..."}]`, things looked at and cleared. `sexual_content_minors` is always excluded; `high` is never kept as it is; `low` is never excluded;
`evidence` cites the times seen or heard (mm:ss); every `unsure` segment needs a closer look (`inspect-window`)
overlapping it; the shot sheets must exist
(`--shot-sheets`, `20-analysis/content/V###-shots/`: `sheet-NNN.jpg` and `index.json` with each shot's start, end and
the time of the frame shown). The saved file adds the frames the review was made on, the closer looks taken (found on
disk, not typed) and how many shot sheets there were. `content-review --status` lists every
reference's review.

A closer look (`inspect-window`) writes `20-analysis/inspect/V###/<from>-<to>@<rate>/` with its frames (each at its
own `t_s`), `sheet.jpg` and `index.json` (window, rate, why, the words said). `--remove` deletes the frames and keeps
the index. Every picture of an edit: `content-review --video NN --pictures --file looks.json` with
`{"never_show_checked": true, "looks": [{"file": "60-visuals/video-01/S01.png", "result": "clean", "people": "none",
"note": "a ridge road in snow at dawn, two trucks, nobody in sight"}]}` (a picture whose shot names a real thing, `shows_real`, also answers `"accuracy": {"matches": true|false, "note": "five
words or more: what was compared with what"}`, and `matches: false` is an `issue` of the category
`inaccurate_real_thing`: the still is made again or the thing is drawn, never left near enough; an `issue` also names its `category`, which is
`people_not_asked_for` when someone appears that the still's prompt does not ask for and `malformed_being` when a person, an animal or any other creature in it is wrongly formed, in whatever style (04, "Living beings, properly formed"), `wrong_lettering` when lettering or a number in it does not read as it was asked for, and `physically_wrong` when a thing, a grip or a contact in it could not be (04, "Shown accurately"); `people` is required for a still
whose record carries a `people_question`: `"none"`, or no one, nobody, no people, a note may follow, or who appears; `never_show_checked` is
required while the cited references' reviews rule anything out); `content-review --ref V### --archive` moves a review
and its closer looks to `20-analysis/content-archive/V###-r<n>/` before a blind second review; saved in `60-visuals/video-NN/content-looks.json`
with each file's hash and the content reviews it was checked against (`themes_sha256`: when those change, the timeline
asks for the looks again); `release-check --thumbnail FILE` requires the thumbnail's look clean. Treatment and
beat-map text that names what a cited reference's review cut is rewritten, or carries a recorded context:
`"content_context": [{"where": "treatment T1" | "beat B03", "theme": "excluded_theme:V001/S2", "context": "<six words or
more>"}]`, in direction.json for a treatment and in beat-map.json for a beat.

## Reference cards (agent generated)

Create `20-analysis/cards/V001.json` for every unique video in `00-inventory/references.json`. Required minimum: `reference_id`, `niches` (what the video is about: its subject matter, a list), `story_form` (how it tells it: one primary form), and `viewer_experience` (list of timed meaningful moments); `viewer_reward` keeps what the viewer comes for apart from the rest (01). The analysing agent leaves `cohort_id` out: comparable cohorts are decided in the niche map, with every reference in view. The detailed suggested schema is in manual 01; include actual timestamps, source vs interpretation, script delivery, shot/form analysis and tradeoffs, and the craft fields (01, "The card is the craft record every later agent works from": `structure_map`, `opening_anatomy`, `plants_and_payoffs`, `writing_craft`, `explanation_craft`, `visual_inventory`, `sound_map`, `ending_anatomy`, `title_thumbnail_anatomy`, `research_and_accuracy`, `bar_to_beat`, and a `category` on each of the `transferable_devices`). No tool requires them; a card without them stays valid.

## Analysis plan and niche discovery (`analysis-plan`, `niche-evidence`, `niche-map.json`, `niche-check`, `niche-lock`)

`20-analysis/agents/plan-r<n>.json` (written by `analysis-plan`, one per round): `basis: "reading work only"`, the
`settings` used, `total_load`, and `batches` `[{agent: "r1-a1", refs: [{ref, duration_s, watch_sheets, shot_sheets,
transcript_words, inspect_candidates, load}], load, minutes, brief, todo, spawn_prompt}]`, with `balance` and
`not_measured_yet`. No subject, niche or format appears in a plan.

`00-inventory/reference-set.json` (written by `reference-set`, 01 "Every reference is used"): `set_aside` `{V###: {file,
why}}`, `why`, `decided_by` (`user` with `user_words`, or `director`), `decided_at`, `references_at_decision` and
`history` (each earlier choice). A reference added by a later `scan` is in the working set. The niche evidence then
carries `set_aside` (the ids) and covers the working set only.

`20-analysis/niche-evidence.json` and `.md` (written by `niche-evidence`): `references` in reference order, each
`{ref, file, card, language, subject{niches, editorial_summary, title_promise}, format{story_form, hook},
viewer_reward{reward, from}, visual_style{visual_medium, cuts_per_min, shot_median_s, moving_time_share},
narration{narrator_character, speech_rate_wpm, pitch_range_st, longest_pause_s, pauses_0_8s_plus_per_min,
silence_share, gap_level_db}, runtime_and_pacing{duration_s, minutes, longform, words, rate_p10_p90_wpm},
content{excluded, excluded_n, restricted_n, story_without_exclusions}, sound{integrated_lufs, true_peak_dbtp,
loudness_range_lu, narration_lufs, music_lu_under_voice, music_within_30_db_share, music_alone_s, music_moves_per_min,
silent_pauses, ...}}` (`sound`: the `summary` of `20-analysis/sound/V###.json`, empty before `sound-profile`), plus
`cards_sha256` (what the evidence was made from). It holds no time and no batch: the same cards give the same evidence.

`20-analysis/niche-map.json` (the director writes it, 01):

```json
{"niches": [
  {"id": "N1", "name": "How great structures stand up",
   "identity": "the engineering of bridges, towers and dams, told through the problems their builders had to beat",
   "boundary": "stops being this niche when the structure is only a backdrop: travel, biography or architecture as style",
   "viewer_reward": "[I] a hidden force made visible, and seeing why the obvious design would have failed",
   "members": [{"ref": "V104", "role": "core", "why": "one suspension bridge's failure told as a puzzle about wind"},
               {"ref": "V109", "role": "core", "why": "a dam's near-collapse investigated hour by hour"},
               {"ref": "V107", "role": "core", "why": "the history of dams told through five floods they had to hold"},
               {"ref": "V102", "role": "overlap", "why": "a city's water system; it is also about public money"}],
   "formats": [{"form": "single-failure investigation", "refs": ["V104", "V109"]},
               {"form": "chronological history through test events", "refs": ["V107"]},
               {"form": "systems explainer", "refs": ["V102"]}],
   "comparable_cohorts": [{"id": "engineering-investigations-12min", "refs": ["V104", "V109"],
                           "why_comparable": "both single-case investigations told as a puzzle, 11-13 min"}],
   "evidence": [{"ref": "V104", "at": "02:10", "observed": "the obvious fix is drawn first, then crossed out as the wind diagram builds"}]}],
 "outliers": [{"ref": "V111", "why": "a 3-minute workshop tip whose audience no other reference shares"}],
 "shared_across_niches": [{"dimension": "format", "what": "second-person simulation", "refs": ["V103", "V106", "V110"],
                           "note": "a way of telling shared by three niches, not a niche"}],
 "notes": "anything the director wants the next reader of the map to know"}
```

(The values are an example of the form, not a niche to reuse.) `niche-check` writes `20-analysis/niche-check.json`:
`ok`, `issues` (form and traceability: every reference a member or an outlier, a reason per member, a core member per
niche, formats, evidence and cohorts naming members only, the evidence current), `warnings` (a niche that is exactly
one analysis batch, or all from one; a cohort that gives no Standard length as it stands; evidence laid out
before every analysis was finished), and `facts`: `niches`, `outliers`, `in_several_niches`, `members` (core and
overlap per niche), `cohorts` (`{id: {niche, refs, durations_s, median_s, standard_s, standard_min, spread_ratio,
speech_rate_wpm, story_forms, languages, length_would_refuse}}`) and `batches_per_niche`.

`20-analysis/niche-lock.json` (written by `niche-lock`): `niche_id`, `name`, `identity`, `boundary`, `viewer_reward`,
`members` `[{ref, role, why}]`, `formats`, `comparable_cohorts` (with their facts and `why_comparable`), `map_sha256`,
`evidence_sha256`, `user_words`, `decided_by` (`user`, or `director` on the user's delegation with `why`),
`locked_at`, and `refreshed` (each `--refresh`: when, why, the members before). `state.json` carries
`selected_niche` (the name), `selected_niche_id` and `niche_discovery`. `length-lock.json` then records `niche` (the
name), `niche_id`, `niche_lock_sha256` and the `cohort_id` it used.

`20-analysis/niche-shapes/<niche id>.json` (written by `niche-shape`, each niche of the map or `--niche N1`; counted from the members' cards, decides nothing): `niche`, `made_at`, `members` (`[{ref, role, minutes, words, wpm, sections: {count, median_s, longest_s}, new_things: {count, every_s, longest_s}, setups_paid: {count, median_distance_s}, key_moments: {count, first_at_s, longest_between_s}, first_reward_s, tail_after_last_payoff_s}]`; a card without a list leaves that measure out) and `across` (each measure's `low`, `middle`, `high` and `members` over the core members). The creative profile says in words what it means ("How much a video here carries", 02); the director's `outline.md` sets the film beside it in a block "What this film carries, beside the niche" (10 §4), plain text, no schema.

`40-plans/video-01/length-lock.json` also says what kind of figure it holds (03): `basis: "estimate"` with `rule` and
`expected_range_s` (`[low, high]`, from the paces the references' narrators really speak at) for the story's own length
and the standard length, so `target_length_s` and `target_words` are planning figures and the recorded narration is the
film's length; a lock made with `--mode own` carries no `basis` and stays the user's commitment, as does every lock
written before 2026-12-06. `pace_profile.references` keeps each reference's `words`, `wpm`, `overall_wpm` and
`pause_share`: the words are what the script's substance is measured against.

## Blueprint and exact script (agent generated)

Minimal `40-plans/video-01/blueprint.json`:

```json
{
  "audience_promise": "An answer specific enough to be worth a 12-minute watch",
  "narrative_approach": "Decision-reconstruction narrative following a commander through incomplete information",
  "why_this_length": "The answer requires three meaningful discoveries and context",
  "original_angle": "Follow the overlooked supply decision, not just the battle",
  "audience_knows": "Knows the war happened and roughly when; not the units, the ground or how supply worked",
  "ending_payoff": "The constraint found in B02 settles the choice the viewer weighed in B01: the plan was never possible, so the blame moves from the commander to the map (from this story's own material; a video whose value builds up instead gives reward_shape)",
  "visual_grammar": "Earth-tone maps, aerial diagrams, restrained artifact illustration",
  "factuality": "factual",
  "central_question": "What did the participants know at the decisive moment?",
  "human_lens": "What a planner can and cannot know from one report",
  "chapter_outline": [{"id": "B01", "purpose": "orient"}, {"id": "B02", "purpose": "complicate"}]
}
```

`40-plans/video-01/script.json`:

```json
{
  "language": "en",
  "pace_wpm": 190,
  "lines": [
    {"id": "L001", "text": "Start with a meaningful, specific opening line."},
    {"id": "L002", "text": "A turn the story wants to land. [pause]", "pause_total_s": 1.5, "pause_via": "tag",
     "pause_purpose": "the narrator weighs the cost before going on: a hesitation in the telling",
     "pause_picture": "the same map, the crossing circled", "pause_sound": "the bed goes on, quieter"},
    {"id": "L003", "text": "The next line opens after it, as the review decided.",
     "note": "for the team only: never sent, never spoken"},
    {"id": "L004", "text": "The closing line.", "pause_total_s": 3.0, "pause_via": "edit",
     "pause_purpose": "the last picture stays while the ending settles",
     "pause_picture": "the supply road at dusk, empty, held while the last line settles",
     "pause_sound": "the bed resolves on its last phrase, then the end"}
  ]
}
```

`pace_wpm` above (190) is an example number, not a universal default. So are the pause lengths: each is set by its own moment and decided again on the recorded voice and the picture, never copied. Who makes each pause follows the order of choice (03, 05): the sentence and its punctuation first, a pause the voice performs (`pause_via: "tag"`, an ellipsis) where this narrator's record shows it works, an edit hold (`"edit"`) only for time the picture or the moment needs that the voice does not give. Write this run's own measured value: `length-lock.json`'s reference-measured figure before a voice is picked, then the voice's real one (`60-voice/video-NN/voice-lock.json` → `measured.wpm`) once its first part is measured. `text` is sent exactly as written, inline tags included, and tags are not counted as words; it holds nothing else (no SSML, braces, asterisks, stage directions in parentheses, notes in brackets or IPA). The sections of `editorial-review.md` the checks read ("Delivery and tags", "Content flags", "Comprehension", "Pace") are in 03.

`40-plans/video-01/pronunciation.json` (optional; only the words the voice may say wrong):

```json
{"terms": [
  {"term": "Hagaru", "say": "/həˈɡɑːruː/", "how": "ipa", "confidence": "likely",
   "source": "the standard romanisation guide for Korean place names"},
  {"term": "Yudam-ni", "say": "Yoo-dahm-nee", "how": "respell", "confidence": "uncertain"}
]}
```

Fields and use: 05, "Pronunciation". Only what is sent changes: the script and captions keep the canonical spelling.

`40-plans/video-01/beat-map.json`:

```json
{
  "target_length_s": 720,
  "beats": [
    {"id": "B01", "start_s": 0, "end_s": 92,
     "line_start": 1, "line_end": 18,
     "narrative_job": "Present a real dilemma and its stakes",
     "experience": "Curious and slightly uneasy: the easy answer is about to fail",
     "narration_direction": "Warm and quick, a friend setting up a puzzle; one dry aside",
     "pace_relative": "faster", "level_relative": "same", "energy_relative": "livelier",
     "delivery_plan": "short questions and a list of three carry the speed; [amused] on L009 for the dry aside, which this narrator has not been tried on, so the calibration part carries it; no pause before L018",
     "visual_intent": "Show relative position and scale via a map; hold it while the words move on",
     "sound_direction": "Light bed, out at the last line",
     "pace": "brisk, then one held breath",
     "viewer_question": "Why did the obvious solution fail?"},
    {"id": "B02", "start_s": 92, "end_s": 220,
     "line_start": 19, "line_end": 55,
     "narrative_job": "Reveal the first hidden constraint",
     "experience": "The 'oh' of seeing why it was never going to work",
     "narration_direction": "Slower, plainer; let the picture explain",
     "pace_relative": "slower", "level_relative": "quieter", "energy_relative": "calmer",
     "delivery_plan": "longer sentences ending on full stops slow it; the voice is left alone until L054, where an ellipsis gives the breath before the constraint is named (the voice record shows what an ellipsis buys on this narrator)",
     "visual_intent": "Reconstruct logistics and compare alternatives with a drawn overlay",
     "sound_direction": "The light figure walks under the explanation and stops before the constraint is named",
     "pace": "unhurried",
     "key_moment": "the constraint revealed",
     "carries": ["R1"],
     "significance": {"matters_because": "the plan everyone trusted could never have worked, so the choice the viewer weighed in B01 was made blind",
                      "reward": "the oh of seeing the hidden constraint"},
     "depends_on": [{"what": "the choice and what it was meant to achieve", "from": "B01"}]}
  ]
}
```

A passing `plan-check` writes `40-plans/video-01/plan-check.json`: `{"checked_at", "beats": {"B02": {"sha", "lines_sha",
"lines"}}, "pacing": {...}, "history": [{"at", "kept"}]}`, each beat's direction hash and its lines' text hash; `pacing` keeps the pacing evidence that check saw (each weighed narrator as measured, the script's density, the relevant range, the forecast across it, the voice pace that fits the lock as a forecast, never a target, and what the comparison left out: `not_weighed`, the niche's measured narrators decision.pacing never names, and `relevant_unmeasured`; advisory facts). A beat whose direction
changed since, while its lines did not, is flagged (`beat_B02_changed_since_its_lines_were_checked`) until its lines are
revised or `plan-check --keep "why they still fit"` is recorded in `history`.

Optional, for a film that mixes grounds (02, "A film that mixes grounds is told as one thing"): a beat may say what it
stands on, `"reality": "recreated" | "real_incident" | "measured_finding" | "instruction"`, and the beat where the
ground changes names the line that tells the viewer, `"switch_line": "L031"`. A beat left unmarked keeps the ground
of the one before, and an ordinary film marks nothing. `plan-check` lists a change no line announces
(`creative.ground`: the grounds by beat and each change) as a place to look, never an issue.

`plan-check` also answers with `readiness` (the checks, what the director judged and closed, the audience: 06),
`look_first` (the free looks not yet taken, a script read more often than the process asks, a script that only lost
material between reads, a change of ground nobody announces) and, under `creative`, `early_looks`, `script_reads`
(reads, major findings per read, words and lines since the first read) and `ground`. The shelf or the paper cut left
out for a reason: `craft-choices.json`, `{"measure": "shelf" | "paper_cut", "why": "twelve words or more"}`.

Each beat's `pace_relative` (`slower` | `same` | `faster`), `level_relative` (`quieter` | `same` | `fuller`) and
`energy_relative` (`calmer` | `same` | `livelier`) say what the voice does there against the film's usual, and
`delivery_plan` (eight words or more) says what gets it there: the sentence's shape, punctuation, a named cue on named
lines, a performed pause, or the voice left alone and why (05, 10 §4). `start_s`/`end_s` are optional under an
estimated length: a beat is tied to its lines, and its seconds come from the recording. `plan-check`'s output also
carries `cue_evidence` (every cue of the script with what is known about it on the locked narrator: `tier`, `says`,
`measured_here`, `heard_by_a_person`, `where`; 05) and, under an estimate, `length`: `{basis, substance: {script_words,
references_words, share_of_shortest, under, over}, estimate: {low_s, high_s, basis: measured | narrator_history |
references | planning_pace, paces_words_a_minute_overall, says}, first_estimate_s, reading}`.

**These snippets are schema examples, not executable complete 12-minute scripts**. A real plan must have sufficient original words, all lines covered by a gap-free map (to exactly the committed length when the user gave their own minutes; under an estimate the map covers every line and carries no seconds), an actual editorial review and complete audio. Copying these snippets alone should correctly fail `plan-check`.

**Examples from one kind of film.** Most examples in this manual follow one factual history story (a commander's supply
decision); the topic-discovery example below is a geography phenomenon. They show each file's shape, not how another
kind of video is built. How the same fields might read elsewhere (illustrations, not templates):

- A tutorial (fixing a door that will not close): `payoff.shape` `progressive`, each step leaving one cause found and
  fixed; the blueprint gives `reward_shape` ("each step removes one cause, so a viewer who stops at any step has
  something fixed"); no key moment is invented, and several beats carry the payoff value.
- A science explainer (why the sky is blue at noon and red at dusk): `builds_to` a mechanism understood; the
  `ending_payoff` is where one cause explains both colours, and that beat is the key moment, its `depends_on` naming the
  beat that showed sunlight holding every colour.
- A comedy (a man who cannot stop apologising): `several`, each escalation paying its own laugh; `factual: false`, its
  material made up for the joke; the blueprint's `reward_shape` says how the laughs grow, and the biggest turns are key moments
  whose `significance.reward` is the laugh and whose `depends_on` names the setup it pays.

## Audio manifest (automatically produced with paid TTS)

Under `50-audio/video-01/`, the TTS tool creates `manifest.json`: voice/model/language, `voice_lock` (the setup recorded with), `chunks` (line ranges, the `beats` each part carries, `text_sha256` of the canonical text and `sent_sha256` of exactly what was sent, characters), `finished_parts`, `part_revs` (the direction revision each part was recorded under), `part_records` (per finished part: voice, model, settings, voice revision, treatment, direction revision, both fingerprints, the context sent with it, the request id, the credits billed (`credits_billed`) and `recovered_from_history`) and `status`. Completed parts reside in `part-001.mp3` etc. An all-parts-complete pass generates `narration.wav`. Re-recording a part, re-chunking and what `audio-check` refuses are in 05 (`tts --max-parts 1 --execute` leaves `mode: partial_by_design_max_parts`; an archived folder is `video-NN-archive-<time>`).

`logs/elevenlabs-ledger.jsonl` (the run's spend record, two lines per billed request: narration parts, probes, trials, Voice Design): first `{"phase": "pending", "attempt_id", "at", "kind", "video", "part" or "trial"/"run"/"budget", "model_id", "voice_id", "characters", "context_characters", "max_credits", "balance_before", "request_sha256", "pid"}` before it is sent, then the same with `"phase": "done"`, `"ok", "error", "outcome", "request_id", "character_cost_header", "balance_after", "delta"` and, for a trial, `"credits_billed"` (a request cut off by a crash keeps only its pending line; one recovered from the account history gets `"phase": "recovered"`). `outcome` is `completed`, `failed` (a 4xx: answered before any work, never billed), `uncertain` (a timeout, a lost connection or a 5xx) or `charged_incomplete` (billed, the answer unusable). An attempt whose outcome is unknown is settled before the same request is sent again: from the account history, or by a `"phase": "reconciled"` row with the reason when the user allowed one new attempt (`--retry-unreconciled`). `delta` is the balance drop (other use of the account in between can only push it up), `character_cost_header` ElevenLabs' own `character-cost` reply header; `logs/elevenlabs-models.json` caches what ElevenLabs reports for each model (credits per character, maximum characters per request) for a day.

## Voice lock (`voice-pick` writes it; `narration-measure` writes `measured`; `tts`, `voice-probe` and `plan-check` read it)

`60-voice/video-01/voice-lock.json` (one per video; videos of a series may name the same voice):

```json
{
  "video": 1,
  "voice_id": "REAL_ACCOUNT_VOICE_ID",
  "generated_voice_id": "REAL_ACCOUNT_VOICE_ID",
  "name": "Narrator name",
  "model_id": "eleven_v4",
  "settings": {"stability": 0.7, "similarity_boost": 0.5},
  "reason": "the treatment's narrator: warm, dry, unhurried; this voice holds that register without strain",
  "treatment": "T1", "production_rev": 1, "narrator_sha256": "...", "voice_rev": 1, "same_voice_as": [],
  "preview_wpm": 195,
  "measured": {"voice_id": "REAL_ACCOUNT_VOICE_ID", "model_id": "eleven_v4",
               "settings": {"stability": 0.7, "similarity_boost": 0.5},
               "wpm": 187, "overall_wpm": 171.4, "words": 1356, "speech_s": 435.1, "duration_s": 486.2, "lines": 122,
               "per_line_overhead_s": 0.41, "tag_costs_s": {"[pause]": 1.9},
               "parts": [1], "measured_at": "2026-11-19T15:30:00+00:00"},
  "locked_at": "2026-11-19T13:22:38+00:00",
  "history": []
}
```

`STUDIO/data/voice-cues.json` (shared by every run; written by `narration-measure` and `narration-trial`, read by
`plan-check`, the `tts` dry run and `voice-cues`): what each narrator really does, keyed by voice, model and v4's two
settings.

```json
{"title": "What each narrator really does with a cue, a pause and punctuation (measured and heard)",
 "updated": "2026-11-20",
 "voices": {
   "REAL_ACCOUNT_VOICE_ID|eleven_v4|0.7|0.5": {
     "voice_id": "REAL_ACCOUNT_VOICE_ID", "model_id": "eleven_v4", "name": "Narrator name",
     "settings": {"stability": 0.7, "similarity_boost": 0.5},
     "cues": {
       "[softly]": {"observations": [
         {"date": "2026-11-19", "run": "20261119-132200-history", "video": 1, "line": "L065",
          "where": "line start, the quiet turn before the ending", "result": "as_asked",
          "moved": "speech_level_db -8.7 (asked quieter)", "source": "narration-measure"}]},
       "[deadpan]": {"observations": [
         {"date": "2026-11-19", "run": "20261119-132200-history", "video": 1, "line": "L047",
          "result": "no_clear_change", "source": "narration-measure",
          "heard": {"who": "the owner", "verdict": "works", "words": "what the person said, in their own words",
                    "date": "2026-11-20"}}]}},
     "rhythm": {"20261119-132200-history": {
       "by_mark": {"comma": {"n": 96, "median_s": 0.22, "p10_s": 0.12, "p90_s": 0.35, "max_s": 0.51},
                   "full_stop": {"n": 41, "median_s": 0.48}, "line_break": {"n": 73, "median_s": 0.56}},
       "lines_used": 70, "words": 1390, "longest_unprompted_s": 0.87, "date": "2026-11-19"}},
     "pace": {"20261119-132200-history": {"wpm": 166.0, "overall_wpm": 160.6, "words": 1430,
                                               "date": "2026-11-19"}}}}}
```

A `result` is what the figures showed on that line (`as_asked`, `no_clear_change`, `opposite`, `not_measured` for a
cue no figure can judge; for a pause `achieved` or `short`); `heard` is a person's listening and outranks the figures.
The tier `cue_evidence` reads from these (works here, no effect here, opposite here, mixed here, only ears can tell,
other settings, documented untried, custom untried) is a reading aid, never a threshold (05). `rhythm` is how long the
narrator pauses after each punctuation mark and at a line break, and the longest silence they left unprompted: what a
writer can buy with punctuation alone on this voice. `pace` feeds the length estimate of the narrator's next film (03).

`preview_wpm` is information only, since a short preview reads fast and scatters. `measured` comes from a real part of 300+ words recorded with exactly this voice, model and settings (another episode's measurement of the same setup counts too). It supersedes the references' pace for the forecast (`plan-check` → `real_forecast_s`) and is what unlocks recording more than one part. `per_line_overhead_s` is the voice's natural silence per script line with the measured tag time taken out. `tag_costs_s` holds the median extra seconds each tag really added on this voice. `voice-pick --replace` keeps `measured` only when the voice, model and settings are unchanged. A video recorded before episodes had their own lock keeps the run's older `60-voice/voice-lock.json`.

`60-voice/video-01/trials/trial-01/plan.json` (a `narration-trial` plan; the agents choose the passages from the treatment's own moments):

```json
{"id": "trial-01",
 "budget": {"id": "calibration-2026-11", "max_credits": 3000, "authorised": "the user, on the day: up to 3,000 credits for these trials"},
 "passages": [{"id": "P1", "moment": "opening", "lines": "L001-L008",
               "intended_delivery": "curious and close, like telling a friend something strange"},
              {"id": "P2", "moment": "turning point", "lines": "L210-L216",
               "intended_delivery": "quieter, the weight of the choice landing"}],
 "variants": [{"id": "A"}, {"id": "B", "stability": 0.5}, {"id": "C", "stability": 0.5, "tags": "none"}],
 "runs": [["P1", "A"], ["P1", "B"], ["P1", "C"], ["P2", "A"]],
 "questions": [
   {"id": "Q1", "asks": "does a lower stability widen the delivery without losing the narrator", "compare": [["P1", "A"], ["P1", "B"]],
    "listen_for": "which take sounds more like a person telling you this"},
   {"id": "Q2", "asks": "do the tags add anything the writing does not carry", "compare": [["P1", "B"], ["P1", "C"]]},
   {"id": "Q3", "asks": "does the narrator stay the same person at the turn", "compare": [["P1", "A"], ["P2", "A"]]}]}
```

A variant left blank takes the voice lock's voice, model and settings; `tags` is `as_written` or `none`, `pronunciation` true or false, `context` `none` or `neighbours`. Passage and variant ids have no dashes (a take is named `P1-A`). `listen_for` is the neutral prompt the blind guide shows for that question (it never says which take is which). A plan may carry its own `pronunciation` list (`{"terms": [...]}`, the form of 05) to hear a form before the episode adopts it. Everything a trial makes goes to `60-voice/video-01/trials/<id>/`: the takes (`P1-A.mp3` and their transcripts), `report.json` (each take's exact request, fingerprint, cost and measurements; `sessions` lists each call that worked on it), `listening/` (`Q1-A.mp3` ... and `listening-guide.md`, blind, and `listening.html`: the same set as one page with a player for every take, which is what the user is handed; the command's reply names it as `listening_page`), `answer-key.md` / `answer-key.json` (which label is which take; a take used by two questions is listed under `same_recording`). A representative calibration of one narrator (05) is the same plan with a single variant, `{"id": "A", "context": "neighbours"}`, and questions that compare its passages (only the passage varies); its guide names the moment of each take.

## Line times and edit plan (written by `narration-measure` and `retime-shots`)

`50-audio/video-01/line-times.json` (from `narration-measure`) contains:
- `complete`, `script_sha256` (stale once the script changes), `parts[]` (offset, duration, fingerprint, words, speech, WPM, alignment);
- `wpm` (while speaking), `overall_wpm` (pauses included), `per_line_overhead_s`, `natural_line_gap_median_s`, `tags_measured[]` (line, tag, gap, excess), `pause_profile` (the same keys `pace-profile` gives for the references);
- `unheard_lines` (lines still missing after their own window was heard again), `missing_runs[]` (a run of four or more words of a heard line still not heard after its own listen: `line`, `words`, `count`), `rechecked_lines[]`, `tags_read_aloud[]`, `possible_repeats[]`, `seams[]` (each join: gap, natural gap, `seam_hold_s`, pace, level and pitch range on each side, `level_step_lu`: the voice's level step across it, from 3 s of speech on each side; words heard twice), `beats[]` (pace while speaking and overall, longest gap, numbers per minute, tags, what the beat asked for), `pronunciation_heard[]`, `pace_signals[]` (evidence, never verdicts: `beat` or `overall`; `kind`: `asked_slower_runs_faster_than_usual`, `asked_faster_runs_slower_than_usual`, `fast_where_densest` or `narration_outside_every_references_pace`; with `wpm_inside_lines`, `ratio`, `natural_variations_from_median`, `asked`, `asked_relative`, `numbers_per_min`, `narration_median_wpm`, `natural_variation_pct`, `variation_from`, `target_wpm`, `narrator_norm_wpm` and `references_wpm`; an older file's `pace_findings[]` is read the same way), `delivery_signals[]` (the same kind of evidence for level and liveliness, 05 "Did it sound as asked": `beat` or `overall` or a line id; `kind`: `asked_quieter_not_measurably_quieter` (and `fuller`, `calmer`, `livelier`), `one_level_throughout`, `one_pitch_range_throughout`, `cue_no_clear_change`, `cue_opposite`; with `measure`, `value`, `narration_median`, `natural_variation`, `natural_variations_the_asked_way`, `listen`), `cue_outcomes[]` (each delivery cue's line against the take's usual line: `outcome` `as_asked`, `no_clear_change`, `opposite` or `not_measured`, with the `axes` that moved), `rhythm` (`by_mark`: the silence after a word ending on a `comma`, `full_stop`, `question`, `colon`, `semicolon`, `dash`, `ellipsis`, on `no_mark`, and at a `line_break`, each `{n, median_s, p10_s, p90_s, max_s}`; `longest_unprompted_s`; lines carrying a pause cue are left out), `voice_record` (what this measure added to `STUDIO/data/voice-cues.json`) and, under an estimated length, `length` (`real_s`, `estimate`, `outside_estimate`, `difference_from_estimate_s`, `causes`: `pace_while_speaking`, `gaps_and_pauses`, `script_size`; `what_follows`; 03);
- `lines[]`: `{id, index, part, start_s, end_s, matched_words, words, word_times, gap_after_s, gap_span_s, gap_basis, gap_is_tail?, heard_on_recheck?, interpolated?}`; `gap_after_s` is the silence after the line read from the audio (`gap_basis` `audio`; `whisper` when no quiet run was found; `unknown`, with `null`, while the next line is not recorded); `gap_subrun_s` and `gap_insert_at_s` (the quiet stretch an added silence goes into and where: never into a word, a release or a breath), `gap_floor_under_speech_db` (the voice's own quiet there, dB under its speech), `gap_other_material_s` (a breath or a click inside the silence); `cadence` (with the delivery pass): how the line ends (`last_vowel_vs_line_st`, `last_vowel_fall_st`, `soft_end_s`, `end_level_db`) and the next begins (`next_reset_st`, `next_lead_in_s`, `next_onset_level_db`), and `cadence_usual` the same voice's medians; `line_gaps_from_audio` sums the gaps up (median, p10, p90, shortest, longest); `word_times` is each comparable token's `[start_s, end_s]` on the narration (`null` where Whisper did not hear it): what the captions are timed by.

`70-edit/video-01/captions.json` (from `captions-plan`): `{video, captions: "on"|"off", style: "luckiest-guy"|"montserrat-highlight", box_color?, box_color_why?, language, fps, words: [{w, s, e, line, timing}], timing_evidence: {whisper, shared, between, words, whisper_share}, holds_applied, made_from: {script_sha256, narration_for_edit_sha256, line_times_measured_at, edit_plan_made_at}}`. `w` is the word as the caption shows it (the script's spelling and punctuation), `s`/`e` its time on the edit's timeline; `timing` says where the time came from: `whisper` (its own word time), `shared` (a number written over two words, its time split by length) or `between` (no time from Whisper: placed between its timed neighbours by length). `captions-built.json` beside it records the last build (draft, canvas, size, tracks, texts, the read-back). `state.json` holds the choice: `captions` (`on`/`off`), `caption_style`, `captions_chosen_at`, and `captions_history[]` when the user changed it.

`40-plans/video-01/holds.json` (from `hold-decide`): `{video, decisions: {Lnnn: {...}}, history: [...]}`. Each decision: `line`, `beat`, `stage` (`narration` or `picture`), `total_s` (the whole silence; `null` with `no_hold`), `natural_gap_s` and `gap_basis` (the voice's gap there, from the audio), `added_s`, `resulting_gap_s`, `outcome`, `reason`, `listened` (the user's words, when they heard the previews), `previews` (the files rendered for it), `parts` (the fingerprint of each recorded part it was decided on: re-recorded, it no longer stands), `proposal` (what the script planned), `voice_gaps`, `transition` (`into` and `out_of`: `clean`; a `fade`, possible before 2026-12-02, is refused now, `retime-shots` included, because the narration is never edited; `bed`: `continues`, `enters`, `stops`, `dips`, `swells` or `none`; `fades_on_narration_clock`), the facts it was decided on (`ending`, `endings_usual`, `inside_silence`), and at the picture stage `picture` (the shot on screen, its still and that still's fingerprint). A replaced decision moves to `history` with `superseded_at`.

`50-audio/video-01/listening-confirmations.json` holds the user's listening confirmations (`--confirm`), each tied to the part it was heard in.

`70-edit/video-01/edit-plan.json` (from `retime-shots`) contains:
- `narration_duration_s` and `holds[]`: each silence inserted (`after_line`, `at_audio_s`: inside the voice's own silence, `hold_s`: what was added, `kind`: `script` with its `purpose`, `total_s` decided, `natural_gap_s`, `expected_gap_s`, `resulting_gap_s` measured in `narration-edit.wav`, `stage`; or `seam`); `pauses[]`: every decided pause and what it became (`hold_s` 0 when the voice's own gap already gives it, or no hold was decided), its `transition` (with the fades applied) and `times_in_edit` (`silence_from_s`, `silence_to_s`, `next_line_s`: where the bed's move goes); `hold_decisions_sha256` (a later decision asks for a new retime); `voice_gaps`;
- `edit_duration_s`, `edit_narration` (`narration-edit.wav` and its probed duration), `narration_for_edit` (the file the project must carry, its `sha256` and duration), `export_window_s`, `within_export_window`, `length_basis` (`the recorded narration and its decided holds` under an estimated length: the window is then around the narration's own length; `the committed length` for the user's own minutes);
- `shots[]` (`id`, `beat_id`, `start_s`, `end_s`, `duration_s`, and `direction`: its beat's `experience`, `visual_intent`, `sound_direction`, `pace`) and `notes` (shots the real timing made very short or long);
- `beats[]` (each beat's span in the edit, with its direction) and `direction` (the locked treatment's `visual_language`, `sound`, `audiovisual_relationship` and `structure_and_pace`, its `treatment` id and the `production_rev` it follows);
- `shot_structure_sha256` and `script_sha256`: `timeline-check` asks for a new retime when the shots' structure or the script changed.

`retime-shots` also rewrites `60-visuals/video-01/shot-plan.json`'s `start_s`/`end_s`, keeping the planned values once as `planned_start_s`/`planned_end_s`, and stamps the plan `timed_to` (`narration`, `edit_duration_s`, `retimed_at`): from then on the shots' seconds are the real narration's. What a tool making a timed asset (a take's length, a drawing's timing, the score's pieces, captions, the CapCut build) reads is the edit plan itself: under an estimated length the take maker refuses while there is none (`takes_wait_for_the_real_narration`), and a drawing is written only for a shot the edit plan holds (03, "What is fixed early and what waits").

**Production agents must not manually toggle `status=complete`.** The manifest represents real provider responses. The tool saves chunks and updates the manifest after each successful response so a credit cutoff cannot masquerade as a short completed voiceover.

## Creative direction (agent written; `direction-lock` checks and locks it)

`40-plans/video-01/direction.json` (10). Every text field is real reasoning in a few sentences; the shape below is
what `plan-check` and `direction-lock` look for, not what makes it good.

```json
{
  "video": 1,
  "subject": {
    "scope": {"kind": "niche", "user_words": "geography", "niche": "geography",
              "understood_as": "how a place on Earth works: the forces that shape it and what they make it look like",
              "boundary": "it stops being geography when the place is only a backdrop for a person's story"},
    "audience_value": "this audience comes to understand how a place works, not to collect facts about it",
    "from_references": [{"ref": "V017", "at": "02:10-02:40", "observed": "the map zooms out as the cause is named",
                         "interpretation": "the relation is shown before it is explained, so it lands"}],
    "candidates": [
      {"id": "T1", "subject": "why one lake turns animals to stone", "value_form": "a natural phenomenon explained",
       "factual": true, "what_happens": "...", "why_it_matters": "...", "reward": "...",
       "strongest_material": [
         {"id": "M1", "what": "the water's chemistry preserves what falls in"},
         {"id": "M2", "what": "why so many birds land there, as the locals tell it"},
         {"id": "M3", "what": "a bird would keep its shape for years"}],
       "runtime": {"progression": [{"adds": "the eerie photographs, then the question they raise", "material": ["M1"]},
                                   {"adds": "...", "material": ["M2", "M3"]}],
                   "verdict": "sustains", "why": "...", "natural_minutes": [9, 12]},
       "payoff": {"shape": "builds_to", "rests_on": ["M1", "M3"], "why_substantial": "...", "needs_first": "...",
                  "worth_the_buildup": "..."},
       "feasibility": "...",
       "appetite": {
         "standing": "direct | ordinary | indirect | against | untested | unread",
         "looked": [{"where": "YouTube search, in the browser", "for": "the words a viewer would type", "reached": true}],
         "read_on": "2026-12-05",
         "evidence": [
           {"id": "Y1", "what": "the video's title, or the question as people ask it", "by": "the channel, or the place",
            "relation": "same_subject | same_promise | neighbour | question | reference",
            "views": "4.7M", "age": "9mo ago", "channel_usual": "900K",
            "read": "watched | page | listing | summary", "points": "for | against | unclear",
            "shows": "what it says about wanting, and what drew it", "caveat": "what it cannot show", "url": "..."},
           {"id": "Q1", "what": "a question people keep asking, a thread, what a search box suggests, what sells",
            "by": "where it was read", "relation": "question", "read": "page", "points": "for",
            "shows": "evidence of wanting is not only videos: a new idea can rest on rows like this one"}],
         "reading": "who wants this, how we know, and how far the evidence goes",
         "why_pass": "the strongest reason a viewer would scroll past it"}},
      {"id": "T2", "subject": "...", "...": "researched more lightly",
       "promise": {"working_title": "...", "thumbnail_idea": "...", "viewer_expects": "..."},
       "appetite": {"standing": "...", "...": "an alternative is weighed as a video too"}}
    ],
    "selection": {"candidate": "T1", "why": "...", "decisive_material": ["M1"],
                  "over_alternatives": [{"candidate": "T2", "why_not": "optional: what else was weighed and why it lost, in your own words; nothing counts these"}],
                  "coverage": {"exists": [{"what": "a 40-minute overview", "by": "a large history channel",
                                           "how_it_tells_it": "hour by hour; this decision is one sentence in it"}],
                               "this_film_adds": "what a viewer of those gets here that they did not get there"},
                  "promise": {"working_title": "...", "thumbnail_idea": "the one picture, in words",
                              "viewer_expects": "what a person who clicks on those two expects to get"},
                  "audience_case": {
                    "who": "who wants this video, and the moment they would choose it",
                    "why_they_click": "what in the title and the picture pulls them, in their terms",
                    "rests_on": ["Y1", "V017"],
                    "assumes": "what is not known and must be true for this film to find them",
                    "would_fail_if": "the strongest case against it, and what the film does about that"}},
    "value_to_carry": [{"id": "R1", "what": "...", "why_it_matters": "...", "rests_on": ["M1"], "payoff": true},
                       {"id": "R2", "what": "...", "why_it_matters": "...", "rests_on": ["M2"], "needs_first": ["R1"]}],
    "dropped": []
  },
  "evidence": {
    "references": ["V017", "V018", "V031"],
    "models": ["V017", "V018"],
    "observations": [{"ref": "V017", "at": "04:00-05:00", "what": "the voice confides while the picture holds one face", "label": "O"}],
    "borrowed": [{"ref": "V031", "technique": "a cutaway drawing that builds up one layer at a time as each is named",
                  "not_taken": "its subject (a kitchen recipe) and what a cooking video assumes"}],
    "unknowns": ["retention: no analytics supplied"]
  },
  "approaches": [
    {"id": "A1", "pitch": "...", "strongest_case": "...", "long_form_risk": "..."}
  ],
  "chosen_approach": {"id": "A1", "why": "why this one is better for the viewer, and what else was weighed (as many approaches as really differ; one is enough when it is plainly right)"},
  "strategy": {"why_this_idea": "...", "viewer_experience": "...", "progression": "...", "fits_and_forced": "...",
               "facts_as_experience": "...", "picture_contribution": "...", "sound_and_breath": "...",
               "distinct_from_references": "..."},
  "treatments": [
    {"id": "T1", "name": "...", "narrator": "...", "writing_voice": "...", "structure_and_pace": "...",
     "visual_language": "...", "sound": "...", "audiovisual_relationship": "...", "emotional_course": "...",
     "evidence_used": "...", "departures": "...", "risks": "...",
     "carries_values": [{"value": "R1", "how": "..."}],
     "movements": [{"what": "what the viewer gets in this movement, six words or more", "minutes": 3},
                   {"what": "...", "minutes": 6, "promise": true},
                   {"what": "...", "minutes": 5}],
     "samples": {"opening": {"narration": "50+ words as spoken", "picture": "what the viewer sees"},
                 "quiet_middle": {"narration": "...", "picture": "..."},
                 "turning_point": {"narration": "...", "picture": "..."}}}
  ],
  "decision": {"treatment": "T1", "why": "...", "taken_from_others": "...", "carries_payoff": "...",
               "promise_and_delivery": "where the chosen one delivers the opening's promise, what the viewer gets before it, what the reader said",
               "length_fit": "how its telling compares with the format, density and narration of the length's references",
               "pacing": {"references": [{"ref": "V007", "relevant": true, "why": "narrator and delivery, format, density, terminology, sentences, emotional course, variation, active vs overall pace, pauses"},
                                         {"ref": "V018", "relevant": false, "why": "what it shares and why its pace does not suit this film"}],
                          "range": "where in the relevant narrators' range this narration belongs, and why",
                          "uncertainty": "required when only one reference is relevant: what that leaves unknown"}}
}
```

`subject` comes first (02 "Finding the subject"): what each field holds and what the checks ask of it is there (in a run grouped by `--cohort-id`, `niche` is the cohort id or a niche its references' cards name, never the internal `__cohort__:` label). A direction locked before `subject` existed keeps working, with a warning. Beside the keys shown, `subject` may carry `turned_down` (`[{"what": "...", "why": "..."}]`: the pools or finalists turned down or set aside before this one, with what was tried where a look could not be taken). `selection.coverage` takes one of three honest answers: `exists`, `none_found` (a look that reached found nothing) or `not_reached` (the place could not be opened: what was tried and what was read instead). `appetite.tried` says what was attempted when the standing is `unread`. Nothing in the record asks the owner for leave and nothing asks for a comparable hit: a page that cannot be reached is answered by other evidence that was read, or the director sets the subject aside; for the owner's own exact topic or story, what the audience case rests on is advice. No approach is asked to `challenges_reference_formula` any more: the key is accepted in older files and never read.

`20-analysis/audience/public-figures.json` (02 "Who wants it, and how we know"; the director reads each page in the browser and writes the rows; `static_core.py public-figures --run "RUN"` lists the watch pages to read and shows what is on record with the sums done; nothing fetches them):

```json
{"label": "M", "read_at": "2026-12-05", "source": "each watch page and each channel's own list of videos, in the browser",
 "references": [
   {"ref": "V0NN", "views": "860K", "age": "5mo ago", "channel": "the channel's name", "channel_subscribers": "40K",
    "channel_usual": "95K", "usual_from": "the middle of its 12 latest uploads that are older than two weeks",
    "chosen_and_passed": "which of this channel's videos its audience chose, and which it passed over",
    "package": "the title and thumbnail as a viewer meets them: what is promised"},
   {"ref": "V0MM", "unread": "the watch page would not load, tried twice on 5 Dec"}]}
```

Figures are written as the page shows them (`"1.1M"`, or the exact count), with `published` (a date) or `age` (as shown). The sums the tools show (days, views a day, times the channel's usual) are arithmetic to read, never a score: views say what was clicked and how widely a video was shown, never what was watched or enjoyed. `20-analysis/audience/appetite-notes.md` holds what the figures show for the niche: what this audience chose, what it passed over, what it has never been offered. `20-analysis/audience/viewer-<niche id>.md` is the viewer paragraph every blind reader is given (02): about 350 words of plain text, a title line allowed; `review-packet`, `opening-packet`, `shelf`, `paper-cut` and `picture-read` put it under "The viewer you are" and report the file they used (`viewer`).

`30-research/video-01/` keeps the research notes and the story bank, in whatever shape helps the director (02): where
things were found (`sources.md`) and the facts the script uses with the lines that say them (`claims.json`) are
optional working notes, read by no check since the owner's decision of 2026-12-10. How the film tells what it knows
comes from the niche's creative profile ("How this niche tells what it knows", 02). What the approaches, the treatments (their `carries_values`, `movements` and samples) and the `decision` must hold is in 02 and 10 §2-§3; `direction_facts` reports each treatment's `promise_timing` and the length lock's cohort as facts, never a verdict; `evidence.borrowed` is `[{ref, technique, not_taken}]`. `direction-lock.json` keeps the hash, the time, `planning_rules` (10 on a new lock, 10 §3 says what each number brought in; kept through
`--revise`; a lock stamped lower or without a stamp was approved before rules it need not follow, and those are advisory
for it, 10 §3), `planning_migration` on such an older lock once a substantive revision reached something (`{to, sections,
artifacts, history}`: where the current rules now apply), the treatment, whether a script already existed (`late_reason`) and the history of `--revise`, plus what production
follows: `production_rev` (raised by a change that alters what production must do), `sections` (one hash per field,
so a revision knows exactly what changed; the chosen subject's own description, its research, the other
candidates and each researched value apart), `required` (per artifact, the revision that last touched it and, for a
plan file, its content hash at that moment, or, for a change scoped to a researched value, the hash of each beat, line
or shot it reaches: `parts`), `reapproved` (per artifact: the revision, the reason and, for a file, the
content approved) and `reviewed_treatments` (each treatment's words as its last blind read saw them).

## Review records (`review-packet`, a fresh agent, `review-record`, the director's answers)

In `40-plans/video-01/reviews/`: `packet-<kind>-r<N>.md` (what the reader got), `<kind>-r<N>-findings.json` (what it
wrote), `<kind>-r<N>.json` (sealed: the version it read, its findings and their hash), and
`<kind>-r<N>-answers.json` (yours):

```json
{"answers": {
  "F1": {"action": "revised", "lines": ["L003-L011"], "note": "Cut the recap to two lines; the question hangs."},
  "F2": {"action": "disputed", "note": "The repetition is the refrain the ending pays off; kept on purpose."},
  "F3": {"action": "kept", "kept_because": "subjective", "note": "A rhythm note; this line is the breath before the turn."}
 },
 "revision_notes": {"L045": "Reworded for the ear only: the same fact, the same order, the same meaning."},
 "repair_notes": {"L052": "Six words or more: what the viewer now gets here, as read on the paper cut."}}
```

`repair_notes` counts once the reads the process asks for are done (two for a script): a line repaired where the
reader's verdict rested is then the director's to stand behind, and `plan-check` lists it instead of asking for
another reader (06, "Repair before another read"). `review-record` answers with `since_the_first_read` from the
second read on: the script's spoken words then and now, its lines removed, added, reworded and moved, and the major
findings of each read.

Since 2026-11-30 (answer rules 5) a kept finding says why it is left (`kept_because`: `insignificant`, `subjective`,
`marginal`, `cannot_fix_reliably`, `fix_risks_worse` or `owner_decision`; 06, "Own the quality"), and a revised finding
of a final read says what the new export shows where the fix was made, written after looking at it. Since 2026-12-01
(answer rules 6) it also names where the film changed for it (`where`: shots, lines as the script has them now, or
mm:ss-mm:ss), and a change no finding asked for goes in `other_changes`. `cut-diff` measures the new export against
the file the read saw (`reviews/final-r<N>-cut-diff.json`, sealed, its sheets in `reviews/final-r<N>-cut-diff/`), and
release-check finds each correction there (06, "A correction is checked in the file it went into"):

```json
{"answers": {
  "F4": {"action": "revised", "note": "The count is drawn twice as thick and held to the end of the shot.",
         "where": ["S081", "08:38-08:44"],
         "verified": "In the new export at 08:41 the three counts and their arrows read at the shot sheet's size."}},
 "other_changes": [{"what": "sound", "where": ["01:14-01:17", "04:49-04:52"],
                    "why": "the knife and the fork were baked again further under the voice's hits",
                    "verified": "cut-diff: quieter by 1.6 to 2.1 dB there, on those two sounds only"}]}
```

In a round after the first, a major finding's answer also carries its recurrence (06, "A problem that comes back"):

```json
"F1": {"action": "revised", "lines": ["L001-L030"], "note": "The letters now open the film; the county follows.",
       "recurrence": {"recurs_of": "r1:F1", "root_cause": "the revision trimmed the background but kept the treatment that puts it before the letters",
                      "scope": "structure"}}
```

`recurs_of` is `"none"` or an earlier finding (`r<round>:<id>`); `scope` is `wording`, `order`, `structure`,
`treatment`, `material`, `duration` or `dispute`. A `wording` scope is refused unless the finding is disputed; a
`structure` or `treatment` scope needs `direction-lock --revise` after that read, a `duration` scope a length decision
made after it. The record lists `recurrence_candidates` (each new major beside the closest earlier majors: facts for
this answer). A script reader's record (brief 5) also keeps its `promise` (`promised`, `first_delivered`, `waiting`:
`[{lines, felt: anticipation | delay, why}]`; since brief 6 also `clear_at`, the first line by which the reader knew
what the video would give them, or "never"); a delay becomes a W finding (minor), a promise never delivered a major
one; `clear_at` makes no finding: plan-check shows it beside the references' hooks (`creative.opening`). A harmless serialization slip is put into the format by `review-record` and listed in `format_normalized`
(`[{where, was, now}]`), the reader's file as written kept in the run and named in `findings_as_written`.

A recurring major that is disputed (or whose scope is `dispute`) carries the decision that closes it (06):

```json
"F1": {"action": "disputed", "note": "The cut that cures it falls under the length window.",
       "recurrence": {"recurs_of": "r1:F1", "root_cause": "two background beats in a row leave the brothers", "scope": "dispute"},
       "decision": {"options": [{"cure": "cut the two background beats to one", "cost": "about 40 s under the locked length"},
                                {"cure": "leave the passage as it is", "cost": "the slow stretch both readers found stays"}],
                    "chosen": "cut the two background beats to one", "blocked_by": "length",
                    "decided_by": "user", "user_words": "cut it, a shorter film is fine"}}
```

`blocked_by` is `nothing`, `length`, `recorded_narration`, `budget` or `other: <what>`. The middle three are the
user's to lift (`decided_by: "user"` with their `user_words`); plan-check reports the finding as waiting for them
until then.

A major finding is `revised` or `disputed`, never just `kept`, and gets a fresh read in the next round (until round 2
for the script and the final review, round 1 for the treatments). When else a fresh read follows (a changed line the reader's verdict rested on; `revision_notes` for a change of wording only) and how lines are matched after a renumbering are in 06. A claim's
`line_refs` still name lines by number: renumbered lines need them updated (plan-check names one left pointing
elsewhere).

## Measured evidence (`av-profile`, `narration-measure`)

`20-analysis/av/V###.json` per reference and `70-edit/video-NN/av/export-<id>.json` per export: `summary` (narration:
rate and its spread, pitch range and movement in semitones, loudness contrast, the level under the voice in its
gaps, by third of the film; picture: shots, cuts per minute, shot lengths, moving and still share, flashes, the same
picture again, brightness and saturation), `windows` (every 15 s: the words said and every measure), `shots`,
`sheets` (one JPEG per minute; each tile names its frame's own time and the words of its five seconds), for an
export also `shot_sheets` (one frame of every shot, for the final reviewer, taken late in the shot so a drawing that builds while the picture stands is seen finished), `sampled_fps` and `sampler` (how the frames were taken: cut counts compare only between videos sampled alike), `inspect_candidates` (stretches the samples cannot settle), `thresholds` (the picture's are seconds turned into frame pairs at that rate) and `unknowns`. `10-media/V###/frame-index.json` (2 fps run): `{mode: "source_pts", sampler, fps, interval_s, clock_origin_s, max_gap_s, frames: [{file, t_s, pts_s, slot_s, approx_s}]}` (`approx_s` repeats `t_s` for older readers; a run made before keeps `mode: "nominal_sample_time"`). `preparation.json` keeps the frames' and the transcript's cache keys apart (`frames_signature`: source, rate, width, sampler; `transcript_signature`: source, Whisper model), so new frames never re-run Whisper. `transcript.json` records the `engine` Whisper really ran on (device, compute type, GPU) with `elapsed_s` and `realtime_x`. `50-audio/video-NN/delivery.json` holds the same
narration measures for the recorded voice, per beat (`spans`, with what each beat asked for) and next to the
references'. All of it is measurement; none of it is a verdict.

`20-analysis/sound/V###.json` per reference (`sound-profile`): `mastering` {`loudness` {`integrated_lufs`,
`loudness_range_lu`, `true_peak_dbtp`, `from`, `by_meter` {`source_file`, `extracted_mix_frame_log`, `stems_added_back`},
`difference_lu`}, `short_term_lufs` {`p10`, `median`, `p90`, `by_third`, `opening_minute`, `after_the_opening_minute`,
`opening_minus_rest_lu`}, `dynamics` {`peak_to_loudness_db`, `crest_db`, `near_full_scale_samples`, `clipped_runs`, ...},
`tonal_balance_rel_db` {sub, low, low_mid, presence, air}, `format` {codec, sample rate, channels, bit rate, stereo}},
`narration` {`loudness`, `compression`, `tonal_balance_rel_db` {rumble, body, presence, sibilance},
`pause_floor_rel_voice_db`, `level_across_windows_rel_db`, `level_by_third_rel_db`, `voice_to_music_across_windows_db`},
`stems_loudness` (each stem's LUFS; `music_lu_under_voice`, and the same for drums, bass and other), `windows` (every
15 s: speech share, the mix's short-term loudness, the voice and the music under speech and in the gaps, drums, bass,
other, voice to music), `ladder`, `music_alone`, `moves`, `silences`, `cross_checks`, `summary` (the row
`niche-evidence` shows), `method`, `limits`, `signature`. Levels "rel voice" are dB against the voice's median 50 ms
level while it speaks. Measurement, never a verdict.

## Real CapCut timeline (agent measured from project)

`70-edit/video-01/timeline.json`:

```json
{
  "canvas": "2560x1440",
  "fps": 30,
  "project_file": "C:/path/to/the/real/capcut/project",
  "capcut_draft": "C:/path/to/the/real/capcut/project",
  "visual_segments": [
    {"start_s": 0, "end_s": 14.5, "shot_id": "S001",
     "asset_path": "C:/path/to/an/actual/still.png", "beat_id": "B01",
     "purpose": "Orient viewer to location before explaining constraints"},
    {"start_s": 14.5, "end_s": 28.2, "shot_id": "S002",
     "asset_path": "C:/path/to/a/diagram.png", "beat_id": "B01",
     "purpose": "Make distance and travel costs immediately visible"}
  ],
  "audio_tracks": [
    {"kind": "narration", "file": "C:/path/to/narration-edit.wav", "start_s": 0, "end_s": 1150.2,
     "source_start_s": 0, "source_end_s": 1150.2, "speed": 1},
    {"kind": "music", "file": "C:/path/to/bed-01.wav", "start_s": 0, "end_s": 96.0, "beats": ["B01", "B02"],
     "volume": 1, "source_start_s": 0}
  ]
}
```

## Story size and the sound review (written by `plan-check` and `sound-review`)

`40-plans/video-NN/script-size.json` (plan-check writes it; never edit it): the first whole draft, once, and each
answer to "what do the added lines carry".

```json
{"first_complete_draft": {"at": "2026-11-26T18:00:00+00:00", "words": 1404, "forecast_s": 601.6, "locked_s": 600},
 "growth_answers": [{"at": "...", "words": 1647, "why": "the second depot move could not be followed without them"}]}
```

(`40-plans/video-NN/claim-wording.json`, the wording once asked of key lines on unconfirmed claims, went with the
owner's decision of 2026-12-10: an older run's file is left where it is and read by nothing.)

`40-plans/video-NN/opening.json` (the director writes it; 10 §4):

```json
{"candidates": [{"id": "O1", "way_in": "the frozen bird on the shore, before any explanation",
                 "narration": "about the first minute as spoken, 50 words or more",
                 "picture": "what is on screen through it; its first seconds shot by shot, each shot with the words it is cut on and what is seen, held or happening (04, How the film opens)"},
                {"id": "O2", "way_in": "...", "narration": "...", "picture": "..."}],
 "shelf": {"ours": [{"id": "P1", "title": "...", "thumbnail": "what the small picture shows"}],
           "others": ["titles this film would sit beside"]},
 "decision": {"opening": "O2", "why": "...", "readers": "what the readers said and what was done with it",
              "taken_from_others": "...", "package": "P1"}}
```

Two to four `candidates` (as many as begin somewhere really different). Without a `shelf`, the working promise stands among the titles `selection.coverage` found. Our
own small pictures are shown to the readers only when a title beside them has its picture described too (`others:
[{"title", "thumbnail"}]`): a picture only ours have would tell the reader which are ours. Each
reader's answer is kept as a review record (`reviews/opening-r<N>.json`) and counts only for these exact openings. One
way in only: `{"single_opening_why": "twelve words or more"}`.

**The shelf and the paper cut** (06; `director_kit.py`, offered, no gate reads them). The shelf's items file is yours and lives where you like in the run (`30-research/video-NN/shelf/` is a good place):

```json
{"items": [{"id": "ours-a", "title": "Our working title", "image": "ours-a.png", "ours": true, "words": "TWO|WORDS"},
           {"id": "n1", "title": "A real title of the niche", "image": "C:/.../references/Channel_Title_id.jpg", "ours": false}],
 "stances": [{"id": "new", "text": "You have never looked this subject up. You are scrolling on your phone in the evening."},
             {"id": "regular", "text": "You watch a lot of videos of this kind and have seen the usual ones."}]}
```

`image` is absolute or relative to the items file; `words` (optional, `|` for a line break) mocks lettering onto one of ours; `stances` may be left out when only the director looks. One of ours with no picture yet carries a `prompt` (and a `seed` when wanted): `shelf --make` draws it first, 1280x720, one picture per worker run (`purpose: promise`: allowed before any direction exists, kept in the run, never the film's thumbnail). `shelf` writes `workbench/shelf/NAME/shelf-list.jpg` and `shelf-feed.jpg` (the two phone sizes) with `key.json`, and one packet per stance outside the run; `shelf --collect` writes `result.json` there (per item: who would click it and in which place, who scrolled past, what each made out and expected). The paper cut reads `script.json` and `beat-map.json` and writes `workbench/paper-cut/video-NN/NAME/paper-cut.md` for the director; its stances file is `{"stances": [{"id": "new", "text": "..."}]}`, and `paper-cut --collect` writes `result.json` and `trace.md` (the whole first: what the title made each reader expect and whether they got that video, whether it stayed one video to its end, how each would tell a friend, the moment they would keep, where they would have left and what they wished for; then stop by stop: what each reader was wondering, what the stretch gave, where attention went, what was lost). Both are what simulated readers said, and are reported as that.

**The listening relay** (06; `director_kit.py paper-cut --relay`). `RUN/workbench/paper-cut/video-NN/<name>/key.json` lists the packets in order (outside the run, one folder per stretch: `packet.md`, `heard.md`, and what the listener writes). A listener writes two files:

```json
{"stop": 4, "relook": [{"words": "the emperor's foreign guard", "leans_on": "which emperor", "in_memory": "no",
                        "what_I_had": "none was named", "told_again": "no"}],
 "lost": [{"words": "For promises.", "what": "what was promised", "why": "it is never said"}],
 "snag": [{"words": "the Horn", "what": "which horn, for a second, until the map showed the harbour"}],
 "too_much": [{"words": "1071, 1078 and 1081", "what": "three years in half a minute"}],
 "drift": [], "curious_about": ["what became of the guard afterwards"],
 "wondering": "who opened the gate", "got": "the throne is the weak spot",
 "stay": "yes", "stay_why": "the guessing game works", "threads": {"opened": ["the bill"], "answered": []},
 "aim_check": {"did_its_job": "partly", "why": "the tower guess worked; the cost went by in one line",
               "question_left": "which tower would I pick", "needs": ["the plunder said where it happens"]}}
```

The listener writes `answer.json` and `memory.json` first, blind; only then does it read its stretch's `aim.md` and
write `answer.json` again with `aim_check` added (and anything in `lost` that the job does not need moved to
`curious_about`). Its memory is never rewritten after the aim.

```json
{"story_so_far": "Three or four sentences, in the listener's own words.", "people": [{"who": "Alexios", "is": "the general who took the throne"}],
 "places_and_things": ["the land walls", "the ledger"], "numbers_kept": ["1081"], "question_I_carry": "who gets in next, and how",
 "open_threads": ["the 1081 plunder"], "let_go": ["Basil's treasure"]}
```

The keeper writes `keeper.json`: `retelling`, `its_question`, `its_answer`, `unclear`, `half_told`, `curious_about`, `best_moment`, `would_skip`, `title_delivered` (yes, partly, no) with `title_why`, and `kept_you`; then, after reading the film's aim, `aim_check` (`[{"item": 1, "carried": "yes | partly | no", "had": "what its memory had"}]`, one per numbered item of its `aim.md`) and `would_skip_needed` (yes when the part it would skip is one the aim needs). `key.json` keeps the items (`aim_items`: `n`, `kind`, `label`, and for a key moment its `beat`) and the length (`forecast_s`, `target_s`, `range_s`). `--collect` writes `relay.md` (the length and the counts of marks, snags and curiosity at its head), `aim.md` beside it (the director's copy), `result.json` (`marks`, each `R<stop>.<n>` or `K.<n>` with its `kind`: `lost`, `relook`, `too_much`, `drift`, `would_leave`, `aim_missed`, `unclear`, `half_told`, `would_skip`, `title`; `lines`, the listener's words, `strikes` and `also_in`; `key_moments`; `length`; `snags` and `curious`, counted, never marks; `heard`, the film as it was heard: per stretch `{stop, seconds, new, question, leave}` from the listener's own `got`, `question_I_carry` and `stay`) and `relay-answers.json`:

```json
{"relay": "relay-1", "read_first": {"owner_words_file": "RUN/owner-words.md", "owner_words": "..."},
 "answers": {"R04.2": {"kind": "relook", "stop": 4, "lines": ["L041"], "what": "the listener's words", "strike": 1,
                       "earlier": [{"read": "script r2", "id": "S3", "said": "hard to follow by ear"}],
                       "action": "revised", "cause": "a name never planted", "note": "the guard is named as Alexios's own before it turns", "owner_said": ""},
             "K.1": {"kind": "unclear", "stop": null, "lines": [], "what": "...", "strike": 3, "to_owner": true, "earlier": [],
                     "action": "owner_decision", "cause": "the film's structure", "note": "", "owner_said": "keep the 1203 chain as it is"}},
 "key_moments": {"B07": {"planned": "the hidden door", "in_retelling": "yes", "note": ""}}}
```

`action` is `revised` (with its lines and its `cause`) or `owner_decision` (the owner's own words in `owner_said`, three words or more); there is no dispute. `to_owner` marks a spot marked in three relays. `in_retelling` is the keeper's own check of each key moment (yes, partly, no; `note`: what its memory had); a keeper with no check leaves it to the director (yes, or no with what was revised for it). `--relay-state` says whether the latest relay is clean (its stretches match the current plan, it is collected, every mark answered as the owner's decision, every key moment in the retelling), and `tts` reads the same.

`40-plans/video-NN/craft-choices.json` (the director writes it; 10 §1): `{"choices": [{"measure": "seen_again_share",
"why": "twelve words or more: what this film gains by doing what none of its models does"}]}`. A reason is asked
for `sound_under_voice_db` (the sound between the words) and `sound_moves_db` (how far that sound moves through the
film), and only where the film lies outside every model. `pictures_per_min` (cuts a minute) and `seen_again_share`
(shots showing a picture seen before) are shown beside the models as facts: a reason may be written for them, and
nothing waits for one. In `direction.json`, `evidence.models` (optional) names the
references among `evidence.references` this film is read beside; left out, all of them are.

An opening that moves, as an example of a shot plan (three shots of one scene, 4.6 s, 5.2 s and 4.4 s of narration;
each a take no longer than its shot's words need, none with a lead hold; the first still that holds is S004). It is
one way to open among others (04, "How the film opens"): an opening on held pictures or on a drawing is planned the
same way, its shots without `medium`:

```json
[{"id": "S001", "beat_id": "B01", "line_start": "L001", "line_end": "L001", "composition": "close",
  "new_thing": "the thing itself, alive, before a word explains it",
  "frame_prompt": "...", "medium": "clip",
  "motion": {"prompt": "... what is there, what it does, in order, and how it comes to rest. Static frame, no camera movement.", "seconds": 5}},
 {"id": "S002", "beat_id": "B01", "line_start": "L002", "line_end": "L002", "composition": "wide",
  "new_thing": "where it is, and the second thing the first line pointed at",
  "frame_prompt": "...", "refs": ["S001"], "medium": "clip",
  "motion": {"prompt": "... The camera pushes in slowly toward ...", "seconds": 5}},
 {"id": "S003", "beat_id": "B01", "line_start": "L003", "line_end": "L003", "composition": "detail",
  "new_thing": "the detail the question hangs on",
  "frame_prompt": "...", "refs": ["S001"], "medium": "clip",
  "motion": {"prompt": "... then it holds still.", "seconds": 5}},
 {"id": "S004", "beat_id": "B01", "line_start": "L004", "line_end": "L005", "composition": "wide",
  "new_thing": "the question, as a picture the viewer can hold", "frame_prompt": "..."}]
```

A drawn look can carry the same opening on one take on twos (`"seconds": 8, "fps": 15`) and one more.

`40-plans/video-NN/length-intent.json` (`length --mode story` writes it before a treatment is chosen): the user's choice
that the story sets the length. The lock then carries `mode: "story"` and `story_size` (the treatment, its movements'
minutes, the subject's own range).

`70-edit/video-NN/sound-review.json` (sound-review writes it; `--out DIR` writes it there instead): `tracks_digest`
(the build it measured), `speech_db`, `export` (the finished file measured, with its sha256), `placements` (each
sound: `kind`, `file`, `start_s`, `end_s`, `under_voice_db` by its own file, `voice_over_it_share`, `in_the_clear_s`,
`stops_early_s`, `cut_while_sounding`, `end_between_lines`, `ends_with_the_film`, and with `--file` `in_export`: what
the finished file plays where no voice covers the sound, `under_voice_db`, beside what all the project's sounds there
ask for together, `project_asks_db`, and `differs_db`), `beds` (`music` and `ambience` apart, each with `plays`,
`none_for_long`, `share_of_runtime`), `turns` (`ordinary_gap_s` and, for each chapter's first line and each
key moment, `gap_s`), `pace`, `names` (each name with a use the transcript did not recognise: `uses`, `recognised`,
`line`, `nearest_heard`, `say`), `holds_not_listened`, `bare` (the stretches the cue script leaves without music on
purpose, with why: `Sound.bare`, for the owner's listening sheet only), `heard_twice` (the same seconds of a piece
placed twice: `cues`, `same_seconds_of_the_piece`, `heard_at_s`), `listening_items`, `between_words` (what the whole mix plays
in the voice's pauses, read as the references' gap level is: `pauses`, `gap_level_rel_speech_db`), `beds_together`
(all the beds, music and ambience, summed and read against the voice as a loudness meter reads both: `under_words_db`
and `between_words_db`, each `p10`, `median` and `seconds`, and `bands_under_words_db`, per band `p10` and
`median`; the answer sets the sound standard's figures beside them as `sound_standard`, 05) and `music_alone`
(`seconds`, `longest`, `under_voice_db_there`, `rises_when_alone_db`). All of it is levels, times and
counts: no model listened and nothing in it says how the film sounds.

`70-edit/video-NN/score/score-map.json` (`score-map` writes it; `--out DIR` writes it there instead and nothing in the
run): `cues` (each music cue: `id`, `motif`, `plays_s`, `piece_s`, `enters` and `leaves` (the nearest word edge it meets, `word`:
`word`, `line`, `its` start or end, `offset_s`; `inside_word` when it falls inside one; the `cut` and the
`held_silence` it meets; `fade_s`; `edge`: `heard` for a fade under 0.3 s, else `faded`; a longer fade-out's
`fade_begins`; and `piece`: what the piece is doing there), `accents` (its strongest notes: `at_s`,
`strength`, `on_word` with its line, or `in_a_pause`), `phrase_ends_s`, `level_moves`), `held_silences` (each with the
music under it and the accents inside), `key_moments` (with the music under each), `motifs`, `heard_twice`,
`without_music` (each stretch of 8 s or more: `from_s`, `to_s`, `seconds`, `why` from the cue script's `bare`, or
none), `music_share_of_runtime`, `pieces` (each file's `seconds`, `tempo_bpm`, `asked_bpm`, `key`, `fit`) and, with
`--file`, `export` (`file`, `sha256`, `soundtrack`: the rebuild check, the export against the sum of the project's
sounds per half-second and band: `lag_s`, `level_diff_db`, `blocks_off`, `off_at_s`, `bands_diff_db`) and each bed's
`in_export` (where its start is found in the export). Signals: a map of what plays where, never a verdict on it.

`bed-levels` answers a row per track. Beside its gain, `hits`, `bands` and `under_words`, the sound standard (05)
adds: `step_back` (the speech-band step-back: `targets_db` and `under_voice_db` per band, `short_db`, `asked`,
`applies`, `plans_db` or a `note` saying why it is left; once baked, `baked`: `before`, `after`, `depth_db`,
`split_hz`, `cut` (each `[from_s, to_s]` on the film's clock), `cut_s` and what is still `short_db`), `eq`
(`low_cut_hz`, `high_cut_hz`) and `departs_from_the_standard` (`how`: each departure; `why`: the plan's
`standard_why`). A recorded bed's baked copy carries the EQ and the step-back in its `derivation` (`eq`,
`top_stepped_back`: `db`, `above_hz`, `at_s`, `cut`). The listening sheet beside the deliverable
(`80-deliverables/video-NN/listening-sheet.md` and `.json`) is what the user answers; `human-review --answers` keeps
their answers.

With `capcut_draft`, `timeline-check` reads the narration's segments (file, timeline and source ranges, speed) from the CapCut project itself; the `audio_tracks` narration entry is then only a note. Either way the narration must be the edit plan's `narration_for_edit` file, unchanged, at 0 s, at speed 1, covering the file once from start to end.

## Media records (written by the gated workers, never by hand)

`60-visuals/video-01/stills-provenance.json`: `{"video": 1, "images": {"<file>": {"shot_id", "beat_id",
"uncertainty_shown", "style_lock_rev", "style_note", "style_departure", "frame_prompt_sha256", "production_rev", "treatment", "engine", "submitted_prompt",
"submitted_prompt_sha256", "drew_from", "file_sha256", "made_at"}}}`; a FLUX still adds `precision` (int8), `comfyui`
(its version), `models` and `model_bytes`, `request_sha256`, `caption_checks`, `caption_notes`, `caption_sha256`, `seed`, `steps`,
`size` and `refs` (each with its path and sha256: the run's own material or a style-lock reference, refused otherwise
as `item_N_reference_outside_the_run`), and, when there is one, `caption_accepted` (`issues`, `why`, `sha256`: a
stopped caption drawn on the director's word, from the job item's `accept_caption`, `{"sha256": "<the stopped
caption's>", "why": "<five words or more>"}`) and `people_question` (`prompt_excludes_people`, `hints`: what the
still's look must answer). A stills job item may also carry `style_note`, `style_departure`, `content_note` and
`on_caption_refused` (04). `submitted_prompt` is what the image model drew (the upsampler's caption, or the
approved request itself); `drew_from` says which: `caption`, `request`, or `request (its caption was refused)`;
`uncertainty_shown` appears for a shot that has one (04), and `style_lock_rev` names the style lock the still
was made under. `60-visuals/video-01/style-lock.json` (from `style-lock`, 04): `{video, rev, style_prompt, departs_when, palette, refs:
[{file, sha256}], visual_language_sha256, style_bible_sha256, locked_at, why, history}` (`departs_when`: the
phrases that would be another look, kept in `history` too). `70-edit/video-01/music-provenance.json`: the same with
`beats`, `caption_sha256`, `serves` and `direction` (the treatment's `sound`, and per beat its `sound_direction`,
`experience` and `pace`, with a key moment's meaning) per track, and its `config`, `steps`, `seed`, `duration` and
`caption_sent_sha256` (exactly what ACE-Step got: the worker sends at most 500 characters of a caption, and the gate
refuses a longer one, `track_N_caption_longer_than_the_music_model_reads`). `timeline-check` and `release-check` trace the project through
them. Pictures made any other way (supplied by the user, drawn) are accepted as a set with `direction-reapprove
--artifact stills --reason "..."`, on record.

`60-visuals/video-01/clips-provenance.json` exists only when the shot plan has a shot that moves (04):
`{"video": 1, "clips": {"<.../clips/S031.mp4>": {"shot_id", "beat_id", "clip", "motion_sha256", "still",
"still_sha256", "end_still", "end_still_sha256" (first-and-last-frame takes), "start_from", "start_frame", "start_frame_sha256",
"start_take_sha256" (a take that continues another: the shot, the frame cut from its last frame, and the take it was cut from), "sound_kept", "production_rev",
"treatment", "engine", "precision", "comfyui", "models", "model_bytes", "mode", "submitted_prompt",
"submitted_prompt_sha256", "negative", "seed", "size", "fps", "frames", "seconds", "megapixel_frames", "raw",
"raw_sha256", "generate_s", "gpu_peak_mb", "made_at", "conform": {"shot_s", "lead_hold_s", "motion_s",
"tail_hold_s", "motion_cut_s", "handle_s", "src_start_s", "file_s", "frames_shown_each", "take_frames_skipped",
...}, "file_sha256", "conformed_at", "sound", "sound_sha256" (kept sound), "earlier_takes": [{"raw", "raw_sha256",
"seed", "motion_sha256", "made_at", "generate_s"}]}}}`. One record per clip shot, at the clip's own place: `raw` is
the take as the model made it (kept in `clips/raw/`, the thing the motion sheet and the look are tied to),
`conform` how it was cut for its shot (written again by a cut after a retime; the take stands), `motion_sha256`
the motion the take was made from (prompt, mode, end still, seconds, fps), and `earlier_takes` how many it took.
The style lock may carry `motion_style` (the look as a take is told it; `style-lock --motion-style`), kept through
a relock.

A shot that moves, in `shot-plan.json` (every other field as for a still; the `frame_prompt` still makes its
picture, which is the take's first frame):

```json
{"id": "S031", "beat_id": "B04", "line_start": "L041", "line_end": "L042",
 "new_thing": "the meltwater finds the crack and the slab lets go: the cause seen as it happens",
 "frame_prompt": "A cross-section of frozen ground under a house on stilts ...",
 "medium": "clip",
 "motion": {"prompt": "Meltwater runs slowly down the crack from the surface and pools at its foot; the ground beside the crack darkens as it soaks, and the stilt above it sinks a little and comes to rest. The house, the sky and everything else stay still. Static frame, no camera movement.",
            "seconds": 5, "lead_hold_s": 0.8, "sound": "drop"}}
```

`medium` is `clip` or absent (a still). `motion.mode` is `i2v` (default: the take starts on the still) or `flf` with
`end_still` (another shot's id: the take ends on that still); `start_from` (another clip shot's id, needs `flf`: the
take starts on the last frame of that shot's take, and ends on its own still when `end_still` is not given; 04, "Takes
that connect"); `seconds` is the take's length, `fps` 30 or 15 (each
frame shown twice: longer takes inside the memory budget), `lead_hold_s` holds the first frame before the motion
starts, `sound` is `drop` (default) or `keep`. Removing `medium` returns the shot to its still, nothing else
changes.

A drawn scene, in `shot-plan.json` (04, "A drawn scene of its own"): `ground` stands in place of `frame_prompt`, and
the shot says what is drawn on it. Its still is the film's paper, made by `ground-stills` and recorded like any other
still (`engine`: `draw_tool ground`, with its `ground`). It never carries `medium: clip`: a drawn scene moves by its
drawing.

```json
{"id": "S044", "beat_id": "B05", "line_start": "L058", "line_end": "L060", "composition": "diagram",
 "new_thing": "the four makers side by side, to one scale: the gap the line only names",
 "ground": {"color": "#efe7d6", "paper": 0.5},
 "diagram_or_overlay": "four bars rising from one base line as each maker is named, the figure above each, the tallest ringed last"}
```

`ground` takes `color` (a colour of the film's palette), `paper` (0 flat, 1 the full grain), `vignette` and `seed`;
`{}` is the tool's own paper. `shot-check` refuses a ground shot with nothing drawn on it
(`shot_SNNN_ground_needs_its_drawing`), and `timeline-check` one whose drawing was never made
(`drawing_planned_for_SNNN_was_never_made`), as it does for any drawing the plan gives a shot.

A shot that shows a real thing names it: `"shows_real": ["R01"]` (ids of `real-things.json`, below). Its picture
carries the thing's own describing words (`prompt_words`), is steered by the thing's reference drawing (the file's
name among the shot's `refs`: asked for when the thing is shown as a `reference_drawing`), or the thing is drawn on the
shot (`diagram_or_overlay`). A prompt that asks the image model for an arrow, a chart, a graph, labels or a time line gives
those to a drawing, or keeps the painted one on the director's word: `"painted_graphic": "five words or more: why the
painted one is right here"`. A prompt that asks for a logo, a wordmark or a brand's lettering says what it reads and where it sits, and its shot
names the real thing (`shows_real`): `shot-check` warns of one that names none. A beat that had a drawing
or a shot that moves at the last passing `shot-check` and has none now says why on one of its shots:
`"instrument_change": "five words or more: why the film is better without it"` (04, "Carried through, or changed on
purpose"); `shot-check.json` keeps each beat's `instruments` (`drawing`, `moving`) for that comparison.

`30-research/video-01/real-things.json` (agent written once per film from pages looked at in the browser pane;
`real-things` and `shot-check` read it):

```json
{"things": [{"id": "R01", "name": "the maker's first shock-resistant watch", "kind": "product",
  "recognised_by": "an eight-sided bezel round a square face, four round buttons under raised shoulders, a ribbed resin strap",
  "proportions": "the case about as wide as it is tall; the face a little under half the case's width",
  "colours": "matt black resin, a red rule round the face, grey liquid-crystal digits",
  "lettering": "the model name in small capitals above the face, written here exactly as it reads",
  "prompt_words": "optional: the words every prompt that shows it carries, word for word (its real name, shape, parts and where they sit, materials, colours, its lettering in quotation marks)",
  "sources": ["https://... the maker's own page", "https://... a museum's record"],
  "looked_at": "2026-12-06, in the browser pane",
  "shown_as": "reference_drawing",
  "reference_drawing": "60-visuals/video-01/reference-drawings/R01.png",
  "compared": {"at": "...", "how": "...", "differences": "none seen", "sha256": "...", "file": "..."}}]}
```

`shown_as` is `precise_prompt` (painted by the image model, called by its real name, from words that describe the real
thing itself, its marks and lettering included, each picture set beside it), `reference_drawing` (an accurate drawn model of it, made with the drawing tool and compared
with the real thing), `plain_lettering` (its name set in the film's own lettering, with no mark), `described_only`
(the picture shows the kind of thing and claims no more: for a thing whose exact look does not matter in its scene) or
`not_shown`. Which one is the director's judgement of what the thing is to the film (04, "Real things shown truly"). `recognised_by` (eight words or more) and `sources` are
required. A `reference_drawing` is a file of this run and carries `compared`, written by `real-things --compared` and
tied to the file's hash: a drawing changed afterwards asks for a new comparison. A film that shows no real thing says
so in the same file: `{"things": [], "none_because": "five words or more"}`. The question is asked once of every film
(`real_things_not_considered`), and it is never a reason to add a brand or a product to a scene.

`STUDIO/data/films-ledger.json` (written at release, read when a film is cast, 00 §6):
`{"what", "across": ["what repeated across the films without being chosen again", ...], "films": [{"run", "video",
"title", "released_on", "length_s", "niche", "subject", "promise", "appetite": {"standing", "assumes"} (how the chosen subject stood with viewers when it was chosen and what the choice assumed; null for an older film), "opening": {"kind", "first_words",
"first_picture", "question_arrives_s"}, "ending": {"kind", "last_words", "last_picture",
"returns_to_opening_picture"}, "structure", "look", "narrator": {"voice", "model", "wpm", "character"}, "devices":
[...], "pictures": {"shots", "per_minute", "seen_again", "with_drawings", "moving"}, "sound": {"music_pieces",
"music_share", "bed_under_voice_db", "held_silences", "master_lufs"}, "weakest_stretch": {"where", "what",
"source"}, "readers_also_found": [...], "owner_feedback": [{"on", "file", "kind", "words", "answers", "found",
"done"}], "notes"}]}`. Facts and the readers' own findings, short; `owner_feedback` holds the owner's words exactly as
`human-review` recorded them against the file they heard or watched (with their listening-sheet answers when there
are any; the kit drafts them), and what its director found there and did for them (`found`, `done`); it is empty when
nothing is on record.
`director_kit.py ledger --run "RUN" --video NN` drafts a film's row from its run into
`RUN/workbench/films-ledger-row-video-NN.json`, with the fields only its director can write named in `yours`
(`subject`, `opening.kind`, `ending.kind`, `structure`, `devices`, `weakest_stretch.what`, and `found` and `done`
for each of the owner's words); `... ledger --run "RUN" --video NN --add ROW.json` puts the finished row in and
refuses one whose director's part is empty. `across` is
prose a director keeps by hand when a new row shows a habit forming or breaking; nothing computes it and nothing
checks a film against it.

A blueprint may name what the viewer follows through the film: `"through_lines": [{"name": "the caretaker",
"said_as": ["caretaker", "Anna"]}, {"name": "the thaw line", "said_as": ["thaw", "four degrees"]}]`. `run-sheet`
then shows, per through-line, the beats where it is spoken of and where a picture is planned for it, and its longest
absence (10 §4). Optional; nothing requires it.

Again these are a small excerpt, not a passing whole-film timeline. Fill every segment until the actual project ends, with meaningful beat IDs and no gaps; base timestamps on CapCut project readback. A passed timeline gate is not an export: the exported MP4 gets its own checks (05), and a person's watch or listen is offered, never required.
