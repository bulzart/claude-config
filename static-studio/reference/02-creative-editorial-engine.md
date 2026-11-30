# 02 — Editorial invention engine: long-form YouTube with intelligence and personality

## What exceptional content means here

A video is exceptional when a stranger is glad they clicked, stays because they want to, follows it without effort, and tells someone about it afterwards. That is decided mostly before production, by five things this manual and 10 work on in turn: material found by looking harder than the other videos on the subject did; an idea that gives the film a shape of its own; a path on which each step makes the viewer want the next; moments that land because they were prepared and staged; and words and pictures a person enjoys, as from a friend who knows the subject and likes it. Depth and enjoyment pull the same way: a viewer who is enjoying themselves takes in more.

Niches differ in density, humour and narrator distance, and subjects inside one niche differ again. So nothing in this manual is a recipe. **Each method below is a possibility, to be used where the subject invites it and left alone where it does not**; none is a required structure, and no check asks for one. What the result is never allowed to be: a ten-minute encyclopedia paraphrase, a documentary of fake suspense, a row of image prompts read aloud, a list of tips, a pitch, or a school assignment.

The user chooses a **niche**, not a forced title or story form. The writer has creative discretion over a *new* subject and angle inside it ("Finding the subject" below). For the chosen subject, explore the range of ways it could be told before choosing, and write down as many **substantively different** approaches as it genuinely allows, two at least (there is no fixed number to fill): contrast perspective (insider vs bystander), scale (one decision vs whole system), structure (event chronology vs consequence-first; explain then do vs do then explain), voice (practical guide vs intimate inquiry), and visualization (diagram-led vs artifact-led). At least one candidate should challenge the most obvious reference formula. Reject near-identical variants where only a person/date/location changed: five battles told the same way are one approach, not five. Record them in `40-plans/video-NN/direction.json` → `approaches` (10, 07): what each `changes` (perspective, scale, structure, voice, visualization; between them at least three of these), its `pitch`, its `strongest_case`, its `long_form_risk`, and whether it `challenges_reference_formula` (at least one does). Then `chosen_approach` with its `runner_up` and why it lost, and its `exploration`: what range of ways to tell it was considered and why these approaches cover it. The comparison is the reasoning, not a score. Rank **not by mathematical virality scores** but by what its leading pull asks for ("Where the pull lies": for an inquiry, a genuine open question; for a how-to, how surely and how soon the viewer can use it; for a marvel, how much there is to look at; for a life or a place, how good the company is), and then by richness of evidence, how long it genuinely runs when told well, what it means for people, visual potential, unique viewpoint, feasibility and an ending that is earned.

No title, hook or narrator performance can save a premise with only three minutes of substance. If research finds no depth, return to topic exploration *before recording*. Never add invented “facts,” pointless facts, filler, machine-gun rhetorical questions or theatrical fake stakes to reach the duration.

**Comprehension without simplification.** A first-time viewer should always know who matters, what is happening and why it matters, while the film keeps its complexity, wit and surprises. Confusion is a cause to find (a name never set up, too much at once, a payoff too far from its set-up, a picture that shows something else), not a reason to explain everything; a mystery the viewer wants solved is a promise, and stays (03 "What the viewer knows at each turn").

## Where the pull lies

Before a subject is weighed, know what a viewer would get from it, in its own terms. Subjects pull in different
ways, and the first mistake is to force one kind of pull onto all of them. Some kinds, as examples and not a list to
choose from:

- **a belief upset:** the bird on every pavement is not a wild bird;
- **a marvel looked at closely:** what is inside a mechanical watch; how a web holds a raindrop;
- **something finally understood:** why the tide comes twice a day; how a zip closes; why bread rises;
- **a skill or a use gained:** a knife sharpened so that it stays sharp; how to read a weather map;
- **a world entered:** a night at a fish market; a day in a medieval kitchen;
- **a life or a thing followed through time:** one coin from the mint to the hoard; a river from spring to sea;
- **a what-if followed honestly:** a year of rain, worked out from what is known;
- **a process watched:** glass blown; a bridge span floated into place;
- **a problem and how people beat it; a mystery and how far it has been solved;**
- **a true absurdity enjoyed:** what somebody once solemnly wrote down.

Most good subjects have more than one, and one of them leads. Name it in a sentence, as what the viewer gets ("you
will never look at a pigeon the same way"; "after this you can sharpen any knife in the house"; "eleven minutes
inside a machine you own and have never seen"). The leading pull decides most of what follows: what the research
digs for, what the opening offers, what holds the middle, what the ending is. A film that treats a marvel as a
mystery withholds what it should be showing; one that treats a how-to as a revelation delays what the viewer came to
do; one that treats a quiet subject as a thriller sounds false inside a minute.

Three questions help, and none is a gate:

- **One breath.** Tell it to a friend who does not care about the subject. Do they ask a question back, or laugh, or
  say "wait, really"? If you need a second breath to get to the good part, the good part is the subject.
- **Afterwards.** What does the viewer have when it ends: something they know, can do, will notice from now on, or
  simply enjoyed? "They are informed" is not an answer.
- **Theirs.** Does it touch something in the viewer's own life (their street, kitchen, body, pocket, a thing they
  did this morning)? It does not have to: a far-off subject can pull by wonder alone. But a subject that is theirs
  starts with the viewer already inside it.

