# 01 — Reference forensics: learn why the story works

## Intent

A reference folder may contain formats you recognise and ones you don't. Treat **every video as its own narrative system**—analyse it fully before imposing any category on it. Categories emerge from the evidence; they are not assigned from a predefined list. Study genuinely comparable cohorts once categories have been discovered. The objective is transferable knowledge about *audience experience*, not a copyable outline. A user-found viral video is a strong creative reference, not proof that a specific zoom or hook caused its views.

## Every reference is used

Every video in the references folder is prepared, measured and analysed, whatever the size of the folder (the owner's
instruction, 4 Dec 2026, replacing the earlier cap of about fifteen). There is no working-set selection after `scan`,
and the niches are the niches of the whole folder. The analysis work is shared out by reading work
(`analysis-plan`, "Splitting the analysis work"), so a large folder means more agents, never fewer references.
`reference-set --run "RUN" --keep ... --why "..." --user-words "..."` still exists, and is used only when the user
asks for a subset in their own words; nothing is set aside otherwise.

## Intake, audio and visual coverage

Use `static_core.py init`, `scan`, `prepare --dry-run`, then `prepare`. Never skip Whisper merely because speech is present in auto-captions; `prepare --skip-whisper` needs `--reason`, since a reference without its words loses its pace, its pauses and what is said where. Faster-Whisper with word timestamps, VAD, and original source audio creates `10-media/V###/transcript.json` plus `.txt` (when available). Repair/annotate uncertain names, numerals, quotes, jokes, irony, tonal delivery and sound-only context. Whisper is **an imperfect observation aid**, not an authority on dialogue. For silent clips, mark no audio; for a failed transcribe mark *unknown/unprocessed*, not “no speech.”

Visual pass: two sampled frames per second is broad semantic coverage (the run's analysis rate, `state.json` `analysis_fps`: 2 for a new run, each frame picked by and kept with its own source timestamp; a run keeps the rate it was analysed at, and one made before keeps its 5 fps nominal slots); read it as temporal sequence, not random isolated thumbnails. At 2 fps a shot shorter than about a second can merge with its neighbours and a flash is rarely seen: the av-profile lists `inspect_candidates` (flashes, cut series, transitions, short shots; every one of them, none dropped silently), and `inspect-window --ref V### --from mm:ss --to mm:ss` looks closer at one brief stretch (10 fps by default, or `--native` for every frame; a `--fps` at or below the run's analysis rate is refused, since it would show nothing the run's own frames do not; at most a few hundred frames, never a whole video). To understand a cut, reveal, text animation, camera move or split-second joke, seek into the original video and use full-native-FPS extraction for the specific reference (`prepare --ids V### --full-fps`) or a narrow decoded segment. `--full-fps` can create enormous files for long videos: plan space and inspect in digestible ranges. Important for 30/60 fps reference edits: measure actual frame-to-frame changes; a contact sheet is only a coarse map. Retain timestamps and original frame order. Never assert that examining a subset equals reviewing every native frame.

Extract, within the agent's analytical notes: edit boundaries, title-card transitions, types and durations of visual states (still / diagram / archival shot / photo collage / screen recording / artwork), timing of narration relative to image change, silence, sound cues, music intensity, on-screen language, and how graphics convey things the narrator intentionally leaves unsaid. Note how each reference uses real drawn and animated graphics (what is drawn, built or counted on screen, at which kind of moment, how long it stays) and how it shows real things (a product, a logo, a map, a document: the thing itself, a redrawing, a description). That is evidence of the form's range, never a ceiling or a share to match: a niche whose films draw little does not forbid the build that would make this film's hard idea plain (04, "Choosing the instrument"). When a visual is technically hard to interpret, mark it as unknown and re-open the relevant source segment.

## Splitting the analysis work

The references are analysed one by one, and the work is shared between analysis agents by how much there is to read,
never by what the videos seem to be about. After `av-profile` and the shot sheets of every reference,
`analysis-plan --run "RUN"` estimates each reference's reading work (its watch sheets, shot sheets, transcript words,
closer-look candidates and the files it needs written), splits the references so every agent has about the same work
(longest first, each to the least-loaded agent), and writes `20-analysis/agents/plan-r<n>.json` with one brief
(`r<n>-a<k>-brief.md`, filled from `reference/templates/analysis-agent-brief.md`) and one to-do file per agent. The
number of agents follows the workload (`config.json` -> `analysis_batching`: a per-agent budget and a maximum), or
`--agents N` when you have a reason (time, the machine); it is never chosen to match the kinds of video you expect.
Spawn one agent per batch, all at once, each given only its `spawn_prompt`.

