# 10 — Creative direction: one vision for the story, the voice and the picture

The director's job is to decide how *this* story is told, heard and seen, so that a viewer enjoys every minute of it.
Not "what does this niche usually do", but "what would make this subject, for this audience, at this length, a
pleasure to watch". Evidence informs that decision; nothing here is a formula. Every example below is an example,
from one kind of video, not a rule for any niche. Who decides, for whom and to what standard is manual 00 (the desks,
the YouTube viewer, the creative loop): sit there while you decide; this manual says how each decision is worked out,
recorded and put in front of fresh eyes.

The code around this stage checks only that the process happened: the evidence was measured, real alternatives were
written, an independent reader saw them, the decision was locked before the script, every reviewer finding got an
answer. It cannot tell a good treatment from a dull one. That is your work.

## 1. Read the references as films, not as data

`av-profile --run "RUN" --refs V###,...` measures each reference the same way our own narration and export are
measured later, and writes a **watch sheet** per minute: a frame every 5 seconds with the words spoken under it, and
the minute's numbers on top. Open the sheets in order. Read them the way an editor scrubs a timeline: what is the
viewer seeing *while* they hear this sentence?

Profile the comparable references (the length lock's) and any reference whose craft you want to learn from, in any
niche. A technique from an unrelated niche can be exactly what this story needs; its pacing usually is not. Evidence
that cites a reference outside the locked niche (not among the niche lock's members, 01) declares it in `evidence.borrowed` (`[{ref, technique, not_taken}]`):
the technique borrowed, and the subject assumptions not taken.

Every reference the direction cites has its content review (01), and no observation sits inside material it
excluded (`direction_cites_excluded_material`), unless the observation is about a useful element inside that
moment and says exactly which (`borrows_only`, a few words: "the cigarette-case exchange, not the prayer"); a
restricted segment lends how it is told, never what it shows. A
reference whose story depends on excluded material (`too_dependent`) still teaches its craft; never its story. When
leaving material out takes away something the story needed, invent the bridge: a different, original way to do that
narrative work, never the same device renamed and never filler.

For each reference, answer with timestamps:

- **The viewer's state, minute by minute.** Curious, amused, tense, moved, oriented, lost, bored? Where does the
  reference itself sag? (It will; popular videos sag too.)
- **What the narration does there.** Tells, teases, jokes, confides, lists, explains, reacts, goes quiet. Who is the
  narrator to the viewer: a guide, a friend, a witness, a storyteller at a fire, a sceptic?
- **What the picture does.** Shows what is said, shows what is *not* said, contradicts it, waits, explains with a
  drawing, lets a face carry it.
- **How picture and voice relate over time.** When does the cut speed up or hold? Does a new picture land on a new
  idea, or every few seconds regardless?
- **Sound.** Where music carries mood, where it drops out, where silence does the work.

The measurements give you the parts you can't perceive directly:

| Measured | What it shows | What it can't tell you |
|---|---|---|
| speaking rate per window, and how it varies | where the narrator speeds up and slows down | whether the speed feels right |
| pitch range and word-to-word pitch movement (semitones) | how much the voice moves; a flat stretch reads low | whether the movement is warm, irritating or forced |
| loudness contrast between words | emphasis | which words should be stressed; a music bed flattens it, so compare a dry voice with a dry voice |
| level in the gaps between words | a music/ambience bed under the voice (high) or silence (very low) | what the music is or does |
| cuts per minute, shot lengths, moving share, same picture again | rhythm, stillness, motion, reuse | whether a shot earns its length |

These are proxies, not taste. A narrator who moves a lot can still be tiring; a narrow one can be intimate. Label what
you write: `[O]` observed at a timestamp (a measurement included), `[I]` your inference about why it works, `[H]` a
hypothesis this film tests (what it should do for the viewer, and how the final watch will show whether it did), `[U]`
unknown. View counts and popularity prove nothing about any single technique. A pattern several references share is
evidence of a convention and of what it can do, not proof that it caused anyone to keep watching: read it in its scene,
for the experience it serves. An idea of ours that no reference uses is welcome: say it is ours, what it should give
the viewer, and judge it in context. The aim is informed originality, not evidence-shaped imitation: the references
show what audiences are used to and what a device can do; this film's choices come from its own story.

**The models stay beside the film.** The references the direction cites (`evidence.references`; `evidence.models`
names a few of them when only those set the bar for this film) are its models, and what was measured of them does not
stop at the length lock. `beside-models --run "RUN" --video NN` sets them beside this film, model by model, with the
range they span: cuts a minute, how long a picture stands, how often a picture is seen again, pauses, the sound
between the words and how far it moves. The picture plan is read this way at `shot-check`, the mix at `sound-review`,
the finished file at `release-check` (`beside-models --file` shows its table). Inside the models' range nothing is
asked. Outside every model on
picture rhythm or on the sound between the words, the film does something none of its models does: sometimes that is
the idea, sometimes an accident nobody chose. Decide which; then change it, or write the reason
(`40-plans/video-NN/craft-choices.json`, 07; twelve words or more), which is shown beside the numbers at every later
check. A range needs two measured models, and it is never a target: the models show what this audience is used to, not
what this film must do. On picture rhythm nothing waits for the reason (2026-12-08: asked for, it was answered by
adding pictures to move a figure); on the sound between the words the checks wait for the change or the reason.

**Read what moves.** For each reference say what on screen really moves and what it gives the viewer there: footage
of a place or a process, animation that *is* the explanation, a camera drifting over a still, a drawn build, or
nothing at all. Note where the movement arrives (on the scene that must be felt, on the step that must be
understood, everywhere, nowhere), how long it runs, and what the film does when it stops. The measured `moving
share` says how much of a reference moves; only the watch sheet says why. A niche has a motion grammar the way it has
a cutting rhythm: write it into the creative profile, because it is what tells this film where a shot that moves
(04) would be at home and where it would look borrowed.

Write what you learn into the cards (`audiovisual_moments`, `narration_delivery`, `delight`: 01) and the niche's
creative profile (02): what makes these videos *enjoyable*, not only what they contain, and what remains unexplored.

**Two shelves beside the references.** The references are the niche's models. `STUDIO/reference/benchmarks/` holds
study notes on exceptional work from anywhere (how it opens, what it shows and what moves, how its sound is built),
read when the bar is set (`strategy.craft`, 00 §6) and added to by every film. `STUDIO/data/films-ledger.json` is
what our own finished films did, read at the same moment so a habit is seen as one.

## 2. From the story approach to an audiovisual treatment

02 finds the *subject* (topic discovery: `subject`, what it offers this audience, its payoff and the value the film must carry) and chooses the *story*: the angle, the approaches (as many genuinely different ones as the subject allows; nothing counts them) and why one wins. The strategy's `progression` is how the subject's researched progression is told across the film's length, and each treatment shows in its samples how it makes the researched values land. The **treatment** decides how
that story sounds and looks, as one idea. Write as many treatments of the chosen approach as genuinely differ:
different narrators, different relationships between picture and word, different emotional temperatures. Not one
treatment at three intensities. (The record takes two to four: the blind comparison needs two, so the second is a
real alternative you could make, never a slot filled. Where the way of telling is plain from the subject, the second
is the strongest thing that could be said against it.)

To make the range concrete, three ways one subject could be treated (an illustration, not a menu): a dry, amused
narrator who treats the history as a series of human bad decisions, over bold flat illustrations and quick cuts; a
hushed, close narrator who stays inside one person's evening, over painterly stills that hold long; a curious
explainer who keeps stopping to show how something works, over diagrams that build up on screen.

Each treatment decides:

- **narrator**: who is talking, their relationship to the viewer, their energy range, how much licence they have
  for humour, warmth or emotion, and what they never do.
- **writing_voice**: sentence music, diction, devices it uses sparingly, and devices it avoids.
- **structure_and_pace**: where it accelerates, where it holds, where the long breath comes.
- **visual_language**: the medium, palette logic, composition and motion grammar, recurring motifs, the film's drawn
  language (what it really draws and animates: its stroke, the few colours that carry a meaning, the two or three
  builds it stands on, a drawn motif that grows through it; or one sentence on why this telling is better with no
  drawing; 04, "Choosing the instrument"), how a real brand, product, place or object is shown truthfully when the
  subject is one (04, "Real things shown truly"), how this look draws a person or an animal so that it is simplified
  and still properly formed (04, "Living beings, properly formed"), and what really moves, if anything: which kinds of moment in this film are shots that move
  (04, "Choosing the instrument"), how this look moves when it does, and what stays still on purpose. "Nothing moves:
  the stillness is the film" is a complete answer; "it moves throughout because it can" is not one.
- **sound**: what music is for in this film, and where silence is. Music carries most of a film (the owner,
  2026-12-03; 05, "Music carries most of the film"): say how it moves with the story (where it enters, develops,
  changes, thins and stops, which themes it has and how they come back) and where the film is stronger without it (a
  narration-only passage, a dry line left alone, the world's own sound, a held silence), each for what it does there.
  No share of the runtime is set, and a niche that wants less music says why.
- **audiovisual_relationship**: when the picture carries what the words leave unsaid, and when the two meet.
- **emotional_course**: how the feeling moves across the whole runtime.
- **evidence_used** and **departures**: which reference observations support it, and where it deliberately does
  something the references don't, and why. Consequential choices (the approach, the treatment, the narrator, the
  picture device, how music and silence are used) name their evidence and reasoning briefly, here or in the review
  files, keeping observation, interpretation and our own idea apart; small choices need no citation. The same reasoning
  carries through every later stage (delivery and tags, pauses, stills, drawings and moves, music, captions, cuts),
  so all of them serve one viewing experience: polish that keeps personality, clarity and surprise, with humour,
  intensity or drama where the material calls for them.
- **risks**: how this treatment could get boring, cute, theatrical or monotonous over twenty minutes.
- **carries_values**: for every payoff value (`value_to_carry` marked `"payoff": true`, 02), how this treatment
  delivers it, in its own terms (`[{value, how}]`). The research shapes the treatment here; its fields are not copied
  into it.
- **movements**: how the whole video unfolds, in order: what the viewer gets in each movement and roughly how many
  minutes (`[{what, minutes, promise}]`), with `promise: true` on the movements that deliver what the opening makes
  the viewer want (the experience, the answer, the result they came for). The order is the order in which the viewer
  should learn, which is not automatically the order in which things happened: chronology, following one person,
  opening on a discovery or a problem, a mechanism before its consequences, evidence revealed piece by piece,
  interleaved perspectives are options, never templates, and a chronology is kept when it is the strongest telling.
  Every movement before the promise is delivered has to give the viewer something on the way (a discovery, tension, a
  laugh, an explanation that clicks, a reason to care): that is anticipation. Background the viewer doesn't need yet,
  given before they have a reason to want it, is delay, and every wait raises the bar for what fills it (narrative
  debt). There is no time limit: a mystery can hold its answer to the end when the way there rewards; a tutorial
  delivers its result step by step; a slow, quiet passage can be exactly right. `direction_facts` reports each
  treatment's minutes before its first promise movement and what comes before it: facts for you, never a verdict.
  Added up, the movements are this treatment's own length: where the story sets the length (03), that total is what
  gets locked once the treatment is chosen. Give each movement the minutes its telling needs, never minutes to reach a
  figure.

Then write its **samples**: the opening, a quiet middle and the moment where its value lands hardest (its turn
when the subject has one, `turning_point`; otherwise its best demonstration, clearest understanding or biggest
laugh, `strongest_moment`, never a turn invented to fill the slot), each as the narration (50+ words) and
what the viewer sees. The samples are where a treatment proves its voice. A treatment that can't make a quiet middle
interesting will sag in the real film; a treatment that only works at full volume will exhaust. But three good
samples do not prove the transitions between them, nor a middle the samples never show: the movements carry the rest
of the video, and each one has to be worth its minutes on its own material, not filled with facts because research
holds them.

Don't default. A serious subject isn't automatically grave, a light one isn't automatically jokey, and the
documentary voice is one option among many. Ask what the subject's own nature and the audience's purpose call for.
Playfulness can carry a hard subject (never at the expense of the people who suffered in it); calm can carry an
exciting one.

Optional, when it helps and the user allows: free local stills (FLUX) for the sample moments (an image job with
`"purpose": "treatment_preview"`, each item naming its treatment and moment, 04); for a treatment that relies on shots
that move, one pilot of that motion made from such a preview still (`director_kit.py motion-pilot`, 04: five minutes of
this PC, and it shows whether this look survives being moved); and a short paid voice probe (05) for the user to hear a
narrator and the agents to measure it. None is required; all are evidence, not decisions. A treatment judged on real
pictures is judged on what the viewer will get, so when the choice between two treatments is close, make the pictures.

## 3. Choosing without scores

No numbers decide this. Two things do:

1. **A blind comparison by one fresh reader.** `review-packet --kind treatment` writes the treatments' descriptions
   and samples under random labels, without your rationale. Spawn one new agent whose whole prompt is to read that
   file and follow it. It says which it would watch to the end, where each would wear thin, what feels like a
   template, and whether voice and picture feel like one idea. When the user gave an exact topic or story, or the
   niche scope has its `boundary` (02), it is also asked whether each treatment is still a video about what was asked
   (for a niche: still a video of that niche); a "partly" or "no" becomes a finding. The reader also sees how each
   treatment unfolds (its movements, without your marks of where the promise is delivered) and says when it would
   first get what the video promises, whether the middle would hold it and whether it stays one video to its end.
   `review-record` seals its findings. Answer each one.
2. **Your decision, with reasons.** Which treatment sustains the whole runtime (not the best first 30 seconds),
   fits the subject's truth and the audience's purpose, and keeps the promise the subject was chosen on (distinct from
   the references where that serves the viewer, never for its own sake); and what you take
   from the others. Write it in `decision`, with `carries_payoff`: how the chosen treatment makes the payoff land;
   `promise_and_delivery`: how it keeps the opening's promise (where it is delivered, what the viewer gets while
   waiting, and what the blind reader said about it); and `length_fit`: how its telling compares with the format,
   density and narration of the references the length and pace were taken from (`direction_facts` shows the length
   lock's cohort and why it was comparable). A cohort shares a niche with the video, not necessarily its format:
   when they differ, say why the runtime and the pace still fit, or ask the user for a length decision (03); the lock
   is never changed silently. And `pacing`: the reference narrators this narration follows, each with `relevant`
   and `why` (its narrator and delivery, format, density and terminology, sentences, emotional course, natural
   variation, pace while speaking against overall, pauses and what the audience must catch), `range` (where in the
   relevant narrators' range this narration belongs, and why) and, when only one is relevant, `uncertainty` (03:
   several where several match, never an average, never one convenient reference). The narrator is chosen later
   for quality, not to fit a pace (05).

Where the story sets the length, lock it now: `length --run "RUN" --video NN --mode story` takes the chosen
treatment's movements and the narrators `pacing` marks relevant (03). Tell the user the figure before any paid
narration.

Then `direction-lock` (it needs a length lock). The script and the beat directions are written from the locked treatment. A new lock is
stamped `planning_rules: 10`, kept through `--revise` (10, the owner's brief of 2026-12-07: a drawing or a shot that
moves which the approved shot plan gave a beat is carried through or changed on purpose, 04; 9, the briefs of
2026-12-06: each beat's delivery plan, what a drawing does exactly never asked of the image model, a planned drawing
made, a real thing shown from a checked drawing, 04 and 05; 8, the owner's brief of 2026-12-05: each finalist's appetite
reading and promise, the choice's audience case, and the public figures of the niche's references, 02 "Who wants
it, and how we know"; 7, the moving opening of 2026-11-30, which the owner withdrew on 2026-12-08: the number keeps
its place and asks nothing (04, "How the film opens"); 3, the
storytelling rules of 2026-11-24: each treatment's
movements with its promise marked, the decision's `promise_and_delivery` and `length_fit`, and a key moment's
dependency never called a mystery unless it is withheld, 03; 4, the pacing rules of 2026-11-25: the decision's
`pacing`; 5, the rules of 2026-11-26: the chosen subject's outward look and working promise, `selection.coverage`
and `selection.promise`, 02; what a script that grew past its first whole draft carries, 03 (the wording of key
lines on unconfirmed claims, also brought in then, went on 2026-12-10); 6, the craft rules of the same day: the chosen subject's own size,
`runtime.natural_minutes`, 02; the opening contest, §4; a reason where the film lies outside every one of its models,
§1). A lock stamped 2 to 9 keeps its plan the same way: the rules added after it reach it as advisories
except where a substantive revision reaches (one that changes what production must do, recorded in
`planning_migration`; the pacing rules when that revision also changes the decision; the subject rules of 5 and of 8 when
the subject is chosen again, its script rules when the script is sent back to work; of 6, the size with the subject,
the contest with the script, the craft reasons with the shot plan, the stills, the music or the edit). A revision of reasons alone
brings no newer rule. A lock without the stamp was approved before 2026-11-24, and it
keeps its plan: the planning rules added that day reach it only as warnings that start "advisory (this direction was
approved before the planning rules of 2026-11-24, which it need not follow): ..." in plan-check, shot-check,
audio-check, media-check (both workers) and release-check's final review. They are: evidence from outside the locked
niche (`evidence.borrowed`), the comprehension classification and its grouping, the
blueprint's `audience_knows`, the niche scope's `understood_as` and `boundary`, every payoff check (the candidate's
`payoff`, the payoff value, each treatment's `carries_values` for it, `decision.carries_payoff`), a music track's `serves`, a missing style lock, pace signals not examined, key moments not
reconciled, and the fresh read after a revision where it matters. Never advisory, for any run: safety and content
flags, an added child, money (the paid ledger, calibration), asset integrity (file fingerprints, stale renders, a
changed bed), and the export and release checks. When such an older direction is substantively revised (the
revision sends artifacts back to work: a new production revision), the current rules apply where it reaches: the
sections it changed and the artifacts it sends back, recorded in the lock as `planning_migration` and accumulated over
revisions (a new sound for the treatment, say, reaches the beat map, the music and the edit: a new bed must say what
it serves, while the shot plan's and the script's rules stay advisory). A harmless revision (evidence, reasons,
samples) migrates nothing, and nothing the revision does not reach is reopened. Changing course
later is allowed and sometimes right: re-lock with `--revise "what changed and why"`. The lock compares the direction
field by field and says what the change touched (`affects`, and `outdated_now` for what exists):

- The evidence, the alternatives, the reasons and the samples touch nothing: same revision, nothing to redo.
- In the chosen treatment, the narrator touches the beat map, the script and the recorded narration; the writing voice
  the script; structure and pace the beat map, script, shot plan and edit; the visual language the shot plan, style
  bible, stills and edit; the sound the beat map, music and edit; the audiovisual relationship the beat map, shot plan
  and edit; the emotional course the beat map and script; how it carries the payoff values (`carries_values`) the beat
  map and script. In the strategy, the viewer's experience and facts as
  experience touch the beat map and script, the progression also the shot plan and edit, the picture's contribution
  the shot plan, style bible and stills, sound and breath the beat map, music and edit. Another approach touches the
  beat map, script, shot plan and edit; another treatment touches everything.
- Each touched piece is updated for real (its own checks then apply: a script edit beyond a trim gets a fresh read) or
  kept on record with `direction-reapprove --artifact NAME --reason "why it still serves the treatment"`, before the
  stage that uses it continues: `plan-check` and paid narration for the script and beat map, the image workers for the
  shot plan and style bible, `retime-shots` and `timeline-check` for the narration, stills, music and edit.
- Refining the chosen treatment needs no new blind read; it is shown at every plan-check. A treatment never read, or
  rewritten so far that under 70% of its vocabulary (its movements included) is what its reader saw, gets its own
  blind read first. A change to the movements is a change of structure: it reaches the beat map, the script and the
  shot plan.

**Reconsidering the treatment.** A lock protects the direction from drift, never from a correction. When two
independent readers find the same major problem, the revision between them did not reach its cause (06, "A problem that comes back"). A structural or
treatment cause is answered by re-planning: revise the chosen treatment (its movements, its structure and pace, or
another treatment) and re-lock with `--revise`, keeping what works (the voice, the strongest material, the samples
that landed); the script and what follows it are rebuilt from the new plan and read afresh. A duration cause is a
length decision the user approves. A premise cause (the subject does not carry the video as one story at this
niche's size, or the film made is not the one its title promises) is answered at the premise (02, "Is this still
the video?"): mending lines, or renaming the film after what was made, leaves the cause where it was. A kinder verdict from a later reader does not close a major problem that reader
still names.

## 4. Beat direction: the treatment, moment by moment

The treatment is the film's identity; it is not one setting held for twenty minutes. In `beat-map.json`, each beat
says:

- `experience`: what the viewer should feel or understand by the end of it.
- `narration_direction`: register and energy here, and what the words do (explain, tease, confide, react, joke,
  list, land, go quiet).
- `visual_intent`: what the pictures show that the words don't; composition, motion, atmosphere. When it names
  something drawn or animated (a diagram, a count, a labelled build, a route traced), one of the beat's shots carries
  that drawing: `shot-check` lists a beat that names one and has none.
- `sound_direction`: music, bed, silence, a single sound with a job.
- `pace`: brisk, unhurried, quickening, a held breath. It is read against this film's own pace, never a universal
  range, and slower is not better: once recorded, `narration-measure` reads each beat against the narration's median
  and its natural variation (`pace_signals`, 05: evidence to examine, never a verdict), and an explicit
  `pace_relative` (`slower`, `same` or `faster`) says it outright.

**What happens, why it matters, what it pays.** A viewer can follow every event and still not feel why the important
ones matter; they can know why and still not get the reward. These fail separately, and an accurate, coherent script
can fail the second without anyone noticing, least of all a reader who already knows the subject. For the few beats
the film is built around (`key_moment`), decide all three before the script, in `significance`: `matters_because`
(why it matters inside this video, in the viewer's terms: what is at risk or gained, what question it answers, what
setup it pays, what the viewer can now do or see differently), `reward` (what the viewer gets there: an answer,
relief, a laugh, a skill, awe, a feeling), and what they must already know for it to land, its `depends_on` (given
earlier, or withheld on purpose) or `self_contained` (why it needs nothing earlier). Where the subject's payoff (02) `builds_to` one moment or comes
in `several`, the value it delivers (`"payoff": true`) lands at a key moment; a `progressive` payoff is carried by
more than one beat; it is never dropped. Significance is whatever this
viewer came for: a joke's lies in its setup, a tutorial step's in the problem it solves, a reveal's in what it
changes, a quiet scene's in what it lets the viewer feel. Never manufacture danger, conflict or a twist the material
does not have, nor a key moment the video doesn't have (one whose value builds step by step marks none and says how it builds
in the blueprint's `reward_shape`; such a film still gives the same care, why it matters, how it is staged, its four
lines, to its opening and to the two or three steps the viewer most needs to get right). How surely a moment says what it
carries is the niche's way of telling (its creative profile, 02; the owner, 2026-12-10). Then plan where the viewer learns what they need: before
the moment, enough to recognise what it means when it comes, without explaining the payoff in advance; a mystery held
on purpose stays held. A verdict afterwards ("historians judged it decisive") confirms a meaning the viewer already felt; it cannot give the moment the weight it lacked when it happened. When a moment is understood but not felt, find the cause before the cure: context missing or
given too late, a consequence never shown, a relation the picture never makes, too much at once, a payoff that
answers no expectation, a weak idea. Fix that cause with the means that fits it (one clearer line, a picture or
drawing that shows the relation, another order, a stronger setup, a different idea); more narration, a louder
delivery, a diagram or a pause is never the default.

**The strongest authentic significance, never a manufactured one.** Two things connected by place, theme or time are
told as that connection: a letter's warning and a later revolt in the same land are a coincidence of place, not a
prediction; a correlation is not a cause; a logically possible outcome is not a certain one. Say the link the evidence
gives, plainly, and let its strangeness do the work. And what a key moment leans on must be in the viewer's hands when
it comes: a name, place or fact given once, long before, is planted with its significance when it first appears (what
it is and why it will matter) and re-anchored in the narration at the moment itself; a picture can reinforce that,
never rescue a relation the words never make. Calling such a dependency a mystery is right only when the beat
withholds it on purpose (`depends_on` with `withheld`); plan-check refuses it otherwise (03).

**Staged, not reported.** A moment the film stands on is something that happens to the viewer, not a sentence they
are told. Its `significance` says what it must do; staging is how. Stagings differ as much as moments do, and using
the same one each time is how a film starts to tick. Some, as possibilities, with what usually kills each:

- *A reversal is set up.* The viewer is given the ordinary picture and holds it; they learn why it matters; the
  evidence is shown, a piece at a time; the turn comes in one short plain line; its consequence is seen; then a
  breath before anything new. (Forty street pigeons, no two alike. Wild animals of one kind look alike. So these are
  not wild.) Killed by saying the turn before the viewer holds the ordinary picture, or burying it mid-sentence.
- *A marvel is looked at.* Nothing is withheld: it is shown at once, then closer, then closer again, each look
  giving something the last did not (the whole watch, the escapement, one tooth catching). The words follow the eye
  and say less than usual. Killed by explaining before showing, and by hurry.
- *A process is watched through.* Where it starts, what moves, each step in order with what would go wrong without
  it, where it ends; the viewer's pleasure is seeing the next step coming. Often the place for a shot that really
  moves or a drawing that builds. Killed by a skipped step, or by talking over the busiest second.
- *A demonstration.* The test is done in front of them, the two things set side by side, and the result arrives on
  screen a breath before the voice names it.
- *A step the viewer can copy.* What they need, said first; the action in the order the hands or the body do it, one
  action to a sentence; the one thing to watch; what right looks or feels like; the commonest wrong way and its
  rescue. Killed by a step named and not shown, by a picture of the finished state instead of the doing, and by a
  caution that arrives after the action.
- *The viewer does it now.* Asked only for what they can do where they are; given real time to do it (the voice
  counts, or goes quiet for as long as the doing takes); a picture they can follow at a glance from where they stand;
  then the film names what they just felt and builds on it. A viewer who only watches loses nothing. Killed by
  talking through the doing, and by never returning to what they felt.
- *A puzzle the viewer solves a beat early.* The pieces come in an order that lets them get there first; then the
  film confirms it. (A louse that lives only in clothing; the date it split from the head louse; so, the first
  clothes.) Killed by a question that contains its answer, or by one piece too many.
- *A comparison that can be felt.* The number against something of the viewer's own, drawn to scale, held long
  enough to read.
- *A scene.* A person, a place, a day, a decision, with what they knew and did not know: for the finds the research
  took two levels down. Killed by invented thoughts and feelings.
- *An object examined.* One real thing turned over: what it is, what is odd about it, what the oddness means.
- *A joke is timed.* The set-up plain, the turn last, in the fewest words, often with the picture carrying it while
  the voice stays level; then on, without waiting for the laugh.
- *A quiet fact gets a plain sentence and room.* No build at all: the fact, said simply, on a picture that holds.

For each such moment write its four lines (below), then ask: could the viewer tell a friend what happened here and
why it mattered; did it happen to them, or were they told about it; and is it staged differently from the moment
before it? Nothing checks this, and nothing should: a film whose moments all follow one recipe has only one moment.

**What carries the viewer from one moment to the next.** (02's story engine has the kinds of spine.) Whatever this
film's is, write it on one page before the script, as the viewer lives it and not as the subject is filed: for each
stretch, what they have just been given, what they now want, what they get next. Where curiosity is the engine the
page is a ladder of questions, each in the viewer's own words ("so who made them?"), with where it opens and where
it is answered. Then look at it. A question answered in the sentence that raises it gave nothing to want. One left
open for six minutes with nothing between has been forgotten. A stretch with no question open is where a film turns
into a report, unless something else is carrying it there (a process being followed, a place being enjoyed). The
best answers make the next question better, not merely next. Where the spine is something else, the page shows that
instead: the steps of the build and what each adds, the stations of the journey and what each shows. Let the viewer
do some of the work: a guess invited before an answer (it helps when the eyes have something to guess with: the
possible answers drawn side by side, or the prediction drawn before the evidence arrives, so the answer is seen to
match or not; asked to guess over a picture already used up, a final reader of one film said their attention
drifted just before one of its best payoffs), the piece that lets them see the next step coming, a small
thing left unexplained for a minute because it will be paid. And look down the page at the kinds of reward: where
every stretch pays in the same coin (fact, fact, fact), change some for a picture, a laugh, a thing to try. Beside each stretch, write what the viewer must still hold for it: the few names, numbers and threads it leans on (in `outline.md`'s ladder, a column "They must still hold"). That is where a stretch leaning on six things, or a payoff whose setup was minutes ago, is seen before a line is written, and decided: the setup planted again just before, a name that does not return left unnamed, a number left to the picture (§5, "Heard once").

**What this film carries, beside the niche** (the owner, 2026-12-10: "the system should be inteligent on itself to know how much content to plan for the video based on the niche creative profile and other data and evaluate if the video is complete,compelling,curious,and perfect and not just suppose"). Under the ladder, `outline.md` sets the film's load beside the niche's members of a similar length (the creative profile's "How much a video here carries", counted from their cards): its sections and their likely seconds, how often it gives something new, its key moments and the longest stretch between them, the setups it must pay, the people the viewer must hold. Where it carries more than this niche's videos do at that length, decide what merges, lightens or goes, or keep the larger size on purpose and say why; where it carries less, look for deeper material, never padding. They are facts to decide with, never a quota: the paper cut sets the written draft beside the same measures, and the relay the film as it was heard (06).

**The first minute is chosen, not only written.** The opening carries the click and the first decision to stay, and
the first one written is rarely the strongest the material allows. It is worked on early, before the whole script is
written to follow it, and looked at again once the draft exists. It starts from how this niche's best videos reward
the click (§5, "Where the video starts from"), never from a slow build by habit. Unless the way in is plainly right, write openings
that begin somewhere genuinely different from the same material (another moment, another person, the question
instead of the scene, the viewer's own street instead of the past, the doing instead of the explaining), as many as
are really different, each as
about the first minute of narration (50 words or more) and what is on screen, with its `way_in`
(`40-plans/video-NN/opening.json`, 07). The shelf goes with them: your title and thumbnail ideas among the titles a
viewer would see beside this film (`shelf`; left out, it is the working promise among the titles `selection.coverage`
found). `opening-packet --readers N` writes one blind packet per fresh reader, each
with its own order and one viewer's stance: new to the subject, a regular of the genre, or half-attending.
`opening-read` runs them (or one `static-cold-reader` per packet) and `opening-record` seals what they said: what each
opening made them want, where attention slipped, what they now think the video is, which they would keep watching,
which title they would click. That is evidence, never a vote. Decide in `decision`: which opening, why, what the
readers said and what you did with it, what you keep from the others; then write the script's first lines from it
(`plan-check` says when they no longer hold the opening that was read). A subject with truly one way in says why
(`single_opening_why`, twelve words or more) and goes on.

**The opening sets what the film must pay** (the owner, 2026-12-07; a full draft was written before its opening was
chosen, the readers preferred two other openings, and nothing showed the chosen one had taken what they liked). The
opening is not a hook that can be swapped at the end: the title and picture, the first half minute, the way the film
unfolds and the place it ends are one promise. An opening that promises a night to live through commits the film to
being lived through; one that promises an investigation commits it to its discoveries, in an order that keeps
finding things out. So it is chosen before the draft, the draft is written to pay it, and when the readers would
have kept watching another opening the decision says what of theirs the chosen one takes, and takes it. Then read
the whole draft against it on the paper cut: does each stretch pay a part of what the first minute promised?

**The opening and the key moments are written in four lines, before the script.** A script written first and
illustrated afterwards gives pictures that repeat sentences, and words that describe what a picture would have shown.
For the first minute and for each key moment, write in `outline.md`, moment by moment, what is **heard** (the line, or
none), what is **seen** (the picture, and which instrument it is: 04), what **moves** (nothing; the camera across the
still; a drawing building; the thing itself, in a shot that moves) and what **sounds** (music with its job, a sound of
the world, silence); and, where the viewer is asked to do something, what they **do** and for how long. Then cut
from the heard line everything the other three now carry, and let a picture arrive a
breath before the words that explain it or a breath after the words that set it up. Four lines a moment, a dozen
moments at most: it is a way of writing, not a form to fill, and nothing checks it. The beat's `visual_intent` and
`sound_direction` are then written from it, and a beat that wants a shot that moves says so there, with what has to be
seen happening.

**How the film opens is written with its pictures** (04, "How the film opens"). What the viewer sees in the first
seconds is the director's decision: shots that move, a held picture, a drawing that builds, or a mix, chosen from how
the niche's best videos open and from what this hook needs. So the opening is written as shots from its first draft:
the words each shot is cut on and what the viewer sees under them (for a shot that moves: a take is about five
seconds, or eight to ten in a drawn look, some twelve to twenty words, and what the viewer watches happen). What is
shown is the hook's own picture, never a mood ahead of the film: if the first line asks where a thing came from, the
thing is on screen in the first second; if it asks the viewer to try something, the doing is. Each opening written
for the contest says its
shots this way in its `picture`, so the readers judge the first seconds the viewer will really get. Then the same
question is carried through the whole outline, scene by scene and in both directions (04, "Weigh it at every scene"):
which scenes the viewer should watch happen, and which are stronger held. Every composition is open (04): no
instrument is the foundation, and none is a treat kept for one moment.

**Who and what the viewer is following.** A film often sags where it has stopped following anything: the
person, the object or the question that carried the opening goes missing for minutes while facts are delivered. Name
the film's two to four **through-lines** in the blueprint (`through_lines`: each a short name and the words or names
the narration uses for it, for example `{"name": "the engineer", "said_as": ["Melnikov", "the engineer", "he"]}`; a
person, a place, an object, a measure, the action being learned, the question itself). The run sheet then shows, beat by beat, where each is
spoken of and how long each goes unmentioned. A long absence is a fact, never a fault: sometimes the film leaves its
person on purpose. Ask of each one whether the viewer would wonder where they went.

**The film on one page.** `run-sheet --run "RUN" --video NN` (its places to look also come with `plan-check`) lays the
film out beat by beat on its clock: the words, names and numbers the ear has to catch, what the viewer is waiting for
(`viewer_question`, optional on a beat: the question they carry through it), what the beat gives them (a key moment, a
researched value for the first time, or one they were already given) and, once they exist, its pictures and its sound.
Then the places to look, as facts: the longest stretches with no key moment and what the viewer is given in them, a
question carried a long way, the beats with most for the ear, where the picture stands longest, beats made only of
pictures already seen, key moments with no sound of their own. None is a verdict: a long quiet stretch can be the best
of the film. Read the page as a viewer who owes the film nothing, and ask of each place whether they would miss it.

**Boredom at its source.** When a passage loses attention, name why before changing anything: the viewer does not yet
care about it; it arrives before its relevance is established; the same idea comes again without developing; background
interrupts the experience the viewer came for; the strongest material is postponed; the treatment has become
predictable; facts arrive unrelated to the questions the viewer is carrying; it develops no understanding, feeling,
humour or anticipation; the subject is organised around its weaker material; or there is more than a listener can hold.
Then correct that cause: reorder, reframe, bring a discovery forward, replace weak exposition with stronger researched
material, connect it to what the viewer wants to know, merge the repetitions, cut what does not serve, explain it with a
better picture, or revise the treatment. More cuts, motion, music, speed or effects never substitute for content.
Find these passages at the desk first, reading the paper cut as it is heard (§5, "Heard once"); the listening relay (06) then confirms by ear before anything is paid for: where a listener's attention went, what came too much at once, where it would have left, each with the listener's own reason.

**Better before shorter.** A weak passage is first a question about what the viewer should get there: why this
matters to them, and what would make it land (a more revealing example, a person in a concrete situation, a
demonstration, the mechanism made visible in a drawing, a way into the evidence that makes it a discovery instead of
a report). Build that from the story bank, then decide; the result may be shorter, longer or a different order. A
stretch with no anticipation is not cured by a cliffhanger or a twist laid on top: find the real question,
consequence or reward the material holds there, or move on. The knife comes after the adding pass, and a script that
only shrinks from read to read is being patched, not repaired (06, "Repair before another read").

Let the treatment evolve with the story: more distance in one beat, more intimacy in the next, a lighter touch after a
heavy one. Consistency means one world, one narrator and one visual logic, not one intensity. Never schedule
humour, suspense or "a reset" at fixed intervals: place them where the material earns them.

**The vocal delivery of each beat is decided here, before anything is recorded** (the owner, 2026-12-06). A beat's
`narration_direction` says what the performance is: what the viewer should understand or discover here; the
narrator's attitude to it (amused, wary, moved, matter-of-fact); the rhythm of the talk (quick and conversational,
slow and plain, one long sentence then a short one); and how the voice sits with the picture and the sound (stepping
back while a map explains, carrying a moment the picture only hints at). Give the narrator a verb for the beat
(confide, warn, tease, marvel, deadpan, let go) and name the one word that carries it. Then say it in a form that can
be checked after recording, and say how it will be reached:

- `pace_relative` (`slower`, `same`, `faster`), `level_relative` (`quieter`, `same`, `fuller`) and `energy_relative`
  (`calmer`, `same`, `livelier`): how this beat differs from the film's own usual. Most beats are `same` on most of
  them; the ones that are not are where the story changes.
- `delivery_plan`, one sentence: what gets the voice there. The shape of the sentences (short lines for the quick
  beat, one long sentence that runs out of breath), the punctuation and the line breaks, a named cue on named lines
  (`[deadpan]` on the button, `[quietly]` for the confidence), a performed pause, or the voice left alone, with why.
  Writing and cues work together: the sentence gives the voice something to perform, and the cue says how. One test
  decides each cue (05): it is used where the line is better to hear with it than without it, and left out where the
  voice does it unprompted. What this narrator really does with a cue is read from its record (`voice-cues`), and a
  cue the beat leans on that was never tried on this narrator goes into the calibration.

Neither more expressive nor more restrained is better in itself, and no number of cues is right: decide what this
beat's delivery is for, and make it differ from the beats around it where the story changes (contrast holds a
listener; one careful tone throughout is wallpaper, and `plan-check` lists a map whose beats all ask for the same
thing). A calm, thoughtful beat can be the one people remember, when it is a choice. What the right delivery is
depends on the film: a how-to wants an even, clear voice that slows for the step that goes wrong; a survival story
wants closeness and held breath; a history can be told dry; a science film wants wonder that does not gush; a what-if
wants a straight face. Decide it for this one, starting from how this niche's best narrators talk (§5; the profile's "Narrator personality"), not from a
documentary read.

The narrator is chosen for the treatment, per video (05, `voice-pick`): the voice that can be this narrator for this
whole film, never one assumed for the subject or the niche. Its stability is chosen for the narrator too (steadier, or
freer in range), never to move the pace.

## 5. Narration people enjoy listening to

These are working habits for making a script good, not checks on it, and a writer may break any of them for a
reason.

**The storytelling language is free** (the owner, 2026-12-07). These films are made to be enjoyed on YouTube, not
to read like a paper, a lesson or a documentary by default, and the narrator is a gifted human creator who knows how
to entertain and explain, never a researcher presenting findings. Whatever makes this subject most fascinating and
clear is open (humour, personality, a scenario to live through, an imaginative analogy, a demonstration, play,
tension, surprise, feeling, an odd point of view) and none of it is required: no formula, no count of hooks, twists
or jokes, no mood forced where it does not belong. The research is the ground under the invention and stays in the
workflow; the spoken words carry no jargon or disclaimers the viewer does not need, and how they tell what the
research found (how sure they sound, whether they name a source, whether a legend is told as the story) is this
niche's way, from its creative profile (02; the owner, 2026-12-10).

**The research is what the script stands on, not what it reads out** (the owner, 2026-12-08). A script is made of
four kinds of sentence: what the research found; an explanation or a reading of it; the writer's own voice
(commentary, wit, an analogy, a thought experiment, a question, a tip, a callback, a connection the viewer will
enjoy); and what is plainly imagined or illustrative. The last three are yours to write, and the first is told the
way this niche tells what it knows (its creative profile, 02; the owner, 2026-12-10). A stretch that reads like a summary of research is rewritten as something that
happens, is shown or is found out. These are things to reach for when a moment asks for one, never ingredients, and
doing less is sometimes the better call. Judging the whole is the director's job alone: when the story already has
enough, when the writing needs more of a person in it, when an explanation should become something shown, when the
ending needs a better payoff. Nobody is asked to point these out.

**Where the video starts from.** The register of this niche's best creators (the profile's first section, 02) is
the starting point for the opening, the voice and the silences: how fast they reward the click, how they talk, how
they keep moving. A slow cinematic opening, a theatrical read, long dramatic pauses, a dry reading or documentary
exposition is a choice made for a reason this video gives, never where it starts; none of them is forbidden.

- **Talk the first draft.** Before a line is written as narration, tell the film to one person who is no specialist,
  in your head, start to finish, as you would across a table ("you know the pigeons outside? Look at them properly
  once. No two the same."). What comes out has the order a listener needs (the thing first, its name after), the
  sentence a breath allows, and the reactions a person has ("which is odd, because..."). Write that down, then
  tighten it. A draft written as an article and made conversational afterwards keeps the article's order, and the
  order is the problem.
- **The concrete case before the rule.** One bird before "feral populations", one pot before "residue analysis", one
  failed loaf before "gluten development". The rule lands when the viewer has already seen it happen once.
- **One new thing at a time: anchored, then named.** Say what it is like or what it does ("a sieve for curds"),
  then give its name if the film will need it again. A name appears only if it returns: a person met once is "a
  geneticist in Utah", not a name to hold. A number arrives as a comparison or a picture, once, in its most
  meaningful form (a number the viewer must act on, a count, a dose, a temperature, is the exception: it is said
  where they act and again at the end).
- **Make the hard part the clearest part.** Find the passage a tired listener will lose (the mechanism, the
  inference, the sum) and spend the most craft there: the best analogy (know where it stops
  being true, and say so if the viewer might lean on that part), one step to a sentence, the clearest
  picture, the slowest pace. The hard part is usually also the part worth the film.
- **Humour is found, not added.** Go through the story bank for what is true and absurd: what somebody solemnly
  wrote down, the official name of a silly thing, the distance between the effort and the result, the animal that
  ignores the theory. Say it plainly and let it be funny; let the picture carry a joke while the voice stays level;
  bring one back later, changed. Wit that comes from the material lasts the length of the film; wit that comes from
  the opening's energy is gone by minute three.
- **After the draft, add before anyone judges.** The pass that only adds (00 §4) is where a correct script becomes
  a good one: the stranger true detail from the story bank, the sharper verb, the callback, the anchor for the new
  term, the line the picture can now carry instead. A script doctor can do it through one lens or two
  (`templates/script-doctor-brief.md`): *delight* (what would make a listener smile, lean in or repeat this) and
  *clarity* (every new name, term and number in the draft: is it needed, is it anchored, does it return; the hard
  passage rewritten the clearest way they can). Either lens also reads each beat's delivery plan against its lines and says how the lines would get what the beat asks of the voice (a sentence reshaped, a full stop moved, a cue added or dropped, a pause placed or taken away). They return material to use, never a list of faults.
- **Write for the ear.** Spoken rhythm, contractions where the narrator would use them, concrete nouns and verbs. Vary
  sentence length because the thought changes, not to a pattern. One idea per sentence when the idea is hard.
- **Heard once.** A viewer hears each line once, at the narrator's pace, and keeps only what sticks; the page keeps everything, so a draft that reads clearly can still lose its viewer (the owner, 2026-12-10: "we should aim for a easily followable and decent story in the prior steps way before the content arrived for the relay reviewers"). Write each stretch holding only what the stretches before it leave in a viewer's head. A line that points back (he, the prince, the deal, that gate, a number said earlier) finds its thing only there: after a gap, or among other names, it says it again in full, the name with who they are; a bare hint is not enough. The year is said when the story moves in time, never left to the screen, and dates close together that sound alike are told apart by what happened. A payoff needs its setup still held: when the setup was long ago, plant it again just before. A number needs something the viewer can weigh it against. When many new things arrive in one breath, keep the one that matters and stage or cut the rest. The words on screen say what the voice says. The cost to people is said where it happens, and a person the story follows does not just vanish. The measure is this niche's own pace and where its videos lose their viewer (its creative profile, sections 7 and 13), never a count. These are how memory works, not rules to tick, and the listening relay judges by the same (06): the small touches are made at the desk, so the listeners confirm a story already clear.
- **Give the narrator a point of view and a relationship.** Curious, amused, moved, sceptical, fond: sincerely, where
  the material earns it. A narrator who reacts to what they are telling ("which is a strange thing to do in a
  blizzard") sounds like a person; one who only reports sounds like a reader.
- **The voice performs, and the script plans it.** ElevenLabs v4's delivery and pause cues are an instrument the
  narration plays (05): a line that settles, a beat before a reveal, restrained humour, a hushed passage, a dry
  aside. One test decides each: the line is better to hear with the cue than without it. Never a quota in either
  direction, never decoration, and never a cover for a sentence that is unclear: rewrite that.
- **Context just in time.** Give the viewer what they need for the next moment, when they need it. A recap before the
  story begins is usually the first exit. If the title promises an experience, start the experience.
- **Facts become experience.** Tie a number to a body, a decision, a comparison or a picture. Say each number once,
  in its most meaningful form (except the number the viewer acts on, above). When three numbers pile up, keep the one that matters and put the rest on a drawn
  overlay (04).
- **Warmth and wit have their limits and no quota.** Never at the expense of victims, never in grief. How much is the
  treatment's call. A subject with no room for jokes still has room for warmth.
- **Watch for tics.** A device used once is style; used eight times, the listener hears the template. `plan-check`'s
  `writing_signals` lists repeated phrases, sentence shapes used again and again, runs of fragments, very long
  sentences, number-dense lines and words echoing in neighbouring lines. A refrain can be deliberate; know which yours
  are.
- **No theatre.** No manufactured stakes, constant drama or rhetorical questions that aren't real questions. Quiet
  is allowed. Sincerity beats intensity. What a listener hears as a reading, not a storyteller: facts recited in an
  encyclopaedia's order, every sentence performed like a trailer, forced excitement, one intensity for twenty minutes,
  a dramatic pause after every reveal, questions in a row, the same sentence shape again, emphasis on details that
  don't matter, an artificial cliffhanger at every turn. `writing_signals` counts some of it (questions in a row,
  exclamations, words in capitals, how often the text directs the voice); the cold read hears the rest.
- **End when it's over.** Answer the promise, then stop soon. A long tail of statistics after the emotional payoff
  empties the room. The same goes for the last silence: it lasts as long as the final picture and the sound need to
  resolve, not a fixed number of seconds of nothing.
- **A pause is placed on purpose, and the voice makes it first.** Decide what it is for, where exactly it falls, and
  who makes it, in this order (03, 05): the sentence and its punctuation (a full stop, a new line: the narrator's own
  breath, measured for this voice); then a pause the narrator performs (a cue, an ellipsis, a dash), where the moment
  wants more and it should sound like their own; then an edit hold, for silence the voice does not give. A pause made
  in the performance sounds like the narrator; one inserted afterwards sounds like the edit, and a film whose every
  pause is inserted has a narrator who never breathes. Never more pauses, longer ones or a slower read for their
  own sake.
- **Silence is a tool, not an ingredient.** The narrator's own rhythm comes first: the breath and the short gap after
  each line already give most moments their time. Hold a silence only where the viewer needs time the voice does not
  give, and judge it in its scene, not by its sentence:
  - *the story*: does the viewer need a moment to take in a revelation, anticipate what comes, feel a consequence,
    follow a turn, or do what they were just asked to do? A line that sounds important is not, by itself, a reason.
  - *the picture*: what is on screen while it lasts, and does it keep giving (a reveal still building, a map line being
    drawn, a face, a resolved final composition)? A still frame can carry a pause; pointless motion added to disguise
    one cannot. The picture can also go on revealing under the next line, which often serves better than stopping.
  - *the sound*: the voice stopping does not have to stop everything; a bed that goes on, drops out, or gives way to one
    story-world sound (wind over an empty field) is a choice. Music or effects never cover dead air.
  - *the rhythm around it*: does it make the line before land and the next one more wanted, or does it delay
    information, break momentum, slow a deadpan joke into waiting for a laugh, or stall the opening hook?
  The same length can be right in one scene and dead air in another. No quota, no escalation, no length per kind of
  moment, never runtime. The voice's usual gaps are the baseline to judge from, not a ceiling. A reference's silences
  are evidence to read in their scenes (what the viewer was processing, what the picture and the sound did), never
  lengths to copy. A length written in the script is a proposal: it is decided
  on the recorded voice (its real gap there, a listening preview) and again with the picture (05, `holds`,
  `hold-decide`).
- **The way into a silence and out of it is part of the performance.** A silence reads as meant when the voice lands
  the line before it (it falls and settles, often into a soft or creaky end) and starts the next one fresh (a reset,
  a breath that leads in). After a line left hanging, a long silence sounds like the voice stopped or is waiting for a
  laugh. Choose what the moment needs, not a treatment: a deadpan joke usually wants the line said flat and a short,
  clean stop, never a softened tail; a hard reveal can cut straight to silence; a reflective beat can let the music
  hold the room while the voice rests; an ending can let the last image and the bed resolve together. Most transitions
  need nothing at all beyond the right length. When the voice does not land a line the silence needs landed: in parts
  not yet recorded, write the ending to land (a full stop, a short last clause, and a cue where the landing is better
  to hear with it); in recorded parts, a shorter silence, the picture or the bed usually serves before any paid
  re-recording. The
  edit never fades a syllable, a release or a breath, and never adds sound to hide an empty moment (05).
- **Delivery comes from the writing and its cues.** In TTS the voice and its settings set the character; the text
  sets the performance: punctuation, sentence length, line breaks, a question, direct address, and a delivery or
  pause cue wherever it gets a moment directly (chosen from the whole of 05's catalogue, where no tag is excluded;
  its scope stated, 05). Plan each important moment
  as a performance: how the line lands, the silence and what it holds, how the next line starts again. After the
  first real parts, `narration-measure` writes `delivery.json`: pitch range and movement, loudness contrast and rate
  per beat, next to what each beat asked for and to the references' numbers, and lists where the two part
  (`delivery_signals`: a beat asked quieter, fuller, calmer or livelier that did not move; one register throughout;
  a cue that changed nothing; 05, "Did it sound as asked"). Each is a place to listen, never a verdict. A beat asked
  to lift that measures flat gets rewritten in the parts not yet recorded: shorter sentences, a turn of phrase, a
  question, a cue this voice is known to answer. The audio is never edited to fake it. A figure can show that the
  voice moved; only a person's ears can say that it sounds right, and the report keeps the two apart.

## 6. Picture and narration as one

- **The picture carries what the words don't:** place, scale, consequence, a face's reaction, the thing just out of
  frame. Echo the words only when they need anchoring.
- **Rhythm is a choice.** Hold a picture while it keeps giving; cut when it has given what it had. Read the references'
  shot lengths and moving share, then choose this film's rhythm for this story, beat by beat.
- **Repetition:** a returning image is a callback when intended and wallpaper when not. `shot-check` lists prompts
  that are nearly the same and long runs of one composition, and counts what the plan really shows (04): how many
  pictures, how often and for how long one is seen again, the picture shown most, the longest a picture stands. The
  export's watch sheet shows the same picture coming back.
- **Clarity and wonder, each where it serves.** An explanation wants the clearest picture (one clear image with a
  drawn annotation often teaches more than a spectacular one). A moment of scale, arrival or awe wants a picture
  worth stopping for. A beautiful picture that adds nothing to the moment is decoration, and a plain one at a moment
  that deserved wonder is a reward withheld.
- **Every shot says its job** (`new_thing` in the shot plan): what the viewer learns or feels from the picture that
  the narration didn't give them.
- **Seen, or seen happening.** Some things are understood by looking at them and some only by watching them happen:
  how the knot is tied, what the flood does to the field, the moment the light changes. Where the meaning is in the
  change, a shot that moves gives what no still and no sentence can, and the narration there can say less. Where the
  meaning is in the thing, the relation or the face, motion adds nothing and a held picture lets the words work (04).
  When a picture moves, the eye goes to it: do not put the line the film stands on over the most active second.
- **Show the relationship.** When the words state a cause, a comparison, a route or a plan, the picture shows how the
  parts connect, revealed in the order the viewer needs it (04). Plan the drawing with the beat, not after the edit.
- **Drawn, not painted to look drawn.** A real drawing is built in front of the viewer by the drawing tool: a line
  that travels, bars that rise to one scale, a count that runs, a mechanism taken apart, a map whose route is traced
  as the words follow it. It is one of the film's instruments with the same standing as a still and a take, and the
  right one wherever the idea is a relation, an order, a quantity, a route, a mechanism or a change that words leave
  abstract. A generated picture of a chart is not a drawing: the image model paints arrows, bars and labels loosely
  or wrongly, and nothing in it can arrive on a word. Reach for a drawing as readily as for a still; leave it out
  where the picture or the sentence already carries the moment. No share is aimed at, in either direction.
- **What the treatment promised to draw is a promise.** The drawn explanations a locked treatment names are part of
  the direction the owner approved. A plan that drops them is a change of direction and goes through
  `direction-lock --revise` with its reason; it is never written off in a style note as something the edit may add
  later. `shot-check` stops a plan with none of the promised drawings, and `timeline-check` a drawing planned and
  never made.
- **Whatever the story rests on is shown accurately** (04, "Shown accurately"). A particular person, brand, product,
  logo, building, place, machine, map, interface, document or historical object the viewer knows is looked at on its
  own pages, written down, and shown the way that gets it right: painted by its real name from the researched words,
  its marks and lettering asked for exactly; from an accurate drawing made here (as the picture, laid over it, or
  steering the stills and the takes made from them); in the film's plain lettering; or by honest description where
  its exact look does not matter. Direct generation gets the first serious try wherever it has a fair chance, and
  which way stands is your judgement, thing by thing, from the pictures. Never a near miss kept because the model
  made it, never invented product detail, never a generic stand-in for the thing a scene is about, and a thing that
  returns is the same thing in every picture. Words and numbers that carry meaning read exactly as the research has
  them, a living being is properly formed in every style, and a living person is never shown doing something damaging that
  was not reported (a historical figure is free; the owner, 2026-12-10).
- **One thing to read at a time.** Captions, drawn labels and words inside the picture compete for the same eyes. Give
  a label the time and the size to be read, keep it out of the caption band, and let a dense moment be carried by
  the picture or the words, not both at once (timeline-check lists small, short or covered words).

## 7. Refine before spending, then once more at the end

1. **Your own pass.** Read the script aloud in your head with `writing_signals` beside you. Cut for length as a
   boredom pass: what a listener would drift through goes first; the vivid detail stays.
2. **The opening contest (§4), then the cold read.** `review-packet --kind script`, then one fresh agent with only that file, then `review-record`.
   Answer every finding: `revised` (with the lines), `kept` (minor only, with why) or `disputed` (with why). Then
   reconcile each key moment in the answers file (`reconcile`, 06): what it was planned to mean beside what the reader
   took from it, `same`, `different_but_valid` or `gap`; a gap counts as a major finding. A major
   finding gets a fresh round-2 read of the revised script, by a new agent. After round 2 you decide, and the reasons
   stay on record for the release sheet. A problem both readers found that you do not cure is closed by a
   `decision` (06): the cures weighed, what each costs, and, when the strongest is blocked by the length, the recorded
   narration or the budget, the user's own answer.
3. **The narrator, then a representative calibration** (05). The user's listening choice for this treatment, the smallest paid recording that shows the whole performance the script asks for, then the first real parts: the pace (a forecast tested on them, never a target; a conflict with the length goes to the user), every line heard, and `delivery.json` for the performance.
4. **Prove the opening before the volume.** Once the first part of the narration is recorded and measured and the
   opening's pictures are made (its stills, its drawings, and its takes where it moves, each read on its motion
   sheet), render the first minute or so as an animatic (`director_kit.py animatic --run "RUN" --video NN --seconds
   75`: the real narration, the real pictures and takes cut on the measured lines, a bed when one is named; a small
   local file with its watch sheet, never a deliverable, never shown as the film). Read it as the first minute a
   stranger gets: is what opens the film the hook's own picture, does it give the eye something in the first
   second, does the picture that follows bring something new, does something new arrive when the
   words turn. A look, a rhythm or a kind of motion that fails here is changed for the cost of a few pictures, before
   eighty are built on it.
5. **The sound, measured; then the final watch review** (05, 06). `sound-review` after `timeline-check` shows what the sound of the cut does before an export is spent, and on the mastered file it writes the listening sheet for the user: the few passages only ears can judge. The final reviewer gets the export's watch sheets, the motion sheet of every shot that moves, the parts by time only, the held silences and where the sound plays; what each part is meant to do stays with you, to compare with its account when you answer. Its key moments are reconciled the same way. Fix, re-export, and measure the new file against the one the reader saw (`cut-diff`, 06): the read stands for it when every change is named and every correction is found in it; a broad change gets a read of its own. `release-check` confirms every gate for that exact file, and `--record` puts the release on record; `deliverable` names the file to hand over.

What the code enforces is the order, the versions and the answers. A passed `release-check` means the process was
followed. Whether the film is a pleasure to watch is the director's and the reviewers' judgement, and the user's.