What the pull is not: fame, size, a death toll, a shocking claim, or the effort the research took ("Magnitude is not
sensationalism", below). A quiet pull honestly named beats a loud one dressed up, and a subject does not need a twist
to be worth a viewer's time.

## Finding the subject (topic discovery)

Before any approach or treatment, find the strongest subject the user's scope allows, and write the reasoning in
`direction.json` → `subject` (07). A weak subject is rarely rescued by production; an ordinary-looking one may hold an
exceptional explanation. The material decides this, not polish, fame or drama.

- **Scope first.** The user gave a niche, a subject inside it, an exact topic, or an exact story or concept
  (`scope.kind`; their own words in `user_words`; the locked niche in `niche`). Inside a niche the subject is ours to
  find; inside a broad subject, a narrower topic or an original angle within its bounds; an exact topic keeps its topic
  and researches its strongest angles (the candidates are those angles); an exact story or concept is developed, never
  replaced. For every scope, a niche included, write what the user asked for in your own words (`understood_as`; for
  a niche, what the niche is taken to be) and where it would stop being that (`boundary`; for a niche, where a subject
  would stop being of it); for a subject, a topic or a story, also how the choice stays inside it
  (`selection.how_scope_kept`; for an exact topic or story also `keeps_user_scope: true`). Shared words prove nothing either way: "how a white rock paid
  Roman soldiers" is still "the history of salt", and "salt in the kitchen" is not, whatever words they share. For an
  exact topic or story the blind treatment reader is also asked whether each treatment is still a video about what was
  asked (06), and for a niche with its boundary whether each is still a video of that niche; a "partly" or "no" is a
  finding you answer. With a niche lock (01, "Discovering the niches"), `scope.niche` is the locked niche's name or
  id, and its `understood_as` and `boundary` start from the niche map's `identity` and `boundary`.
- **What this audience values.** Read it from the references and the niche, never from one niche's idea of interesting:
  a history video may reward consequential decisions, a geography video an extraordinary phenomenon understood, a
  biology video a surprising mechanism, a tutorial a problem solved, a "what if" its logically developed consequences,
  a comedy its premise and timing (examples, not categories). Read also what real viewers of these videos say
  under them and ask elsewhere (`audience-notes.md`): what they repeat back is what they valued, and the questions
  they type are already in the next viewer's head. A comment is a lead about curiosity, never a fact and never a
  measure of watching. Write it in `audience_value`.
- **References as evidence.** Each card's `moments_that_matter` (01) records, with times, what a reference does to make a
  development matter (observed) and why that may work (interpretation, kept apart). `from_references` names those that
  shaped the search. They show where value may lie; they never confine us to their subjects, and a technique seen in a
  successful video is not why it succeeded unless evidence says so.
- **Search wide before you commit.** The first searches survey the scope for candidates, not the one you already
  have in mind: a subject you remember is a lead like any other, and research that starts from it mostly confirms it.
  Keep the trail in `30-research/video-NN/research-notes.md` (what you searched first, what each search gave, what you
  dropped and why). Before comparing, read at least the source behind each finalist's strongest material: an
  alternative that loses only because it was never read was never compared. The checks name one ruled out on search
  summaries alone, and refuse an open scope where every alternative was. Comparable depth matters more than many
  candidates.
- **Leads from more than one place.** One mind searching from memory returns what it already half knew. Widen the
  search by where leads come from, not by how many there are: what this audience already rewards and what the
  existing videos on the scope leave undone; what the field has found in the last few years; what people really
  ask; the thing in the viewer's own home or street; what can be seen and watched happening; what a specialist tells
  friends at dinner. Where the scope is open and the choice matters this much, separate scouts with different
  lenses find what one search does not (`templates/subject-scout-brief.md`; 00 §7): as many as the scope needs,
  and none for a narrow scope or an exact topic. Every lead comes back as what the viewer would get ("Where the
  pull lies"), with a source read and a look at what already exists on it.
- **Research the material, not titles.** For each promising candidate (an event, a mechanism, a phenomenon, a problem
  and its solution, a method, a question, a relationship, a transformation, a concept), find what genuinely makes it worth a
  viewer's time: `what_happens` (what is discovered, explained, shown, experienced or done), `why_it_matters` (within this
  subject and experience), `reward`, and its `strongest_material`, each item with an `id` (M1, M2...) and how sure the
  film may be of it (`certainty`):
  - established: a fact, resting on `claims` (claims.json) whose sources were read;
  - reasoned: a consequence that follows from established items (`from`) by reasoning you state (`reasoning`);
  - contested: credible sources disagree, or the evidence leaves it open; said with its `hedge`;
  - speculative: a possibility beyond the evidence, said as one (`framed_as`);
  - assumed: an explicit premise of a hypothetical, said as an assumption (`framed_as`);
  - invented: only where the subject is not factual (a comedy's premise, a fiction).

  Inside a broad subject look for the strongest angle, not the most famous event or a whole chronology; read a timeline
  for turning points and dependencies when the subject has one.
- **A recorded source is not evidence; the reading of it is.** Weigh each source before anything rests on it and write
  what you found in its ledger entry: who made it and with what expertise; primary (the record, the study, the data),
  secondary (an account of them) or popular (press, encyclopedias, videos); its date, and whether newer work replaced
  it; whether it really says what you need (the claim itself, not a nearby one; the abstract's own hedges kept);
  whether independent sources agree or disagree; and how much of it you read (`- Access:` read, indirect or snippet). A
  search summary is a lead, never a source. Each consequential claim gets its confidence in claims.json: confirmed (a
  primary record, or two or more independent credible sources, read), likely (one credible source: said with whose
  finding it is, "one study found", and corroborated before a key moment rests on it alone; plan-check names such a
  moment), disputed (credible sources disagree), legend (popular, unverified). Extraordinary claims need strong support: what the choice of subject
  rests on (`selection.decisive_material`), when it is said as established, must be confirmed. Don't dismiss the
  surprising either: a strange fact with strong evidence is exactly what this stage is looking for.
  - Science: keep the mechanism accurate and the uncertainty where the evidence leaves it (a result in cultured cells is
    not a result in people; a preprint is not a consensus; "may" in an abstract stays "may").
  - A how-to, or any advice the viewer may act on (their body, their kitchen, a repair, their money): the instruction
    is itself a claim, `reasoned` from what was tested. Write who was tested, the dose and for how long, and how far
    the film's version is from that (other people, a smaller dose, fewer weeks); the film says that distance in a line.
    A group's average is never promised to one viewer. Where a mistake could hurt them, the instruction goes in
    claims.json as a dangerous instruction with its caution (who should leave it alone, and the plain sign to stop);
    that caution is a value to carry, and it is said before the viewer is asked to act, never as a closing disclaimer.
  - An analogy or a comparison the film leans on is checked like a claim: know where it stops being true, and say so
    if the viewer might lean on that part.
  - History: established facts, contested interpretations and counterfactuals stay apart; a famous quote or story with
    no contemporary source is legend until shown otherwise.
  - A "what if": the premise is assumed, what follows from known science is reasoned, what nobody can know is
    speculative; a possibility is never presented as a guaranteed consequence.
  - Fiction and comedy: invented material is fine, and is never dressed as fact.
- **Magnitude is not sensationalism.** Magnitude is the strength of the value this content gives, never drama for
  its own sake. Death, war, huge numbers or a shocking claim are not value by themselves; an ingenious mechanism or a
  useful solution can be the bigger reward. A candidate whose exciting version needs exaggeration is not the one. A
  long build-up must be worth its reward, unless the journey itself is the value; many videos reward continuously
  (discovery, cumulative understanding, progress, humour) rather than once.
- **The payoff, assessed before the choice.** Every candidate carries `payoff` (07): its `shape` (`builds_to`: one
  payoff the film builds to; `several`: several along the way; `progressive`: value delivered step by step, with no
  climax), what it `rests_on` (in a factual subject, the candidate's own `strongest_material` ids), `why_substantial`
  for this audience, what the viewer must hold first for it to land (`needs_first`), and `worth_the_buildup`: whether
  the reward justifies the time spent building to it, or, for a progressive payoff, whether the value along the way
  holds the length. It is required for the chosen candidate; an alternative's gap is a warning.
- **The ending comes from this subject.** Its last finding, a result the viewer can now use, an honest open question,
  a consequence still unfolding, a joke's last turn: what this material ends on. A return to the opening image belongs
  only where the return itself says something new; a device any video could use is a template, however well it
  works once.
- **Its own size, judged from the material.** No share of minutes decides this: six minutes of notes can
  hold ten when each development opens the next, and fifteen may not when they repeat. For each candidate write its
  `runtime.progression` (what the viewer newly gets, step by step, each step resting on its material ids), a `verdict`
  (sustains, short or uncertain) and `why`, from the density this audience wants, the treatment it could have and the
  pictures and sound it allows. Where it is thin, say what is missing (`shortfall`). A chosen candidate judged short or
  uncertain goes back to re-selection (another candidate, or a wider or narrower angle inside the scope) or to the
  user, whose decision is recorded in `runtime_decision` (`decided_by: "user"`, their words, the decision: another
  length through the lock, another angle). Never invented developments, repetition, slower speech, pauses or extra
  exposition to fill it. State the story's own size as a range, `runtime.natural_minutes: [low, high]`: how long this
  material runs when it is told well, neither stretched nor squeezed. The length follows it: a length the story sets
  is the chosen treatment's own (03), and a Standard or own length outside the range goes to the user before a script
  is written to it.
- **Can we make it?** `feasibility`: whether stills, drawings, maps, shots that move, voice and music can carry it;
  and, for anything the viewer will copy, whether it can be shown exactly (04, "Choosing the instrument").
- **How many.** No fixed number: research until a strong decision is supported, and stop there. An open scope (a niche,
  a subject, an exact topic's angles) needs at least one researched alternative, because a choice with nothing to choose
  from is the first idea that came up. Compare genuinely different alternatives, not five versions of one idea.
- **Choose in words, on the evidence.** `selection`: the candidate, `why` it is the strongest opportunity in scope, the
  material the choice rests on (`decisive_material`), and for each alternative why not (`over_alternatives`: one entry
  per candidate, each its own reason). Say when it was close. No scores, weights or thresholds. Put every reason through
  the swap test: if it would still be true with another candidate's name in it ("it changes how the viewer sees X"), it
  explains nothing, and the checks refuse reasons two candidates share. Signs of a shallow choice, to catch in yourself:
  the first plausible search result; fame doing the work; a reference's title repeated without further research; a
  sensational claim preferred over better-supported material; conflict or a climax assumed where the subject offers
  understanding; material that can't fill the length.
- **Look at what already exists, while you are still choosing.** For each finalist (the scouts and candidate
  researchers do it as they go), search the platform and the web for what a viewer can already watch on it: the videos
  that come up for the words a viewer would type, who made them, and how each tells it (its angle, its opening, what it
  leaves out). What they leave undone is a lead for the idea ("Turning the idea"), which is why the look comes before
  the choice and not after it. Write it
  in `selection.coverage` (07): `looked` (where, and for which words), `exists` (each one: `what`, `by`,
  `how_it_tells_it`), or `none_found` in a sentence when the search found nothing, and `this_film_adds`: what a viewer
  who has seen those gets here that they did not get there. A crowded subject is not a reason to drop it and an empty
  one is not a reason to choose it: the question is what this film gives. View counts say what was clicked, never what
  was watched to the end or enjoyed: note them as popularity if you like, never as proof that a way of telling works.
  Copy nothing you find; the point is to know where this film stands. The checks ask only that the look was taken and
  written down: no count, score or share decides anything.
- **What it will be clicked for.** With the subject, write the promise the film will be chosen by (`selection.promise`):
  a `working_title`, a `thumbnail_idea` (the one picture, in words) and `viewer_expects` (what a person who clicks on
  those two expects to get). It is a working promise, revised freely as the film takes shape, and it is what the
  treatments, the opening and the readers are held to: the script's cold reader is given the title and says by which
  line the film's offer was clear (06). For advice, the promise is what the viewer will do and understand, never a
  result in their own body, home or wallet. A subject you cannot write an honest, specific promise for is a subject not yet
  understood.
- **Carry the value forward.** `value_to_carry`: the findings the film must deliver (`what`, `why_it_matters`,
  `certainty`; `rests_on`: the material ids it stands on, never said more surely than they allow; `needs_first`: the
  values the viewer must hold before it). Each is carried by a beat (`carries` in the beat map), after what it needs
  first. The value the payoff delivers is marked `"payoff": true` and rests on the payoff's own material; it is
  never dropped, and where the payoff `builds_to` one moment or comes in `several` it reaches a key-moment beat, while
  a `progressive` one is carried by more than one beat. Where the video turns or pays off, that beat is a key moment, and its shots say how the picture carries it
  (`carries_significance`); where value builds step by step (a tutorial, a tour of a mechanism, a run of jokes), no key
  moment is needed and none is invented: the blueprint says how the value builds (`reward_shape`). The script says each
  factual value in the beat that carries it (one of its claims tied to a line there) and as surely as it is known (a
  contested, speculative or assumed value names the line that says so: the beat's `hedges`), and the pictures are given
  what each beat carries and how sure it is (the media gate), so a possibility is never drawn as a documented fact. One
  the film no longer needs (never the payoff's) goes in `dropped` with the reason. Research identifies the opportunity; the director decides
  how to realise it, and may leave out what weakens the experience, never silently.
- **When it changes.** Another subject is another film: everything follows. A new angle on the chosen subject (its own
  description) is another story: the beat map, script and shot plan follow, and the media follow them where they
  changed. A researched value that changes reaches only the beats that carry it, their lines and their shots. A
  corrected source or claim is re-checked where it is used (plan-check names the claims, lines and values), then
  recorded with `direction-lock --research-rechecked`, never rebuilt. The other candidates, the reasons and the research
  notes feed nothing.

`direction-lock`, `plan-check`, `shot-check` and the media gate check that this reasoning exists, is specific, rests on
read sources, keeps the scope and reaches the beat map, the script and the pictures. Whether the subject is worth a
viewer's time, and whether a source deserves trust, is the director's judgement, not theirs.

## Opening the subject up (research that finds what fascinates)

Summaries of a subject all return the same ten facts, which is why most videos on it are alike. What makes a film
worth a viewer's time is usually one layer further down, and a video cannot be more interesting than what was found
for it. Ways of getting there, to be used as the subject invites:

- **Ask the questions that open this kind of subject.** They differ by kind, and a subject is often two kinds at once:
  - *an origin, a history, a piece of science:* what does nearly everyone believe that is wrong or only half right,
    and where did that belief start; **how does anyone know** (the method is often the best story in the subject);
    who found out, what were they looking for, and what surprised them; the oddest piece of evidence; the number that
    changes the scale, and what it compares to; what is still argued, and by whom; what it was like to be there (the
    place, the object in the hand); what it cost, and for whom;
  - *a mechanism, how something works:* what would go wrong without each part; what is the clever bit an engineer
    admires; what does the usual explanation get wrong; where is it in the viewer's own house; what did the first
    version look like, and why did it fail;
  - *a skill, a how-to:* what do beginners get wrong, and why; what does an expert do without noticing; the one
    thing that makes the most difference; what failure looks like and how it is rescued; why the method works (the
    reason is what makes it stick); how the learner knows it is working, while doing it and the day after; the
    smallest dose the evidence supports, and on whom; what can go wrong that is not rescued, and who should leave it
    alone;
  - *a what-if:* what changes first, and when; which consequence is least expected and best supported; who has
    studied the nearest real case; where knowledge stops;
  - *a life, a place, a world:* what a day consisted of; which choice was hard; what they did not know that we do;
    what survives that they touched;
  - *a light or comic piece:* what is true and absurd; what somebody solemnly wrote down; who was sure and wrong;
  - *any of them:* what a specialist tells friends at dinner; what a viewer could check for themselves tomorrow; the
    absurd true detail.
- **Dig where you were surprised.** Your own surprise while reading is the best instrument available. Follow it to
  the source. A surprise that survives the primary source is a find; one that dissolves there was a rumour, and that
  is worth knowing too (the film can say "the story everyone tells is not in the record").
- **Take the best finds two levels down.** At the level of the summary a find is a statement ("street pigeons
  descend from kept birds"). One level down is the study: who, when, how many, by what method. Two levels down is the
  scene: the person, the day, the object, what it looked like, what they expected, the sentence they wrote. A find
  that has reached that level can be staged; one that has not can only be stated. (For a skill or a mechanism the
  second level is the thing itself in the hand: the exact action, on what, for how long, what it looks and feels like
  when it is right.) Not every find earns the trip:
  take the ones the film will stand on.
- **Weigh a find by what it does to the viewer and whether it can be seen,** not by how hard it was to get. For each
  one in the story bank, say what the viewer thought or pictured before it and what they have after it, and how it
  could be shown. Material that is merely true is not a reason to include it.
- **Look for the people, where there are any.** Figures and mechanisms turn up on their own; the people a story
  happened to, and the people who found it out, are found only when they are looked for, and they are what a viewer
  remembers. A source that gives a list (incidents, buildings, cases) is asked for its names and addresses in the
  first pass. A subject with no people in it is carried another way: do not invent a witness.
- **Read what the film stands on yourself.** The sources behind the moments the film turns on and ends on are read
  in full by the director before the script is written, not through a summary: what a reader will later miss is
  usually already in the primary paper.
- **Separate searchers find different gold** (`templates/research-hunter-brief.md`, one hunt written for each; as
  many as the subject needs). What two of them return independently matters; what one of them alone found is often
  the best thing in the film.

The story bank (`30-research/video-NN/story-bank.md`) holds the result: each find with its source, how sure it is,
what it does to the viewer, how it could be shown, and how far down it has been taken.

## Turning the idea (what kind of film this subject becomes)

The subject is what the film is about. The idea is what this film does with it, and the same material makes a
forgettable video or a memorable one depending on it. Before the approaches are written, turn the material on
purpose. Some turns, as possibilities:

- **Change the question.** Not "why" but "why then", "why here", "how does anyone know", "who noticed first", "what
  would it take".
- **Tell it from the other side:** the animal's, the object's, the loser's, the customer's, the beginner's, the
  part that usually gets one sentence.
- **Change the scale:** down to one thing, one day, one street, one pair of hands; or out to the whole system when
  everyone else tells the anecdote.
- **Make it the viewer's own:** begin with something in their pocket, kitchen, street or body that they can check.
- **Follow one thing all the way through:** one object, one person, one drop of water, one letter.
- **Borrow a form from elsewhere, where the material fits it:** a field guide, an investigation, a hearing with both
  sides, a recipe, a walk, a repair, a tournament, a tour.
- **Start somewhere else:** from the end, from the middle, from the mistake.
- **Hold two true things against each other:** the paradox, the thing that should not work and does.
- **Take the plain way and do it better than anyone has.** Sometimes the right idea is the obvious one, with deeper
  material, clearer pictures and better company.

Try several against the real material, a sentence or two each (what it would open on, what the middle would be,
what it would end on). Most die at once, and that is the use of trying them. **The test of an idea is whether it
makes the film better for the viewer: clearer, more alive, more theirs, more fun. It is never whether the film is
different.** Difference for its own sake is as much a formula as imitation, and a familiar form done superbly beats
a new one chosen to be new. What the existing videos leave undone is a lead; so is whatever our own earlier films
did by habit (the films ledger, 00 §6). Neither is a rule.

The ideas worth a real comparison become the `approaches` (above). Where a second mind would turn the material
differently, a treatment writer can be asked for an idea before being asked for a treatment (10).

A worked case, as an illustration of the work and not a pattern to copy. First research on the city pigeon returned
the obvious film: tamed long ago, kept for meat, dung and messages, then let go, now called a pest. Turned: it
becomes the viewer's own (start on their street, with something they can check tomorrow: wild animals of one kind
look alike, and no two birds in this flock do), the question changes (from "where did pigeons come from" to "what
is this bird, and how does anyone know"), and the history arrives as answers to the questions the street raises
rather than as a list of uses. Another subject wants another turn: a film on how a zip works may be best as the
plain way done superbly, one zip, very large, one tooth at a time.

## The story engine (author before script)

Write `40-plans/video-NN/blueprint.json` and a compelling 1–2-page `outline.md` that answer:

1. **Audience promise.** Why click? What exact valuable feeling, knowledge, skill or resolution will be delivered? Promise a real answer; don't set a misleading or overbroad challenge.
2. **What carries the viewer through.** Lay out the film's strongest moments first (the finds it stands on), then decide what links them; the order of the notes, or of the calendar, is rarely the answer. What links them depends on the subject, and the director picks what the material offers: a ladder of questions in which each answer makes the question better ("why" becomes "why then"); a journey with an arrival the viewer wants; a process followed to its end; one person or one thing followed; something built part by part; a comparison that sharpens; a count; sometimes simply good company through a rich place. Several things pull a viewer forward and curiosity is only one of them: anticipation (they know what is coming and want to see it), recognition (this is about me), wonder, humour, progress they can see, understanding that builds. Where curiosity is the engine, make it a gap the viewer can feel: they must know enough to want the rest, so give them the thing they are sure of, then the piece that does not fit, and where it helps let them guess before the answer comes. Where it is not (a tutorial, a tour of a mechanism, a run of jokes), say what does carry them (`reward_shape`). `central_question` is written only where there is one (03, 07). Whatever the spine, look along the whole length at what each stretch gives (a surprise, a laugh, a picture, a thing understood, a thing they can use) and in how many kinds: a film that pays in one coin goes flat however good the coin.
3. **The idea.** What this film does with its subject ("Turning the idea"), and why that serves the viewer better than the obvious telling would. Fresh is not the aim; better is.
4. **A way in.** Who or what experiences consequences? A relatable constraint, dilemma, error, physical scale, sensory detail or plain-language analogy often gives the facts a shape a viewer can hold. A person is one way in, not the only one: a mechanism may be followed through one drop of water, a method through the mistake it prevents. `human_lens` is written where the film is led by a person, a decision or a witness, and left out where it would be forced (03, 07). Real people are not fictional narrators unless clearly framed as reconstruction.
5. **Movement.** Each section must earn its inclusion by altering the viewer's understanding or what they can do: make a claim, show evidence, expose a constraint, deepen a dilemma, reveal an exception, demonstrate something or pay off an earlier detail. Do not line up five chapters that all restate the same point.
6. **Meaningful relief.** Place natural laughter, warmth, awe, surprise, self-questioning or reflection where the material invites them. Leave some ambiguity for the viewer to resolve. Slow scenes may be the strongest scenes when there is something to contemplate.
7. **Visual argument.** Sketch the picture that contributes information rather than echoes the narration. How do map movement, comparison, diagrams, artifacts, faces, scale, negative space or a quiet close-up change comprehension?
8. **Closing satisfaction.** Deliver what was promised, and end on what this material ends on: its last finding, something the viewer can now do or notice, an honest open question, a last laugh ("The ending comes from this subject", above). Then stop: no abrupt cut, no sermon, no call to action for the channel (asking the viewer to use what the film taught is the ending itself, where the film taught something to use).

Treat the title/thumbnail as the **opening contract** (the working promise written with the subject: `selection.promise`). The experience starts in the first sentence (00 §2): something worth hearing or seeing at once, never a warm-up or an introduction of the channel. That first reward is not the same as the whole offer being clear: how soon the viewer knows what the film will give them is for this subject and its references to say (`plan-check` shows when the cold reader knew what the film offers beside the hooks of the references this direction cites; a later opening is a place to look, never a fault by itself). The intro can begin with an outcome, an intimate detail, a specific problem, a source discovery or a visually legible contradiction. Avoid a single mandatory “what if I told you ...” gimmick.

## Adaptive methodology: creative profiles and episode strategy

There is no fixed formula for how-to, historical, counterfactual, or any other niche. The right creative approach depends on the specific subject, the evidence from the references, and what this particular video is trying to achieve. Discover it; don't assume it.

### Generate a creative profile per niche

After the niches are discovered (01, "Discovering the niches"), generate a **creative profile** for each niche of the map. Store it as `20-analysis/creative-profiles/[niche-slug].md`. This is a diagnostic summary—not a template—covering what appears to work for that audience and format, what weaknesses the references show, and what creative territory remains unexplored.

Each profile should capture, with reference IDs and timestamps:

- **Audience expectations and viewing purpose:** what viewers likely arrive wanting, and whether references meet or deliberately subvert that.
- **Storytelling mechanisms** that appear to sustain interest—curiosity development, revelation timing, emotional movement, information density (in a how-to: when the viewer is first asked to do something, how a step is shown so that it can be copied, how a caution is given). Label each `[I]` (plausible inference) unless confirmed by actual analytics `[M]`.
- **Emotional and intellectual register:** how humor, tension, awe, curiosity, reflection, and warmth appear—and whether they feel earned or manufactured.
- **Narrator personality:** what voice characteristics appear to suit this audience and why.
- **Visual and cinematic language:** what the references accomplish visually, and where they fall short.
- **Pacing and breathing room:** where references slow down and speed up, and whether the rhythm appears intentional.
- **Originality gap:** what these references don't do that could be genuinely compelling to the same audience.
- **What to avoid copying:** distinctive aesthetic choices, structural devices, or voice identities that belong to those creators.
- **How picture, voice and sound work together** in these videos, from their watch sheets and measurements (`av-profile`, 01): the rhythm of cuts against sentences, where the voice lifts or settles, where music sits, what each does when the story turns. Label measured `[O]` and inferred `[I]`; note what makes them enjoyable, not only what they contain.

A technique found effective in one niche may inspire a genuinely different application elsewhere. Cross-niche experimentation is encouraged when it serves the specific subject and audience—but transferred techniques must be adapted to the destination context, not transplanted wholesale.

### Episode-specific creative strategy

Receiving a creative profile does not mean applying it. For every video, the agent must independently determine the best creative approach for this specific subject and intended experience.

Before writing complete narration, write the episode-specific creative strategy in `40-plans/video-NN/direction.json` → `strategy` (07 has the keys), covering:

- Why this particular idea is worth a viewer's time at this length.
- What experience the viewer should have—what they discover, feel, understand, or question.
- How the story progresses without padding or artificial urgency.
- Which tools from the story engine above fit this subject, and which would feel forced.
- How factual information becomes an enjoyable experience rather than an information delivery.
- What visual storytelling contributes beyond illustrating spoken words.
- How the narration should sound and breathe for this story: its register, where it slows or quickens, and the few moments (if any) that must land in silence. Read this against the references' measured delivery (`pace-profile`: their pace and how they pause), not copied from it. 03's pauses and 05's voice and tag choices carry out what this says; they never invent their own.
- What makes the execution distinct from the references.

A quiet, reflective video can be exceptional. So can a playful, energetic one. Humour, tension, an emotional beat or a question to the viewer belong where this material offers them, and nowhere because a format expects them.

The strategy then becomes the **audiovisual treatments** (as many as genuinely differ; the record takes two to four): narrator, writing voice, pacing, visual language, sound and how picture and voice relate, decided together and tried in sample moments. A blind read compares them, the director decides, and `direction-lock` fixes the choice before the script is written. How is in **10-creative-direction.md**; it is the creative director's manual, and the script stage (03) and the visual and voice stages (04, 05) work from what it locks.

## Research that supports creativity without turning into a hard documentary

For factual work, obtain primary and credible secondary sources independent of reference videos. `30-research/video-NN/sources.md` has one `### S1.` entry per source with URL/title, author/issuer, publication or revision date, primary or secondary, `- Access:` (read, indirect or snippet: how much of it was actually read), precise claims supported, counterevidence and verification status. `claims.json` lists consequential dates, numbers, quotes, geographic claims, causal assertions, dangerous instructions and contested conclusions with source IDs, confidence (confirmed, likely, disputed or legend: "Finding the subject") and the script lines that say them (`line_refs`). Cite internally in planning; final narration can flow naturally without reading footnotes aloud. `plan-check` lists `numbers_without_claim`: lines that state a date, count or distance and are tied to no claim. Each consequential one gets a claim, verified, before the part that holds it is recorded, because a wrong number found later costs a re-record. A trivial one (a count of sides, the narrator's premise) needs none. If evidence is disputed, narrate the dispute honestly, with distinct perspectives when relevant. For nonfactual/fictional stories, label the genre and keep scene logic consistent; do not falsely imply documentation. What the research looks for beyond what is true (the people, the method, the scene two levels down) is in "Opening the subject up" above.

**Voice and humanism:** Narration is written for *listening*, not silently reading. Use varied sentence length and light, well-placed conversational language. A single vivid detail can do the work of several abstract paragraphs. Use “we” sparingly and “you” only when it genuinely engages the viewer (in a how-to that is most lines). Personal warmth may be inquisitive, dry, playful or reflective; never one relentless hyped-up sales pitch. Let characters have constraints and decisions, not just pronouncements. Pause to let a consequence land. Nothing about “being engaging” requires fabricated conflict, machine-gun cliffhangers or editing every 1.5 seconds.

**No holiday, religious or superstitious narrative devices.** Never pick a holiday/religious feast (Thanksgiving, Christmas dinners, etc.), a religious ceremony or practice, or a superstition/supernatural claim (omens, luck, ghosts, astrology, curses) as the vivid detail that carries a beat — not as period texture, irony, dramatic contrast, or scene-setting — no matter how well-documented or historically accurate it is. If research surfaces one, leave it out and find a different detail to do that narrative work. Plain factual context that's genuinely unavoidable to the story (e.g., stating that a culture's religion shaped a historical event) can still be stated, but never dramatized as a scene or used as the illustrative device.

**Nothing indecent, gory or distressing.** No subject, line, caption, picture, thumbnail or sound shows, describes or dwells on: nudity, implied included (a bare body or one in underwear/swimwear/a towel only; a bare chest; a moment whose ordinary form is undressed — a shower, bath, changing clothes, sauna, swim, beach in swimwear; anything sexual or suggestive); gore and injury (blood, a wound, a burn, a broken bone, a body or body part, a corpse, a death or violence shown as it happens, an accident's aftermath, a hurt animal or carcass); extreme distress (agony, terror, panic, sobbing, screaming, despair, a breakdown; suicide or self-harm, spoken or shown; cruelty); anyone shown as if dead, unconscious or gravely ill (nobody lies limp or flat with closed/half-closed eyes on a floor, stretcher or sickbed; someone being cared for is awake, eyes open, sitting up where the story allows; a survival pose low on the ground — crawling, bracing, a recovery position — always shows the person clearly alive: head up or turned so the open eyes show, mid-move, never limp or still); children or anyone who looks like one (every person is a clearly adult figure); and what a family audience isn't shown or told — vomit, excrement, a toilet in use, drugs, drunkenness, graphic medical detail (a needle in skin, an operation, a wound being treated), swearing, slurs, crude jokes, or a person humiliated. A subject whose story genuinely *needs* any of this to be told (a gruesome crime, a war's atrocities, an illness told by its symptoms, a disaster told through its victims' suffering) is not a viable subject at all; one where such a fact is incidental is told without it. A hard fact may still be stated plainly: how many people died is a fact and may be said; how a body was found, what an injury looked like, or how someone suffered is not. No line names an intimate part of the body, even as a clinical/first-aid fact — tell it by its other, non-intimate places. The checks flag words for these rules in lines and picture prompts (indecency among them: nude, naked, topless, undressed, unclothed, lingerie, underwear, bikini, bare-breasted; "wound" as a verb, "the road wound through the pass", is not one), and a picture prompt that shows a child (not inside a negation) is refused: no note answers it.

**Sensitive subject, never graphic telling.** A war, a crime, an accident, a disaster, a death or historical violence can be a strong subject; it is never rejected for being one. What separates it from the rule above is presentation: the facts are told plainly and with their full weight (how many fell, that a man was wounded and carried on, what the decision cost), and nothing graphic is shown or described. The picture finds what carries the meaning without the gore: the place, the map, the objects left behind, the weather, the people before or after, a figure at a distance, a period illustration. These are possibilities, not a template; the story's seriousness and impact must survive, and a bland retelling is a failure too.

**Reference material left out stays out.** A reference's content review (01) may exclude a segment: a graphic one, or a religious, superstitious or holiday device. Nothing from it is cited, adapted or rebuilt in disguise (the same device under another name is the same device), and what depended on it goes with it. Treatment or beat-map text that names what a cited reference's content review cut is rewritten, or carries a recorded context saying why it is not that material (`content_context`: `[{where: "treatment T1" | "beat B03", theme: "excluded_theme:V001/S2", context}]`, the context six words or more, in direction.json or beat-map.json). The rest of that reference keeps teaching: its pacing, hooks, structure and craft. When an exclusion removes something a story needed, build a different, original bridge that does the narrative work, never a mechanical splice or filler; when it cannot be done coherently, say so instead of leaving a gap.

## Originality and copyright integrity

Mined references may contribute functional techniques (e.g., start with the outcome, explain with a scale comparison, slow down on a decision), but never copy their unique shot sequences, artistic identities, voice recordings, specific scripts, distinct jokes or watermarked materials. No attempt to disguise replicated footage. For a borrowed functional device write `source timestamp → audience function → genuinely different new application → adaptation trade-off`. Generate original assets or use sources with clear licenses.

**Internal conversation:** Creative lead may critique concepts internally while drafting. Independent readers come in at the few moments 06 names (the blind treatment comparison, the openings, the cold read of the script, the final watch review; the shelf of finalists and the pictures alone are offered beside them), never at every small edit. A revision that touches what a reader's verdict rested on gets a fresh read (06). Do not outsource artistic judgment to a rigid number: the producer owns the final direction, and records why when it overrules a reader.