A batch is a share of the reading, not a group, a cohort or a niche: its references sit together because of their
workload, and nothing later treats them as related. So never group references by title, channel, thumbnail or first
impression before they are analysed, never name a batch after a topic, and never ask an agent what its references have
in common. An agent that compares a reference with the others on its list ("the fastest of my group") compares it with
an arbitrary sample: the brief rules it out, and measured numbers stand in for such comparisons. A tentative label that
helps the work (a language, a reference the user named) is metadata to test, never an assignment. On `more`,
`analysis-plan` plans only the references without a finished analysis (card, notes and content review); `--all` or
`--ids` plans others again, and a plan whose agents are still at work is replaced only with `--replace-why`.

## Evidence discipline

For every analytical assertion, distinguish:

- `[O]` observed at a specific video timestamp (spoken line, visible object, scene cut, sound, or duration).
- `[I]` inferred editing/story mechanism (why *this could* sustain curiosity or comprehension).
- `[U]` unknown (real retention drop, comments, click-through rate, authors' intent, audience emotions, view counts not actually supplied).
- `[M]` independently supplied metadata (platform, publish date, views, CTR, average percentage viewed, other analytics) with source/time window and denominator. Don't present `[I]` as `[M]`. The references' own public figures (views, date, channel size, what the channel usually gets) are read in the browser once the niche is locked and kept in `20-analysis/audience/public-figures.json` (02, "Who wants it, and how we know"; 07): they say what was clicked and how widely a video was shown, never what was watched or enjoyed.

Where two videos differ in age, audience, topic, creator, upload era or format, don't infer performance by raw view count. YouTube Studio's retention charts and similar-length comparisons may be used when the user supplies them. Never fabricate analytics or conclude that a “hook worked” as a measured fact without valid evidence.

## Per-reference creative anatomy (whole-video, not keyword extraction)

Study the reference start to finish before segmenting. The creator's sequence can be modeled as a **viewer-experience timeline**, with 5–20 meaningful turns for a long video, not a requirement for a cliffhanger every 15 seconds. For each turn record time range, current viewer question, what is revealed or changed, emotional state and tension, whether the viewer can infer something themselves, visual/sonic mechanism, how this advances or delays an earned payoff, and whether a prior planted detail returns.

A detailed card in `20-analysis/cards/V###.json` should include these additional fields beyond the mandatory schema:

```json
{
  "reference_id": "V001",
  "niches": ["military history", "decision-making"],
  "story_form": "historical narrative",
  "language": "en",
  "visual_medium": "illustrated stills with maps",
  "platform": "YouTube",
  "length_family": "longform-10-to-18-min",
  "title_promise": "Question or expectation set by the title",
  "viewer_reward": "[I] What the viewer comes for and leaves with",
  "editorial_summary": "What the video is really about beyond its nouns",
  "hook": {"start_s": 0, "end_s": 35, "promise": "...", "evidence": "[O] ..."},
  "viewer_experience": [
    {"start_s": 0, "end_s": 55, "question": "...", "new_value": "...",
     "emotional_turn": "...", "visual_function": "...", "breathing_room": "...",
     "evidence": "[O] V001 00:14–00:32; [I] ..."}
  ],
  "moments_that_matter": [
    {"at": "04:10-04:40", "observed": "the cost of the plan is named before the plan is shown",
     "interpretation": "[I] the viewer weighs the plan knowing what it risks, so the turn lands"}
  ],
  "narrator_character": "Conversational/inquisitive/grounded, with examples",
  "narration_delivery": {"from_words": "[I] dry asides, direct address, short punchlines after long setups",
                         "measured": "[O] av-profile: pitch range ~12 st per window, rate 190-245 wpm, a music bed under the voice"},
  "audiovisual_moments": [
    {"start_s": 240, "end_s": 300, "narration": "confides; slows down",
     "picture": "holds one face for 14 s while the words move on", "edit_and_sound": "music drops out",
     "viewer_effect": "[I] the quiet makes the next cut land", "evidence": "[O] sheet-005, 04:00-05:00"}
  ],
  "delight": [{"what": "the specific, slightly absurd true detail before each turn", "evidence": "[O] 03:12, 07:40",
               "confidence": "[I] medium: seen twice, no retention data"}],
  "information_density": "Measured and interpreted within its format",
  "creative_strengths": ["..."],
  "weaknesses_or_tradeoffs": ["..."],
  "transferable_devices": [
    {"from_time_s": 185, "category": "explanation", "observed_technique": "...", "audience_function": "...",
     "possible_adaptation": "...", "constraint": "do not copy the original wording or unique scene"}
  ],
  "structure_map": [
    {"start_s": 0, "end_s": 38, "section": "cold open", "job": "the stakes and the question, before any context",
     "share": 0.05}
  ],
  "opening_anatomy": {"first_sentence_does": "...", "promise_confirmed_at_s": 6, "first_reward_at_s": 14,
                      "first_reward": "...", "orientation_by_s": 30, "context_withheld_until_s": 95,
                      "what_keeps_them_past_30s": "[I] ..."},
  "plants_and_payoffs": [
    {"planted_at_s": 22, "what": "an unexplained object / a question / a promise", "paid_at_s": 610,
     "how_paid": "...", "kind": "question|object|line|picture|character|callback"}
  ],
  "writing_craft": {
    "sentence_rhythm": "[O] e.g. long set-up then a two-word line at 01:12, 04:40",
    "numbers_made_concrete": [{"at": "03:10", "how": "a figure set against something a person can picture"}],
    "analogies_and_anchors": [{"at": "02:00", "anchor": "what the new idea is tied to", "for": "which idea"}],
    "humour": [{"at": "05:22", "mechanism": "deadpan understatement after a big fact"}],
    "joints": "[O] how beats hand over: 'but', 'so', a question, a hard cut, a title card",
    "direct_address": "[O] who the narrator speaks to and how often",
    "signposting": "[O] how the viewer is told where they are",
    "words_located_not_quoted": true
  },
  "explanation_craft": [
    {"at": "06:10-06:55", "idea": "the hardest idea in the video", "taught_by": "the order, the anchor, the picture",
     "load": "[I] one new thing at a time, or several at once"}
  ],
  "visual_inventory": {
    "instruments": {"held_still": 0.0, "camera_move_on_still": 0.0, "drawn_build": 0.0, "animation": 0.0,
                    "footage": 0.0, "text_card": 0.0, "basis": "[O] shot sheets and av-profile, shares of runtime"},
    "picture_does_beyond_words": [{"at": "07:40", "what": "a scale, a relation or a consequence the words leave out"}],
    "picture_only_repeats_words": [{"at": "09:12", "what": "..."}],
    "on_screen_text": "[O] how much, how big, how long, what it carries",
    "recurring_characters_and_places": "[O] who returns and how they stay recognisable",
    "real_things_shown": [{"thing": "a logo, a map, a document, a real person", "how": "itself, redrawn, described, avoided"}],
    "colour_and_composition": "[O] palette, what colour means, framing for a small screen"
  },
  "sound_map": {
    "bed": "[O] measured level in the gaps; where a bed is present or absent",
    "music_measured": "[O] sound-profile: music N LU under the voice, within 30 dB of it for N of the runtime, N s with no words; mastered at N LUFS, true peak N dBTP",
    "music_moves": [{"at": "04:15", "what": "enters, drops out, swells, stops", "story_is_doing": "..."}],
    "effects_and_silence": [{"at": "00:33", "what": "a sound effect or a held silence", "for": "..."}],
    "heard_vs_inferred": "[U] no agent hears: say which of this is measured and which inferred from the sheets"
  },
  "ending_anatomy": {"last_payoff_at_s": 0, "end_s": 0, "how_it_lands": "...", "last_line_does": "...",
                     "call_to_action": "none | where and what", "loops_to_opening": false},
  "title_thumbnail_anatomy": {"title_words": 0, "title_device": "question, paradox, number, ranking, POV...",
                              "thumbnail_text": "...", "thumbnail_subject": "...", "reads_at_phone_size": "[I] ...",
                              "promise_kept": "[O]/[I] where the video pays it, or where it does not"},
  "research_and_accuracy": {"evidence_used": "studies named, figures, quotes, maps, popular accounts, legends, none",
                            "hedging": "[O] how sure it sounds: whether it names its sources, whether legends are told as the story",
                            "errors_found": [{"at": "10:00", "what": "on-screen figure disagrees with the narration"}]},
  "bar_to_beat": [
    {"where": "08:30-10:10", "what_a_better_video_would_do": "[I] what would make this stretch wonderful, not only what is wrong with it"}
  ],
  "metrics": {"supplied": false},
  "unknowns": ["Actual audience retention has not been provided"]
}
```

Each dimension has its own field, filled from this video's own evidence: `niches` is what the video is about (its
subject matter, never its format, look or tone), `story_form` how it tells it, `viewer_reward` what the viewer comes
for and leaves with, `visual_medium` its look, `narrator_character` and `narration_delivery` its voice, `length_family`
its measured runtime. A video can share a subject with one reference and a format with another; keeping the fields
apart is what lets the niches be discovered afterwards rather than assumed now. The analysing agent leaves `cohort_id`
out: comparable cohorts are decided with every reference in view ("Discovering the niches").

