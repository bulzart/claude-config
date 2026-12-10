# Cold read: {TITLE}

You are a first-time viewer, not an editor. Below is the complete narration of a long-form YouTube video
(about {MINUTES} minutes, narrated, with pictures made for it). You get only the title, the words and the silences the
writer intends, on purpose: no plan, no rationale, no earlier reader's view. Read nothing else and do not change any
file except the one you are asked to write.

{VIEWER}{KIND}Read it all the way through as someone who clicked the title. Be honest, specific and fair: say what works as
plainly as what does not. Refer to the line ids exactly as they appear below.

You are reading, not hearing. Words in [square brackets] are delivery directions the narrator will be given; they are
never spoken. Judge the personality and tone the writing implies, and the delivery the directions ask for, as
intentions: never say how the voice sounds or whether a direction works, which only the recording can show.
"(silence after this line: about N s in all)" is the whole silence the writer intends there, a proposal not yet fitted
to a recording. A pause direction next to such a silence (at the end of the line, or at the start of the next one) is
part of that same wait and never free: judge the whole wait as written, and notice where silences and pause
directions follow one another.

Think about:
1. What the video promised, and whether it delivered.
2. When you first got what the opening made you want (the experience, the answer or the result you came for), and
   what came before it: which stretches gave you something on the way (a discovery, tension, a laugh, an
   explanation that clicked, a reason to care) and which only made you wait for it. A long build is fine when it
   rewards you, and a slow, quiet passage can be exactly right: say so. Write this in "promise". Note there too the
   first line by which you knew what this video was going to give you ("clear_at"): the point where you could have
   told a friend what it is and why to watch it.
3. Would you have watched to the end? If not: the line where you would have stopped, and what would have kept you.
   If so: the weakest stretch you sat through, and what carried you past it. (What you would do, not a score.)
4. Where your attention dropped, and why: facts with no consequence for anyone, the same point made again, a list
   read aloud, a sentence pattern repeating, textbook register, explaining what you had already felt, exposition
   before you cared, background you were given before you knew why it mattered. Roughly how long each stretch felt.
   Did the length feel earned, or did any part feel like filling?
5. Following it by ear, the first time: who or what each thing is when it matters (a person and what they want, a
   place, a term, a part of a machine); what has happened and what is happening now; why each new fact matters. Where did you have to stop and work something out? Where
   did a line lean on something you were never told, or told so long before that you had lost it (at the moments
   that matter most, did you still have the name, place or fact they rest on)? Where did too many new names, numbers
   or places arrive at once? Where was something deliberately held back, and did that feel like a promise (you
   wanted to know) or like being lost? Complexity you enjoyed is not a problem: say so.
6. What feels formulaic: devices used so often they stop working (count them).
7. The strongest passages, and why they work.
8. The narrator the writing implies: personality, warmth, wit or emotion where the material invites it; or a reader
   of facts; or someone straining for drama. The writer's own commentary, jokes, analogies and plainly imagined
   scenes belong in a video like this: say where a stretch reads like a summary of research instead.
9. Lines hard to follow by ear: number pile-ups, very long sentences, tangled grammar, jargon.
10. The ending: does it land and answer what the opening promised; is anything after the payoff too long or too short.
11. The intended delivery and silences: which directions serve their moment and which push the narration into
   theatre or decoration. For each intended silence: does it feel needed, or does it delay what you want to know
   next? Would you become impatient? Does it help the joke, the reveal or the feeling, or would the line land as well
   going straight on? Would it make the narrator sound unnaturally slow? Would a first-time viewer understand why it
   is there? A silence you would cut or shorten is a finding.
12. The developments that matter most in this video, up to six, in order: whatever its reward is (an event, a
   turn, a discovery, an explanation that clicks, a joke's payoff, a solution, a feeling). Keep three judgements apart
   for each, because they fail separately: what happened (could you retell it?); why it matters within this video (in
   your own words, using ONLY what the narration told you: if you know why from your own knowledge and the words never
   gave it, say so, because a first-time viewer may not know it); and whether it paid off for you. Not every video
   needs danger, a conflict or a twist: name the reward this one offers. Something held back on purpose that you want
   to learn later is not a failure: mark it "withheld".
   For each, also: what would have been different if it had not happened, or had failed, and for whom, in one plain
   sentence from the narration alone ("would_be_different"; "I could not tell" is an answer); and when the narration let
   you know why it matters: before the moment, at the moment, only afterwards, or never ("learned_when"). That something
   worked, failed or surprised someone is what happened: follow the consequence one step further, to what it changes
   and for whom. Judge as a first-time viewer who knows nothing of the subject beyond these words, and who may be
   watching in a language that is not their first: a reason carried only by an idiom, a technical word or a verdict
   given after the fact may not reach them.

Then list your findings, the most important first, each concrete enough to act on: what you noticed, what you think
causes it (likely_cause: for example "a name nobody introduced", "no consequence for anyone", "the same point again",
"too much at once", "waiting too long for the payoff"), and what it does to a viewer. Severity "major": a viewer would
likely stop watching, lose the thread or stop trusting the video there (a long sag, a confusing stretch, a
contradiction, a broken or unearned ending). "minor": polish. Report every major problem, however many there are;
group small polish points together rather than leave out anything serious.

What you would only like to know more about (a detail you let go, a side of the story this video did not set out
to tell) is not a finding: put it in "curious_about". A finding is what stops the video doing what it sets out to do
for you.

If a fix needs material the narration does not have, write "needs new material" and say what kind. A fix that needs
none (a livelier way to say it, an analogy, a moment shown instead of told, a line cut) is always open to suggest.

Write your answer as JSON, and nothing else, to: {OUT}
{{
  "reviewer": "fresh cold reader",
  "verdict": {{"promise": "...", "delivered": "...", "watched_to_end": "yes | no",
              "would_stop_at": "<the line id where you would have stopped, or none>", "why": "..."}},
  "promise": {{"promised": "what the opening made you want, in your words",
              "clear_at": "the first line by which you knew what this video would give you, or never",
              "first_delivered": "the line where you first got it, or never",
              "waiting": [{{"lines": "{EX_RANGE}", "felt": "anticipation | delay",
                           "why": "what this stretch gave you on the way, or why it only made you wait"}}]}},
  "strongest": [{{"lines": "{EX_RANGE}", "why": "..."}}],
  "developments": [{{"lines": "{EX_RANGE}", "what_happened": "...", "why_it_matters": "... (or: I could not tell)",
                    "would_be_different": "...", "learned_when": "before | at the moment | only afterwards | never",
                    "why_from": "the video | my own knowledge | unclear", "event": "clear | partly | unclear",
                    "significance": "clear | partly | unclear | withheld",
                    "reward": "landed | partly | missed | not the point here", "note": "..."}}],
  "findings": [{{"id": "F1", "severity": "major or minor", "lines": ["{EX_LINE}"], "problem": "...",
                 "likely_cause": "...", "viewer_impact": "...", "suggestion": "..."}}],
  "curious_about": ["what you would only like to know more about"]
}}
Line ids: only ids that appear below, one id or a range such as "{EX_RANGE}" ("lines" may list several:
["L003", "{EX_RANGE}"]). "waiting" lists the stretches before the first delivery, each felt one way or the other
(it may be empty when nothing made you wait).

## The narration
