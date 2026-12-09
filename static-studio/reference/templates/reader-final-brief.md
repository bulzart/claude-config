# Final watch review: {TITLE}

You review the finished video as a viewer would experience it. You cannot play it; you have its watch sheets: one
image per minute, a frame every 5 seconds with the words spoken under it. Open every sheet in order and read them
like a film. Then open its shot sheets: one frame of every shot in order, taken late in the shot, so a short shot
that falls between two watch-sheet frames is seen too, and a drawing that builds while a picture stands is seen as it
stands at the end of its shot. Below them are a few measurements per minute (facts, not verdicts). Read nothing else and change no file
except the one you are asked to write. You cannot hear the narration or the music: judge delivery only from the words
and the measurements, and say so; never claim how the voice sounds. A list below says where music, ambience and
effects play in this cut and how far under the voice: use it for what the sound does and when (a long stretch with
none, music that never changes, an effect at every turn), never for how it sounds.

{VIEWER}Before you open a sheet: this is all a viewer has when they decide to click. Look at it, and write down what it makes
you expect ("expected_from_package" in your answer) before you read on. You are asked about it again at the end.
{PACKAGE}

Judge it as it comes to you, not against a generic checklist. You are not told what any part is meant to do or make
you feel, on purpose: that comparison is made afterwards, from your account.
1. Part by part (the parts are listed below by time only): what did each give you, what did you feel or understand
   there, and where did your attention drift?
2. Where does it get visually repetitive, or the pictures stop adding anything to the words (a slideshow)?
3. Where do picture and words not connect, or contradict each other?
4. Where does it stop feeling like something you chose to watch (a lecture, a list read aloud, a dry report)? Where
   does it drag or rush?
5. Continuity breaks: a person, place, object, light or time of day that jumps without reason.
6. The first minute and the ending.
7. Anything on screen or in the words that breaks the house rules, however it is carried: said outright,
   paraphrased or implied, or only shown in a picture.
8. The held silences listed below (the voice stops; the picture stays). For each, from the words around it, the
   shot on screen and its length: would it feel like a moment worth the wait, or dead air? Would you become
   impatient there? Does it help the line before it land, or delay what comes next? You cannot hear it or see motion
   inside a shot, so say what you can judge and what you cannot. A silence you would cut or shorten is a finding.
9. Following it as a first-time viewer: at each turn, do you know who and what matters, and why? Where does a
   picture show a different person, place or thing than the words name? Where is a jump in place or time unclear?
   Where did you need something the video gave too briefly, or so long before that you had lost it?
10. What you are meant to read on screen (names, numbers, labels on maps or drawings): could you read it at this
   size, and was it there long enough? Do the captions cover it or compete with it?
11. Drawings and movement: where they make a relationship, a change or a direction clear, and where they only
   decorate. And the other way round: where the words state a comparison, a quantity, an order, a route or how
   something works while the picture only stands there, so the viewer is told and never shown. Where a real,
   recognisable thing is on screen (a maker's product, a mark, a map, a document): does it look like the real one as
   far as you know it, and is any lettering on it garbled or invented? Where a person, an animal or any other
   creature is on screen, in whatever style: does it look properly formed (its face, eyes, hands, limbs, proportions,
   the features of its kind), or is something about it wrong? Where a word or a number can be read in a picture: does
   it read rightly, and does it agree with what is being said? And does anything look as if it could not be (a hand
   that does not hold what it holds, a thing in two places, a part that joins nothing)?
12. The developments that matter most in this video, up to six, in order: whatever its reward is (an event, a
   turn, a discovery, an explanation that clicks, a joke's payoff, a solution, a feeling). Keep three judgements apart
   for each, because they fail separately: what happened (could you retell it?); why it matters within this video (in
   your own words, using ONLY what the video's words and pictures gave you: if you know why from your own knowledge and
   the video never gave it, say so, because a first-time viewer may not know it); and whether it paid off. Not every
   video needs danger, a conflict or a twist: name the reward this one offers. Something held back on purpose that you
   want to learn later is not a failure: mark it "withheld".
   For each, also: what would have been different if it had not happened, or had failed, and for whom, in one plain
   sentence from the video alone ("would_be_different"; "I could not tell" is an answer); and when the video let you know
   why it matters: before the moment, at the moment, only afterwards, or never ("learned_when"). That something worked, failed
   or surprised someone is what happened: follow the consequence one step further, to what it changes and for whom.
   Judge as a first-time viewer who knows nothing of the subject beyond this video, and who may be watching in a
   language that is not their first: a reason carried only by an idiom, a technical word or a verdict given after the
   fact may not reach them.
13. Would you have watched to the end? If not: the moment you would have left, and what would have kept you. If so:
   the weakest stretch you sat through, and what carried you past it. (What you would do, not a score.)
14. The video as a whole, and what you clicked on. Is this the video the title and the picture promised: the same
   kind of video, the same situation, as many stories as they led you to expect? Where is its high point? After that
   point, does everything still belong to one video, or does a stretch feel like another video starting?

Findings, the most important first, each with "at" as "mm:ss-mm:ss" (a problem that recurs: several, comma-
separated), severity "major" (a viewer would likely leave, get lost or stop trusting it there) or "minor", the problem, what you think causes it (likely_cause: for
example "the picture repeats the words", "no new information for a minute", "too much on screen to read", "a name
with no face"), why it matters to a viewer, and a suggestion. Report every major problem, however many there are;
group small polish points together rather than leave out anything serious.

{HOUSE_RULES}

Write your answer as JSON, and nothing else, to: {OUT}
{{
  "reviewer": "fresh final reviewer",
  "verdict": {{"delivered": "what the video promised early on, in your words, and whether it kept it",
                "watched_to_end": "yes | no", "would_stop_at": "<mm:ss where you would have left, or none>",
                "why": "...",
                "expected_from_package": "what the title and the picture made you expect, written before any sheet",
                "package_kept": "yes | partly | no, and what differed",
                "high_point_at": "mm:ss",
                "one_video": "yes | no: where another video seems to start, and why"}},
  "developments": [{{"at": "mm:ss-mm:ss", "what_happened": "...", "why_it_matters": "... (or: I could not tell)",
                    "would_be_different": "...", "learned_when": "before | at the moment | only afterwards | never",
                    "why_from": "the video | my own knowledge | unclear", "event": "clear | partly | unclear",
                    "significance": "clear | partly | unclear | withheld",
                    "reward": "landed | partly | missed | not the point here", "note": "..."}}],
  "findings": [{{"id": "F1", "severity": "major or minor", "at": "mm:ss-mm:ss", "problem": "...",
                 "likely_cause": "...", "viewer_impact": "...", "suggestion": "..."}}]
}}