**The card is the craft record every later agent works from** (the owner, 2026-12-09). The niche map, the synthesis,
the creative profiles, the scouts, the treatment writers and the director's own study of the works that set the bar all
read it instead of the video, so it holds how the video is made, not only what it says. The craft fields
(`structure_map`, `opening_anatomy`, `plants_and_payoffs`, `writing_craft`, `explanation_craft`, `visual_inventory`,
`sound_map`, `ending_anatomy`, `title_thumbnail_anatomy`, `research_and_accuracy`, `bar_to_beat`) each answer one
question a later desk will ask: where do the minutes go, how does it earn the first half-minute, what does it plant and
pay, how are its sentences, numbers, analogies and jokes built, how does it teach its hardest idea, what does the
picture do that the words do not, what does the sound do when the story turns, how does it end, what do the title and
thumbnail promise and is it kept, how sure is it of its facts, and what would a better video do at its weakest and its
best stretches. Each entry is timed and labelled `[O]`, `[I]` or `[U]`, and fills only with what this video really has:
a video with no humour has no humour entries, a video made wholly of stills says so. No field has a number of entries
to reach. `transferable_devices` covers the whole craft, each device with its `category` (`opening`, `carrying`,
`explanation`, `emotion`, `humour`, `picture`, `sound`, `pacing`, `ending`, `promise`), so a later agent can find every
technique of one kind across the folder. The notes keep the long readings (the first minute sentence by sentence, the
chain of questions); the card keeps what a later agent will look up. A card written before these fields existed stays
usable; it is enriched only when the director decides a later step needs it.

**Watch the reference as a film: `av-profile --run "RUN" --refs V###,...`** (10 §1). It measures the narration (speaking rate per window and how it varies, pitch range and word-to-word movement, loudness contrast, the level under the voice in its gaps) and the picture (cuts, shot lengths, moving and still time, brightness and saturation, the same picture coming back), side by side in 15-second windows with the words spoken (a pause belongs to the window it starts in, so one that crosses a window's edge is still counted), and writes one **watch sheet** per minute to `20-analysis/av/V###/`: a frame every 5 seconds with its words underneath. Open the sheets in order: they are the closest thing to watching that an agent has, and they show what the viewer sees *while* each sentence is heard. The same functions measure this run's narration and export later, so the numbers compare directly; they are measurements, never verdicts. `pace-profile` remains the quick view of pace and pauses alone.

**Hear what the mix is made of: `sound-profile --run "RUN" --refs all`** (the owner, 2026-12-09), after `av-profile`. Demucs (torchaudio's Hybrid Demucs on the GPU, `stems_worker.py`) splits each reference's sound into the voice and the instruments (drums, bass, other), lined up with Whisper's words, and `20-analysis/sound/V###.json` holds: the **mastering of the whole video** (EBU R128 loudness, loudness range and true peak read on the source file by the studio's own meter, the one `master-sound` uses, never through the stems; the 3 s loudness over time and its opening minute beside the rest; dynamics, samples near full scale, tonal balance, stereo width); the **narration's own mastering** (its loudness, how evenly it is held, its tonal balance, the floor in its pauses, its level across the film); the **music** (its level in LU under the voice, how much of the runtime it sits within 20, 30 and 40 dB of the voice, the stretches where it plays with no words, where it moves and what is said there, which pauses are silent, carry music or carry other sound); and `cross_checks`, the same quantities read without the stems (the source meter, the level in the pauses from the mix alone, av-profile's) beside the stems' reading, so a separation that went wrong shows as a disagreement. Every file carries its `limits`, checked against the truth on 2026-12-09 (a real narration and real music mixed at known levels, and a finished film of this pipeline rebuilt from its own files): the music's loudness in LU under the voice read 1 to 2 LU further under than it plays (six pieces of the finished film: 0.9 to 2.3), and 1 to 1.5 too loud at 30 under; the whole video's loudness and the voice's loudness, range, tone and evenness within 0.1; silent pauses and pauses with music counted as they are; the readings by 50 ms frames within about 3 dB, the moves undercounted (12 where about 20) and a ladder share right at the music's own level off by up to 0.15, and no lower than 30 to 40 dB under the voice under talk, where the voice leaks into the music; the model's own faint sound in quiet stretches is capped away (a stem is never read louder than the whole mix there); sung voices land with the narrator, effects land with the instruments. They are measurements, never verdicts: what these audiences are used to hearing, read beside the watch sheets.

For `narrator_character` and `narration_delivery`, combine what the words show (diction, humour, asides, direct address, sentence music) with what was measured, and label which is which. Note where the narrator's longest silences fall and what the story is doing there. For `audiovisual_moments`, record the moments where narration, picture, edit and sound work together (or against each other), with what you infer it does for the viewer. Include **what really moves**: where the reference shows footage, animation or a build instead of a held picture, what the movement is (a process unfolding, a person doing something, a place seen in time, a camera over a still) and what it gives the viewer there that a still would not, and equally where it holds still on purpose (10 §1, "Read what moves"). A reference made wholly of stills, or wholly of animation, is recorded as that. For `delight`, what makes this video *enjoyable*, with its evidence and how sure you are. The command also expects a *human-readable* `20-analysis/V###-notes.md` summarizing the reference's 3–6 most useful mechanisms with timestamps and a critique of where it loses the viewer. If a creator succeeds despite apparent repetition or a sparse edit, record that: the voice, concrete tension, or source topic may be doing the work. Do not mistake high shot frequency for high value.

## Content review (every reference, before it lends anything)

Every reference gets a content review from the agent who watched it, written as `content-review --ref V### --file review.json` (fields in 07). It covers every picture: open every watch sheet and every **shot sheet** (`content-review --ref V### --shot-sheets`: one frame of every shot, 36 to a sheet), because a watch sheet's frame every 5 seconds can step over a shot of a second or two; the review is refused until the shot sheets exist. Start from `content-review --ref V### --signals`: the stretches whose words touch 02's subjects and the picture stretches the samples cannot settle. They are places to look, not verdicts: a word can be plain fact, and a picture can be graphic with nothing said. Judge the use in context, never a keyword.

Two things are recorded, and kept apart:

- **Content safety** (`kind: safety`): graphic injury or gore, distressing imagery, self-harm, dangerous instructions, sexual violence or exploitation, anything sexual involving minors, hate or violent extremism, nudity. Each has a severity and an action: `exclude` (nothing from it is used), `restrict_visuals` (the subject may be told, nothing graphic shown or described) or `keep` (looked at and fine in context, with why). A battle told with casualty counts, maps and the soldiers' choices is not a safety segment at all; a lingering wound close-up is.
- **The user's creative exclusions** (`kind: religion_superstition` or `holiday`): a ritual, a devotional theme, an omen, a curse, a holiday celebration or holiday framing used as a story device. Not harmful and never recorded as safety; simply never used here. `exclude`, or `keep` for a plain unavoidable fact never dramatised (02). A deity named, quoted or shown is never borrowed, not even as a plain fact (02, "No deities, ever"): what the moment does may still be borrowed without it.

**Take out as little as keeps our videos within 02, and no less.** Exclude only when nothing of the moment can be borrowed without the excluded thing itself: the moment *is* the graphic image, the cruelty, the device. When the story beat can be told within 02 (a triage under fire with nobody described as if dead, a battle without its wounds), restrict what is shown and how it is described, and keep the beat. Severity is proportionate: what is low is restricted or kept, never excluded. The presence of a child, a young soldier, a wounded or motionless person, or an object or shape that resembles something harmful is not by itself a reason to exclude: judge what is shown, what is said, what is meant and how graphically. A child in an ordinary scene is not a safety segment at all (our own pictures show adults anyway, 02); `sexual_content_minors` is only for sexual content involving a minor, and is always excluded. Every action says why: an exclusion says why restricting is not enough, or why it is a story device rather than a plain fact. Severity, for safety: **low** is mild, brief or ambiguous (a shape that only resembles something harmful, a hard fact said once); **medium** is clearly there but not dwelt on; **high** is graphic, lingering or explicit.

**Evidence, not cues.** A colour (a red patch), a single word or an ambiguous shape is a reason to look closer, never a classification. A finding rests on what the frames show, what is said and what the moment does in the story, and its evidence cites the times you saw and heard it. When these don't settle it, mark it `unsure`, take a closer look (required for every unsure segment, whatever you decide) and decide on what is there; a judgement call stays marked unsure in the record. A creative exclusion counts however it is carried: said outright, paraphrased, implied, or only in the picture; a religious, superstitious or holiday word used as an idiom or a passing fact is not a device. A religious symbol used as a label (a faction, a building, a date) is plain context; the same symbol made into the spectacle of a beat, or a ritual staged as the example, is the device. Excluding a device never stops the plain fact from being stated (02): name the device in `avoid`, not the fact. Someone shown as if dead, with no injury, is `distressing`; a child in danger or distress is a safety segment at its real severity, while a child in an ordinary scene is not a segment.

For each segment: its timestamps, what it is (neutrally, no graphic detail), its role in the story, the evidence, how sure you are, and the action. An excluded segment also names what depends on it (`depends`: a setup, a payoff, a line that only makes sense with it), each with why; the range follows the story, never a fixed number of seconds. It names what must not come back (`avoid`): the device itself, so that no rewrite smuggles it back in other words. A restricted segment may name what must never be shown the same way (`avoid`): its subject can still be told. What you looked at and cleared goes in `not_segments` (time, what, why): the record that it was considered, not missed.

**A second, blind review** (a doubt about the first, a changed rule): first `content-review --ref V### --archive`, which moves the current review, its drafts and its closer looks to `20-analysis/content-archive/V###-r<n>/`; the frames, transcript, watch sheets, shot sheets and measurements stay. The new reviewer's brief names only that source evidence and never the archive; no tool shows an earlier reviewer's conclusions (`--signals` lists only the closer looks taken since), so the new review takes its own looks. The archived review stays for comparison. What sits next to it stays usable, and so does a useful element inside the same picture or moment (an exchange, a gesture, the pacing): the direction may cite it with `borrows_only`, naming exactly what it takes (10). Say whether the reference's story still holds without it (`story_without_exclusions`: coherent, bridged, or too_dependent with why), and what stays useful (pacing, hooks, structure, composition, editing rhythm, reactions).

Sparse samples can miss a brief image. Where risk or doubt justifies it, look closer (`inspect-window`) before deciding; a segment you are unsure of and still want to use needs that closer look on record. After looking at disturbing material, remove the window's frames (`inspect-window ... --remove`): the record stays, no extra copy does.

## Discovering the niches

Niches are discovered from the finished analyses, never assigned before them. When every reference has its card,
notes and content review:

1. `niche-evidence --run "RUN"` writes `20-analysis/niche-evidence.md` (and `.json`): every reference in reference
   order, each dimension on its own line (subject, format, viewer reward, visual style with its measured cut rate and
   motion, narration with its measured pace, pitch range and pauses, runtime and pace, content), from its own card,
   measurements and content review. No analysis batch, cohort label or earlier grouping is shown. Read it whole, and
   open the cards (`moments_that_matter`, `delight`, `transferable_devices`) wherever a reference's place is unclear.
2. Write `20-analysis/niche-map.json` (07): the niches the evidence holds.
   - **A niche is what an audience comes for**, usually a subject: what the videos are about and the value a viewer
     expects from it. It has a `name`, its `identity` (what it is about), its `boundary` (where a subject would stop
     being of it), its `viewer_reward`, and timed `evidence` from its members for what makes it engaging.
   - **Members** are `core` (the niche is what the video is about) or `overlap` (it belongs here and to another niche
     too); each says `why`, from its own card. A reference may sit in two niches.
   - **Formats stay inside their niche.** `formats` says how the members tell their subject; one niche can hold a
     short tutorial and a long documentary on the same craft. A format, a look or a voice that several niches
     share is recorded in `shared_across_niches`, never made a niche by itself; when a format is itself what brings an
     audience back, say so in that niche's `identity`.
   - **Comparable cohorts** (`comparable_cohorts`) are members whose lengths compare (the same kind of telling, one
     long-form runtime family), each with `why_comparable`. A Standard length is taken from one of them (03). A niche
     may have none; its length is then the user's own.
   - **Outliers** share no audience with the others; they still teach craft (10 §1, `borrowed`).
   - There is no expected number of niches. Two references can make a niche; one reference can be an outlier, or a
     niche of its own when its audience is clearly distinct; overlapping niches are normal. Never merge unrelated
     subjects to make a niche bigger, or split one audience by format, look or voice.
3. Write `20-analysis/niche-synthesis.md` from the map: one chapter per niche with (a) its members, roles and
   durations, (b) the audience experience they give, observed apart from inferred, (c) confidence and disagreement
   across its members, (d) story-engine candidates, (e) medium and style choices and their limits, (f) pacing ranges
   (measured), (g) techniques worth borrowing from other niches, with the trade-off. An animated graphic from a short
   how-to may help a 20-minute strategic history explanation; its aggressive pacing probably should not be copied.
   The synthesis is the cross-niche view the niche choice is made from: it compares the niches with each other and
   leaves what lies inside one niche (its techniques, its shape, its bar) to that niche's creative profile (02), which
   it does not repeat.
4. `niche-check --run "RUN"` checks form and traceability only: every reference is a member of a niche or an outlier,
   every member has its reason, formats, evidence and cohorts name members, the evidence is current. It gathers what a
   presentation needs (each cohort's durations and median, the Standard it would give and whether `length` would
   accept it), and reports how the niches fall across the analysis batches: a niche that is exactly one batch's
   references is a prompt to re-read its members' own evidence, since batches carry no meaning. It never judges
   whether a niche is a good one, or how many there should be.
5. Present the niches (the command's B) and lock the user's pick: `niche-lock --run "RUN" --niche <id> --user-words
   "<their words>"`. The lock keeps the niche's identity, boundary, members (core and overlap, whatever their format)
   and comparable cohorts: the length takes its references from them (03), the direction's evidence family is its
   members (a reference outside them is `borrowed`, 10 §1), and the subject's scope names it (02). One niche per run;
   another niche is a clone. When new references join on `more`, the map is updated and checked, and
   `niche-lock --refresh --why "..."` brings the same niche's members up to date.

Runtime is measured by ffprobe, not estimated from cards. **A combined average over five 40-second explainers and five
15-minute history videos is invalid as the Standard length of either.** Even 8-minute and 35-minute videos of one niche
may form separate runtime families: give them separate cohorts. `cohorts --run "RUN"` still lists the cards' exact label groups (min, median, max, spread): a quick look, never
the niches. A run made before niche discovery (no `niche_discovery` in its `state.json`) keeps its earlier way: its
niche is a card label, or a `cohort_id` the director set on the cards, and `length` takes it from there.

**Outcome:** the user sees distinct creative directions rather than a count of references, and each niche gets its creative profile (02). The writer gains *permission to be original*; source titles, names, jokes, voice clones or watermark/overlay
text do not get repeated in the new video's final creative work.


Sampled frame filenames have a `frame-index.json`. In a run analysed at 2 fps each frame carries its own exact time (`t_s`, on the transcript's clock: its source timestamp minus the audio stream's start, so a variable frame rate or a start offset never shifts it; `pts_s` is the source's, `slot_s` the half-second it was picked for). What happens between two samples is unseen: a cut is known only to within one interval. File numbers are a sequence, not a clock: a source with uneven frames skips a slot now and then, so look a frame's time up in the index (`t_s`), never compute it from its number. A run made before keeps **nominal** slots (`mode: nominal_sample_time`, within half an interval of the slot). For exact transitions or frame-accurate claims, look at a native-frame window (`inspect-window --native`); never assert precise source timings from samples alone.
