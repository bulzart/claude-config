# 02 — Editorial invention engine: long-form YouTube with intelligence and personality

## What exceptional content means here

A video is exceptional when a stranger is glad they clicked, stays because they want to, follows it without effort, and tells someone about it afterwards. That is decided mostly before production, by five things this manual and 10 work on in turn: material found by looking harder than the other videos on the subject did; an idea that gives the film a shape of its own; a path on which each step makes the viewer want the next; moments that land because they were prepared and staged; and words and pictures a person enjoys, as from a friend who knows the subject and likes it. Depth and enjoyment pull the same way: a viewer who is enjoying themselves takes in more.

Niches differ in density, humour and narrator distance, and subjects inside one niche differ again. So nothing in this manual is a recipe. **Each method below is a possibility, to be used where the subject invites it and left alone where it does not**; none is a required structure, and no check asks for one. What the result is never allowed to be: a ten-minute encyclopedia paraphrase, a documentary of fake suspense, a row of image prompts read aloud, a bare list of tips with nothing carrying it (a counted list done well is a form some audiences reward), a pitch, or a school assignment.

The user chooses a **niche**, not a forced title or story form. The writer has creative discretion over a *new* subject and angle inside it ("Finding the subject" below). For the chosen subject, explore the range of ways it could be told before choosing, and write down as many **substantively different** approaches as it genuinely allows (there is no number to fill, and nothing counts them): contrast perspective (insider vs bystander), scale (one decision vs whole system), structure (event chronology vs consequence-first; explain then do vs do then explain), voice (practical guide vs intimate inquiry), and visualization (diagram-led vs artifact-led). The form this audience already rewards, done better, is one of them and may be the right one: no approach is asked to break with the references (the test is "Turning the idea": better for the viewer, never different). Reject near-identical variants where only a person/date/location changed: five battles told the same way are one approach, not five. Record them in `40-plans/video-NN/direction.json` → `approaches` (10, 07): each one's `pitch`, its `strongest_case` and its `long_form_risk`. Then `chosen_approach` and its `why`: in your own words, what else was weighed and why this one is better for the viewer. Among the ways weighed is always the plain one, this subject's strongest single story told whole; an approach that needs separate events, cases or sources joined to carry the video is weighed against that one and against another subject. The comparison is the reasoning, not a score. Rank **not by mathematical virality scores** but by what its leading pull asks for ("Where the pull lies": for an inquiry, a genuine open question; for a how-to, how surely and how soon the viewer can use it; for a marvel, how much there is to look at; for a life or a place, how good the company is), and then by richness of evidence, how long it genuinely runs when told well, what it means for people, visual potential, unique viewpoint, feasibility and an ending that is earned.

No title, hook or narrator performance can save a premise with only three minutes of substance. If research finds no depth, return to topic exploration *before recording*. A premise is a working guess until the script is written ("Is this still the video?" below): the director serves the viewer, never an earlier decision. Never add invented “facts,” pointless facts, filler, machine-gun rhetorical questions or theatrical fake stakes to reach the duration.

**Comprehension without simplification.** A first-time viewer should always know who matters, what is happening and why it matters, while the film keeps its complexity, wit and surprises. Confusion is a cause to find (a name never set up, too much at once, a payoff too far from its set-up, a picture that shows something else), not a reason to explain everything; a mystery the viewer wants solved is a promise, and stays (03 "What the viewer knows at each turn").

## Where the pull lies

Before a subject is weighed, know what a viewer would get from it, in its own terms. Subjects pull in different
ways, and the first mistake is to force one kind of pull onto all of them. Some kinds, as examples and not a list to
choose from:

- **something finally understood:** why the tide comes twice a day; how a zip closes; why bread rises;
- **a skill or a use gained:** a knife sharpened so that it stays sharp; how to read a weather map;
- **a marvel looked at closely:** what is inside a mechanical watch; how a web holds a raindrop;
- **a world entered:** a night at a fish market; a day in a medieval kitchen;
- **a life or a thing followed through time:** one coin from the mint to the hoard; a river from spring to sea;
- **a what-if followed honestly:** a year of rain, worked out from what is known;
- **a process watched:** glass blown; a bridge span floated into place;
- **a problem and how people beat it; a mystery and how far it has been solved;**
- **a true absurdity enjoyed:** what somebody once solemnly wrote down;
- **a belief upset:** the bird on every pavement is not a wild bird.

The order means nothing, and no kind is the model for the others: in particular, a subject is not stronger for
having a belief to overturn, and most good ones have none. Most good subjects have more than one pull, and one of
them leads. Name it in a sentence, as what the viewer gets ("after this you can sharpen any knife in the house";
"eleven minutes inside a machine you own and have never seen"; "you will never look at a pigeon the same way"). The
leading pull decides most of what follows: what the research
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

## Who wants it, and how we know (appetite)

A subject can be true, deep and well made, and still be a film nobody chooses. The material is half of the question.
The other half is whether a real person, scrolling past a hundred other videos, would pick this one and be glad they
did. That half is reasoned from evidence too, and it is the half a director most easily fools itself about, because
it is always interested in the subject it has just researched.

**What counts as evidence, and what does not.** Evidence is what real viewers did or said: which videos they chose
when offered, in what numbers beside what that channel usually gets; what they are still finding years later; what
they thank for, ask for and complain about in comments; the questions they type. It is found wherever those
viewers are: on the platform first, and also in forums, in what a search box suggests, in what sells and what the
press keeps returning to. Not evidence: the director's own
interest; a simulated reader's click (the shelf, a paper cut: 06); several of our own agents agreeing; how hard the
research was; and the fact that nothing exists on the subject. Each of those is a reason to look, never a result.

**Start with the references: they are proof, not only models.** The owner chose them because they travelled. Once
the niche is locked, read each member's public standing in the browser (`static_core.py public-figures --run "RUN"`
lists their watch pages and shows what is on record, with the sums done): its views and date, its channel's size,
and, from the channel's own list of videos (follow the channel link on the watch page, never a guessed address;
where the page is gone, a search for the channel's exact name is following, not guessing), what
that channel usually gets (the middle of its latest uploads, leaving out those too young to have settled; say how
many and how old. An older video is set beside what its channel got around its own time, read from the uploads
next to it on the list, never beside this month's; where that cannot be read, say it is measured against today's
usual and count it as above or below by an amount not known. A channel that uploads daily, is only weeks old, has only a
handful of videos, or changed its subject has no simple "usual":
say so, and say what the video is measured against instead). Write the rows in
`20-analysis/audience/public-figures.json` (07), label `[M]`, with the day they were read; a page that cannot be
read gets `unread` with what was tried. Nothing in the studio fetches these: they are read as a person reads them.
Then write what they show in `20-analysis/audience/appetite-notes.md`, once for the niche:

- *What this audience chose.* Which references stand far above their own channel's usual, and what those share that
  the others lack: the subject, the promise, the picture, the question in the title.
- *What the same audience passed over.* On each channel's list, the videos that fell far below its usual teach as
  much as the ones that flew: the same maker, the same craft, the same subscribers, and a subject or a promise people
  did not pick. (A sequel at a tenth of the original says the promise was the event, not the series.) Lean on
  this only where the same followers were clearly offered both kinds. Where a channel's whole list but its one hit
  sits in the hundreds, hardly any of it was shown to anyone and its "passed over" says almost nothing: read
  several such one-hit references together, as one pattern across channels that do not know each other.
- *What it has never been offered.* Promises of the kind it chose that nobody on these channels has made. This is
  where an opportunity no popular video has demonstrated lives: not in "what the references don't do", which is
  endless, but in what the evidence says this audience wants and has not been given.

Look at each reference's title and thumbnail together, as the viewer met them (the thumbnails are in the references
folder): what is promised, what is shown, what is held back, and which packages travelled furthest. A package read
by its title alone, because the picture was not seen, is said to be that.

**The viewer paragraph** (the owner, 2026-12-09). With the appetite notes, write once for the locked niche
`20-analysis/audience/viewer-<niche id>.md` (`viewer-N1.md`): about 350 words (the owner, 2026-12-09) in a few short
paragraphs, in a viewer's terms, saying who watches videos of this kind and what they come for, what they have watched many times (what will
feel familiar to them), what they thank a video for, and what makes them leave, complain or stop trusting one. Draw
it from the profile's first section, its "Audience expectations", "The bar to beat" and "Keep in mind", the
appetite notes and the comments. It never holds a reference's name, title, channel or time, a length, a pace or
any other number, a technique given as an instruction, anything of this video's subject or plan, or the house
rules. Every blind reader is given it (06), so that they judge as one of this niche's viewers: it says who they
are, never what the film intends. A run without it gives its readers none, and nothing is refused.

**Reading a figure.** A view count is the easiest number in the world to misread. Read each one:

- *Against its own channel, never against another channel's raw count.* A video at six times its channel's usual
  travelled on its subject and its package. The same count on a channel ten times the size is an ordinary day.
- *With its age.* Views a day, and where the video is in its life: a week-old one is still climbing; an old one still
  found every day has a long life, which is what appetite for a skill or a lasting question usually looks like (many
  modest videos that never stop being watched, rather than one giant).
- *With what drew it.* The subject; the package (title and picture); a format or a series; the maker's fame; a news
  moment; a collaboration; a Short (never compared with a long video). Only the first two carry over to our film. A
  channel that is itself the draw proves little about its subjects.
- *With its honesty.* A title and picture that promise what the video does not give can draw millions. That is
  evidence for the pull of the promise and against the telling, never for both. The comments say which (thanks and
  lines quoted back, or complaints and "saved you ten minutes"), and so does whether the channel's next videos held.
- *As one case.* One outlier is an anecdote. The same promise succeeding on several small channels that do not know
  each other is a pattern. Channels copying one title in the same weeks are one wave, not separate cases: count
  the first, read the falling line of the copies as the shelf filling up, and ask whether the wanting will outlast
  the wave by the time our film exists.
- *In its season.* A figure made in a subject's season (heat in July, snow in January, an anniversary, a news week)
  says less outside it. Say when our film would come out and whether the wanting is seasonal.
- *For whether it was really offered.* A video that got nothing on a channel nobody follows was hardly shown to
  anyone, and says little against its subject. "Offered and passed over" needs an offer that reached people: a
  channel whose other videos travel, or several separate attempts on channels that do. Even then a hit's near-twin
  can fail on its own channel: chance and the platform's push are in every figure, in both directions. A dozen
  look-alike videos on one premise, posted in the same weeks by channels with no reach and seen by almost nobody,
  are neither "nobody tried" nor "tried and passed over": they say nothing about the wanting, and they do say the
  shelf is filling with that form, so ours must not look like one more of them.
- *For what it cannot say.* Views show what was clicked and how widely a video was shown. They never show how much
  of it was watched or whether it was enjoyed, they are not retention, and they do not forecast our film.

**When the search finds nothing.** An empty field is a question with three answers, and they lead to opposite
decisions: nobody has tried it (unknown: look at what is near it for whether anyone would want it); it was tried,
competently, and passed over (evidence against); or the look did not reach (nothing is known yet). "Nobody has made
this" is never, by itself, a reason to make it. A crowded field is no reason to drop a subject either: it proves the
wanting and leaves one question, why a viewer would pick ours from that row. The answer is not always something
new ("Choose a video, not a subject", below).

**When a page cannot be reached.** A page that will not open is an obstacle to work around, never a verdict on the
subject and never a question for the owner. Say plainly that it was not reached (`reached: false`), then read what
can be reached: the questions people ask about it and how often; the threads where they argue about it; what a
search box suggests after its first words; whether books, courses or products on it sell; what the press keeps
coming back to; what this same audience chose nearby (the references' figures already on record). Evidence of that
kind can carry a strong case, and often says more about wanting than one view count does. Then decide yourself: if
what was read makes the case, the subject stands on it, with what remains unknown said in `assumes`; if it does
not, set the subject aside (with what was tried, so a later run can take the look) and choose another. Never guess
what the unread page would have said, and never fill the gap with a simulated reader.

**The standing of a finalist's appetite** is said in one word, as a claim's confidence is
(`candidates[].appetite.standing`):

- `direct`: this subject, or this promise, was offered and chosen: real videos, read, standing well above their own
  channels' usual, for reasons that carry over;
- `ordinary`: it was offered by channels that reach people and landed at about their usual: taken when it comes
  from someone they already follow, neither lifted nor passed over. It shows a subject a channel can carry, and
  does not show one that travels by itself;
- `indirect`: nothing shows people choosing this itself, but what is near it points to it: the same promise on other
  subjects, the neighbouring subject, questions people ask, requests under the references;
- `against`: it was offered competently and passed over;
- `untested`: a look that reached found nothing competent. Unknown;
- `unread`: neither the platform nor anything else that shows wanting could be read (`tried` says what was
  attempted). Nothing is concluded. Read other evidence first ("When a page cannot be reached"); a subject that
  still has nothing read behind it is set aside by the director, not sent to the owner.

One film can stand differently for its subject, its promise, its form and its length (people chose the subject as
a four-minute demonstration; nobody has been shown choosing it at fifteen; they chose the place with a person
standing in it and passed over the narrated explanation): the word is for the film this lead describes, its promise
in its form, and the reading says what was chosen in another shape. Where no word fits, take the nearest and say
the plain case in the reading: the word files the record, the reading is the judgement. A lead set aside before any look was taken is `unread`, with `tried`
saying that no look was taken and why.

A standing describes the evidence and decides nothing. `direct` is not permission: the field may be full, or what drew
those viewers may not carry over. `untested` and `indirect` are not refusal: the strongest films are sometimes the
first of their kind, chosen because everything near them points the same way, and an original idea needs no
look-alike hit to stand on. And no standing is a reason by itself: writing "untested" or "a bet" beside a weak
subject leaves it exactly as weak ("Choose a video, not a subject", below).

**Appetite looks different in different subjects,** and no kind is the model for the others (examples, never
categories): for a skill, people looking for the problem year after year; for a story, the same kind of story
travelling on channels that do not know each other; for a mechanism or a marvel, the "how it works" and "inside it"
videos that outran their channels; for a what-if, the family of premises it belongs to; for something calm, long
lives and comments that say what people use it for; for comedy, a premise or a format that keeps returning. A subject
does not have to overturn a belief, and it does not have to have been a hit already.

**What appetite evidence is for, and what it cannot say** (the owner, 2026-12-07). A reference that drew many times
its channel's usual views shows that its package and its telling worked there, then; it does not show that ours
will, and scouts who agree show nothing about demand. The look is taken to make the film better, not to justify the
choice: what the videos people chose really give them, what viewers still ask for or miss in the comments, what our
promise offers beside the nearest ones, and what would make choosing ours worth it. Its results go into the idea,
the title and picture and the opening. The owner's own channel figures (a screenshot or an export they supply) are
evidence of the same kind and may be filed beside the notes (`20-analysis/audience/`); nothing is fetched from an
API and no figure is invented. No score, threshold, twist or look-alike hit is required of any subject.

## Finding the subject (topic discovery)

Before any approach or treatment, find the strongest video the user's scope allows, and write the reasoning in
`direction.json` → `subject` (07). A weak subject is rarely rescued by production; an ordinary-looking one may hold an
exceptional explanation. Two things decide this together, never one alone: the material (what is true, deep and can
be shown) and the appetite (who wants it, and how we know). Not polish, fame or drama.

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
  measure of watching. And read what this audience has really chosen and passed over (the references' public
  figures and their channels' lists: "Who wants it, and how we know"). Write it in `audience_value`: what this
  audience comes for, and what shows it.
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
- **Leads from both sides.** One mind searching from memory returns what it already half knew, and a search that
  starts only from the research returns what is interesting to research. Widen the search by where leads come
  from, not by how many there are. From the side of the viewer: what this audience has chosen and never been
  offered (the appetite notes); what people really ask and look for; what the viewers of the nearest videos were
  left wanting; the thing in the viewer's own home or street. From the side of the material: what the field has
  found in the last few years; what can be seen and watched happening; what a specialist tells friends at dinner;
  what the existing videos on the scope leave undone. Where the scope is open and the choice matters this much,
  separate scouts with different lenses find what one search does not (`templates/subject-scout-brief.md`; 00 §7):
  as many as the scope needs, at least one of them starting from the viewer's side, and none for a narrow scope or
  an exact topic. Each brief's `{{APPETITE}}` slot takes the appetite notes (or says plainly that they are not
  written yet), and its `{{EXPERIENCE}}` slot the first section of the niche's creative profile, word for word
  (what a video of this niche gives its viewer, and how long these run; never a request for a composite, never
  minutes to fill); its `{{PROFILE}}` slot the profile's path, of which a scout reads only "Keep in mind". Every lead comes back as what the viewer would get ("Where the pull lies"), with a source read,
  who would want it and what shows that, and an honest word on whether the platform was really reached. Scouts that
  agree are one mind agreeing with itself: a lead is confirmed by evidence, never by a count of scouts.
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
  material runs when it is told well, neither stretched nor squeezed. **It is the size of one story told whole:**
  what would be joined to it from another event, case or source to reach a length is not part of its size.
  **The niche's usual length is the goal, and it is met here, at the choice of subject** (the owner, 2026-12-08):
  this niche's viewers are used to videos of about that size and depth (the profile's first section; the length
  lock's references), so the subject to find is one whose own story carries it. One that comes up small gets deeper
  research and a stronger telling first; still small, it gives way to a better subject. Never padding, a slower
  voice, a second story added for size, or a needlessly short video; and a flat stretch in a subject that does
  carry the length is a storytelling problem to solve, not a reason to cut the video short or add another story.
  A length the story sets is the chosen treatment's own (03); a Standard or own length the chosen subject still
  cannot reach goes to the user before a script is written to it.
- **Can we make it?** `feasibility`: whether stills, drawings, maps, shots that move, voice and music can carry it;
  and, for anything the viewer will copy, whether it can be shown exactly (04, "Choosing the instrument").
- **How many.** No fixed number, and no check counts them: research until a strong decision is supported, and
  stop there. A choice with nothing to choose from is usually the first idea that came up, so on an open scope (a
  niche, a subject, an exact topic's angles) weigh genuinely different alternatives, not five versions of one idea,
  and at every finalist ask whether a better subject exists. Leads that are the *same* subject seen twice (two
  scouts' versions of one trouble, a subject and one of its chapters) are one finalist. Leads that are *different*
  events, cases or stories stay separate finalists, each sized alone: joined, they pass any size and make a video
  that is two.
- **Weigh each finalist as a video, while you are still choosing.** A subject is never chosen; a video is. For each
  finalist (the scouts do part of it as they go; the director takes the look for the finalists itself, in the
  browser, which reaches the platform where web search and fetch do not; where even that fails, "When a page cannot
  be reached" says what to read instead):
  - *Look.* Search the platform for the words a viewer would type, in more than one wording (the how-to words and
    the what-if words bring up different shelves). Read what comes up: who made each video and
    when, its figures beside its own channel's usual, how it tells the subject (its angle, its opening, what it
    leaves out), and, under the nearest ones, what the comments thank for, ask for and complain about (where they
    would not load, say so and claim nothing about what viewers say). What those videos leave undone is a lead for
    the idea ("Turning the idea"), which is why the look comes before the choice. A results page, a watch page and
    a channel's list are read as page text; when the text comes back with little more than the player, the page
    has not drawn its lists (a hidden browser pane does this), and the same figures are read from the page's own
    data with the browser's inspection tool or from its accessibility tree. Say which was used. Comments and
    pictures are not in that data: they draw only while the pane is on screen. Bring it on screen first where you
    can (`mcp__ccd_view__show_pane`, pane `preview`); where you cannot, say they were not seen.
  - *Record its appetite* (`candidates[].appetite`, 07): `looked` (where, for which words, and whether the look
    `reached`); `evidence`, one row for each real thing found (`what` it is and `by` whom; its `relation` to this
    video: `same_subject`, `same_promise`, `neighbour`, `question`, or a `reference`; its figures as the page showed
    them, with `channel_usual` or what else they are `measured_against`; how it was `read`: `watched`, its `page`, a
    `listing`, or only a search `summary`, which is a lead and never a reading; the day (`read_on`, on the row or
    once for the whole reading); which way it `points`: `for`,
    `against` or `unclear`; what it `shows` and its `caveat`; its `url` where there is one, so that anyone can open
    it); the `standing` those rows give; the `reading` in words (who wants this, how we know, how far the evidence
    goes); and `why_pass`, the strongest reason a viewer would scroll past it. Rows against are written down like
    rows for. `static_core.py public-figures --run "RUN" --video NN` shows every row with the sums done.
  - *Give it its promise* (`promise` on each finalist; the chosen one's is `selection.promise`): a `working_title`, a
    `thumbnail_idea` (the one picture, in words) and `viewer_expects` (what a person who clicks on those two expects
    to get). Write it looking at the real results page it would appear on, and turn the subject once or twice first
    ("Turning the idea"), so that each finalist is compared at its best and not as a topic heading. A turn that
    needs material nobody has read yet is a lead to research before it is a finalist: read its source, then weigh
    it. For advice, the
    promise is what the viewer will do and understand, never a result in their own body, home or wallet. A title
    that sets two true things side by side so that one seems to cause the other promises that cause: what the
    material does not say, the title may not imply. A subject
    you cannot write an honest, specific promise for is a subject not yet understood.
  An alternative with no promise and no appetite reading was compared as a subject, never as a video: the checks
  refuse an open scope where every alternative was, and name each one that was. Depth follows the decision: a lead
  that falls at the first look gets one results page, its promise and its standing, and that is enough to turn it
  down honestly; the leads the choice lies between get the full look, with the channels' usual read for the rows
  the decision turns on (a row whose channel was not read says `measured_against` what, or that nothing was). Where
  no one word fits a lightly read lead, take the nearest and let the reading say which way its rows lean.
- **What already exists on the chosen one.** `selection.coverage` (07): `exists` (each one: `what`, `by`,
  `how_it_tells_it`; one known only from its title, description and chapters says so there: "not watched"), or `none_found` in a sentence when a look that reached found nothing, or `not_reached` (what
  was tried, and what was read instead) when the place could not be opened, and `this_film_adds`:
  what a viewer who has seen those gets here that they did not get there (the same thing done better counts, when
  you can say what a viewer would notice). The look itself is written once, in the candidate's `appetite.looked`.
  Copy nothing you find; the point is to know where this film stands.
- **Choose a video, not a subject.** A finalist is chosen only when all five of these can be said honestly, in words
  a stranger would accept, with the evidence beside them:
  1. *Someone wants it.* Who, and what they chose or asked for that tells us.
  2. *They would pick it.* The title and the picture say something specific and true, and beside the real videos it
     would sit among there is a reason to click this one.
  3. *The first half minute proves the click right* (10 §4).
  4. *It keeps paying.* The material fills its own size with something in every stretch (its `runtime`, its `payoff`).
  5. *They leave with something the nearest videos did not give them,* or with the same thing done better in a way
     they would notice.
  These are questions, never a score: a finalist strong on four and empty on one is turned again (another angle,
  another promise) or dropped, not averaged. What usually makes one weak: it is **generic** (its title would fit a
  hundred videos and its promise names no viewer); it is **crowded with nothing to add** (the viewer has had this
  promise from bigger channels and ours gives no reason to pick it from the row); it is **ours, not theirs** (fascinating once
  explained, with no reason to click before the explanation); it is **thin**; or its honest title is dull and its
  exciting title is false. How the common cases are weighed, as judgement and never as a table: *wanted and open*
  is the strongest ground there is; *unproven and open* can be the best film of all or nobody's, and rests on
  what is near it (the same promise chosen on other subjects, the question people already ask); *offered and
  passed over* is dropped unless you can show what the earlier videos got wrong in the offer and that people wanted
  the thing itself. *Wanted and crowded* depends on what kind of wanting it is, and the two kinds are weighed
  differently:
  - *An answer* (why, where from, what really happened). One good telling uses the question up for whoever saw it.
    Ours has to give what those left open: the part they skipped, the question their own viewers asked under them,
    the correction, the deeper or closer look.
  - *A want that comes back, or viewers who renew* (a skill to learn, a problem to fix, a routine to follow, a
    thing to make, something to enjoy again). Nobody has "already seen it": new people arrive every week, and many
    who watched the classic are still stuck. A full shelf there is standing demand. The question is not what is new
    but why this one from the row, and the answer has to be visible before the click: who exactly it is for; the
    sticking point it gets them past; a clearer, more complete or more honest way through; a plan they can follow
    and check; a form that shows what was only ever talked through. No surprise, finding or twist is needed for
    that, and none is asked. "Better made" is no answer while it is only our opinion of our own film; it is one as
    soon as you can say what a viewer sees in the title and the picture that tells them so.

  For both, read whether newcomers still travel there: a recent video from a channel of ordinary reach standing
  well above its usual says the door is open; a run of recent ones at or under their usual says the subject now
  carries a channel and no longer lifts one. A subject is never turned down for being plain, familiar or without a
  surprise: only for being unwanted, or for giving no one a reason to choose ours.
- **Write the audience case, for every choice.** `selection.audience_case` (07): `who` wants this video and the
  moment they would choose it; `why_they_click`, in their terms; what that `rests_on` (rows of the chosen subject's
  appetite, or references whose figures were read: at least one thing that was read and points to wanting, which
  may be a question people keep asking or what they chose nearby as well as a video; a row known only from a
  search summary is a lead, and carries nothing until a page behind it is opened); what it `assumes` that is not
  known (with direct evidence, that what drew those viewers carries over to our film; without it, everything the
  neighbours cannot show); and `would_fail_if`, the strongest case against it and what the film does about that.
  Where a near video exists, set ours beside it in `why_they_click`, title against title and reward against reward.
  Where the idea is new, no comparable hit is asked for: say what in the evidence makes the step from what people
  already chose or asked to this film a short one, and why they would take it. That reasoning is the case, and it
  is held to a higher standard than a count would be, not a lower one. The case is asked whatever the standing,
  because figures never prove a choice and a label never excuses one. It has to convince someone who does not care
  about the subject. If you cannot write it without wishing, the finalist is not chosen.
- **Turn a pool down when none deserves a film.** If no finalist clears the five questions, none is produced: a
  subject is never chosen because it was the best of a weak pool, and never because its missing evidence was written
  down. A pool that came back as topic labels (no viewer, no reward, nothing looked at) is not yet a pool: it goes
  back to the search before it is weighed. Say what was turned down and why in `research-notes.md` (and `subject.turned_down` when a direction is
  written later), keep the evidence (the appetite rows of what was set aside, and the best turn found for it, so
  that a later search does not take the same look again), and search again from the other side (from the viewer's side if the first
  search came from the material, or the reverse), not through the same lenses. A second pool that also fails means
  the search was too narrow, not that the scope is empty: widen it inside the scope (other corners of the niche,
  other kinds of pull, other viewers of it) and keep the bar where it is. This is the director's own work from
  start to finish: the owner is not asked to pick among weak ideas, and the bar is never lowered to end the search.
  One case is different. The owner's own exact topic or story is theirs: it is developed at its strongest angle and
  promise, never refused and never held up. If its appetite reads weak or could not be read, the audience case says
  so honestly (the checks hear that as advice there), and the plan they approve and the release sheet say it once,
  in a plain line. Turning a pool down is a result of the work. The expensive mistake is the film nobody chose.
- **Choose in words, on the evidence.** `selection`: the candidate, `why` it is the strongest opportunity in scope, the
  material the choice rests on (`decisive_material`), and what else was weighed and why it lost, in your own words
  (`over_alternatives` holds a reason per candidate when there is one to give; nothing counts or compares the
  entries). Say when it was close. No scores, weights or thresholds, on either side: no
  view count, multiple or share decides anything. Put every reason through
  the swap test: if it would still be true with another candidate's name in it ("it changes how the viewer sees X"), it
  explains nothing. Signs of a shallow choice, to catch in yourself:
  the first plausible search result; fame doing the work; a reference's title repeated without further research; a
  sensational claim preferred over better-supported material; conflict or a climax assumed where the subject offers
  understanding; material that can't fill the length; an empty field read as an opening; a simulated reader's click,
  or scouts agreeing, read as demand; a big channel's raw count read as appetite for its subject; your own interest
  standing in for the viewer's; something new preferred to something wanted done better; a label ("untested", "a
  bet") written where a reason should be; a good subject dropped, or sent to the owner, only because one page would
  not open; a new idea refused only because nobody has made its twin; a plain, familiar subject dropped only
  because it holds no surprise.
- **What it will be clicked for.** The chosen finalist's promise becomes the film's working promise
  (`selection.promise`), revised freely as the film takes shape. It is what the
  treatments, the opening and the readers are held to: the script's cold reader is given the title and says by which
  line the film's offer was clear (06). It binds both ways: when the honest film is not the one the title and the
  picture promise, the package changes or the premise does; a film is never bent to keep a title. And a package is
  one promise: a title that reads as one event over several, or a picture that joins moments that never shared a
  frame, promises a video that does not exist.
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
- **Is this still the video?** (the owner, 2026-12-08) A subject, a promise and a way of telling it are working
  guesses, never commitments to make work. When the research is in (the hunters' `promise_check` and `better_film`)
  and before any approach is written, ask it once, honestly: does the record carry the promised video, as one
  story, at about the depth and size this niche's viewers are used to? What the video would have to join from
  separate events, stretch or invent to keep its promise is the sign to look for. Then, on your own authority:
  keep it; turn it around a stronger find; take another angle or structure; or drop it for a better subject (another
  finalist, or a new look). Write the answer as one paragraph in `30-research/video-NN/research-notes.md`. A subject
  the owner named exactly stays theirs: it is developed as well as it can be, and they are told what was found. A
  pivot inside the scope the owner gave needs no approval; a change of that scope is theirs. Once is enough: this
  is a question asked at the right moment, never a loop.
- **When it changes.** Another subject is another film: everything follows. A new angle on the chosen subject (its own
  description) is another story: the beat map, script and shot plan follow, and the media follow them where they
  changed. A researched value that changes reaches only the beats that carry it, their lines and their shots. A
  corrected source or claim is re-checked where it is used (plan-check names the claims, lines and values), then
  recorded with `direction-lock --research-rechecked`, never rebuilt. The other candidates, the reasons and the research
  notes feed nothing.

`direction-lock`, `plan-check`, `shot-check` and the media gate check that this reasoning exists, is specific, rests on
read sources, keeps the scope and reaches the beat map, the script and the pictures. On the appetite side they check
that the look was taken and said honestly, that a standing claims no more than its rows carry, and that the choice
rests on something that was read (planning rules 8: a direction locked before them hears them as advice, 10 §3).
Whether the subject is worth a viewer's time, whether the audience case convinces, and whether a source deserves
trust, is the director's judgement, not theirs: a record that passes the checks is not thereby a good choice.

## Opening the subject up (research that finds what fascinates)

Summaries of a subject all return the same ten facts, which is why most videos on it are alike. What makes a film
worth a viewer's time is usually one layer further down, and a video cannot be more interesting than what was found
for it. Ways of getting there, to be used as the subject invites:

- **Ask the questions that open this kind of subject.** They differ by kind, and a subject is often two kinds at once:
  - *an origin, a history, a piece of science:* **how does anyone know** (the method is often the best story in the
    subject); who found out, what were they looking for, and what surprised them; the oddest piece of evidence; the
    number that changes the scale, and what it compares to; what is still argued, and by whom; what it was like to be
    there (the place, the object in the hand); what it cost, and for whom; and, where there is one, what most people
    believe that is wrong or only half right, and where that belief started (many good subjects have no such belief,
    and none is needed);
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
- **Ask what the viewers of the nearest videos were left wanting.** Their comments (`audience-notes.md`) name the
  question nobody answered, the part that went too fast, the claim they did not believe, the thing they wished had
  been shown. Each is a hunt, and a film that answers them gives its viewer what the others did not.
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
  many as the subject needs; its `{{APPETITE}}` slot takes the chosen subject's appetite reading and audience case,
  so that the hunt serves the viewer the film was chosen for; its `{{PROFILE}}` slot the niche profile's path, read
  for its "Accuracy traps" and "Keep in mind"). What two of them return independently matters; what one of them alone found is often
  the best thing in the film. Each also returns its `promise_check` and `better_film`: they are the first to see
  whether the record carries the promised video, and what it would have to join, stretch or invent to keep it.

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

**From subject to concept.** A concept is the subject, turned, with its promise: what the film is about, what it
does with that, and what it is clicked for, said so that the three are one thing. Finalists are turned before the
choice and not after it, so that each is compared at its best ("Finding the subject"). Before trusting a concept,
follow its promise all the way down: the title and the picture make an offer; the first half minute proves the click
right (10 §4); every movement pays something toward the offer or beside it; the end gives what was offered and a
little more. A concept that cannot be followed down that line (a title the material cannot open on, a middle that
only delays, an ending that gives less than the picture promised) is not ready, whatever its subject. And original
means that the viewer gets here what the nearest videos did not give them: a better question (often one they typed
under those videos), deeper material, a clearer or closer way of showing it. It never means unfamiliar.

The ideas worth a real comparison become the `approaches` (above). Where a second mind would turn the material
differently, a treatment writer can be asked for an idea before being asked for a treatment (10).

A worked case, as an illustration of the work and not a pattern to copy (a subject named anywhere in this manual
is an example and never a lead: when one turns up in a pool it is weighed like the others, on what is read today,
and earns nothing from having been printed here). First research on the city pigeon returned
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

**A film that mixes grounds is told as one thing** (the owner, 2026-12-07; a film set an imagined night on a road beside two real incidents and one test on one car, and its readers kept losing which was which, however carefully each sentence was hedged). An imagined scenario the viewer lives through, real events and measured findings can share a film, and often make the best ones. What the viewer needs is to know what the film *is* and what they are promised: a scenario they live through (the real cases are what it draws on), an investigation of something that happened (the scenario is an illustration), or real cases set side by side. Decide that early and build the film as that one thing; a disclaimer at the top does not do the work of structure. At each change of ground the viewer learns which they are on from a line the story would say anyway ("that is the made-up part; this next bit happened, in Virginia, in 2022"), in the narrator's own voice, never as a legal caveat and never on every scene: only where it matters to what the viewer takes away. Truth holds at the level of the telling, not only the sentence: a source that supports a line does not make the scene's implication true, a single case or a single test is told as one and not as the rule, and advice the film gives says plainly how far its evidence reaches. Where the boundary matters the beat map may mark each beat's ground (`reality`, `switch_line`; 07), and `plan-check` then lists a change no line announces; an ordinary film marks nothing.

**Several cases in one video are one video, or they are not in it** (the owner, 2026-12-08). Ask of them what a viewer would feel: do they develop one question; does each build on the one before; do they reach a payoff together; or does the second feel like another video starting once the first has ended? A recurring figure, one voice, a motif or a matching look hold a picture together; they do not make two stories one. No number of cases is right or wrong: one story told whole, several that climb, a scenario that draws on many are all open. When they will not join, tell the strongest whole, or choose the subject that carries the video alone.

## Adaptive methodology: creative profiles and episode strategy

There is no fixed formula for how-to, historical, counterfactual, or any other niche. The right creative approach depends on the specific subject, the evidence from the references, and what this particular video is trying to achieve. Discover it; don't assume it.

### Generate a creative profile per niche

After the niches are discovered (01, "Discovering the niches"), generate a **creative profile** for each niche of the map. Store it as `20-analysis/creative-profiles/[niche-slug].md`. The locked niche's profile is written **before any subject is looked for** (the command's order of the creative work): its first section, below, is what every scout is given and what a subject is weighed against. This is a diagnostic summary—not a template—covering what appears to work for that audience and format, what weaknesses the references show, and what creative territory remains unexplored.

Each profile should capture, with reference IDs and timestamps:

- **What this niche gives its viewer** (first, a short paragraph in your own words, from the cards' `story_form` and `viewer_experience` and the cohort's own measures): what a viewer comes to live through or to get; what carries them from the first second to the last; what builds up as it goes; what makes a video of it feel complete; how much of it they are used to getting (the depth and the usual length of its videos); how the best ones reward the click in their opening, how the narrator sounds as a person, what keeps each stretch moving and what makes them a pleasure to watch. For each, **why it works** on this audience, and whether it is central to the niche or one channel's habit. This is the experience a subject is chosen to deliver and a treatment is asked to equal or better: a purpose to understand, never a script to copy, and never carried over to another niche.
- **Audience expectations and viewing purpose:** what viewers likely arrive wanting, and whether references meet or deliberately subvert that.
- **Storytelling mechanisms** that appear to sustain interest—curiosity development, revelation timing, emotional movement, information density (in a how-to: when the viewer is first asked to do something, how a step is shown so that it can be copied, how a caution is given). Label each `[I]` (plausible inference) unless confirmed by actual analytics `[M]`.
- **Emotional and intellectual register:** how humor, tension, awe, curiosity, reflection, and warmth appear—and whether they feel earned or manufactured.
- **Narrator personality:** what voice characteristics appear to suit this audience and why.
- **Visual and cinematic language:** what the references accomplish visually, and where they fall short.
- **Pacing and breathing room:** where references slow down and speed up, and whether the rhythm appears intentional.
- **Open appetite:** what this audience has shown it wants and has not been given, or has been given badly, with what shows it (the references' public figures and their channels' lists, read as "Who wants it, and how we know" says; `[M]` for a figure, `[I]` for what is read into it). What the references merely don't do is not a gap until something shows a viewer would want it.
- **What to avoid copying:** distinctive aesthetic choices, structural devices, or voice identities that belong to those creators.
- **How picture, voice and sound work together** in these videos, from their watch sheets and measurements (`av-profile`, and `sound-profile` for the music's share and level under the voice, its moves, the silences and the mastering, 01): the rhythm of cuts against sentences, where the voice lifts or settles, where music sits, what each does when the story turns. Label measured `[O]` and inferred `[I]`; note what makes them enjoyable, not only what they contain.
- **The shape of a video here** (from the cards' `structure_map`, `opening_anatomy` and `ending_anatomy`): where the minutes go, when the first reward lands and the viewer is oriented, how long the context is held back, how the best ones end and how long after their last payoff. Give the members' own figures side by side, and where they disagree say so: it is the range a new video works within, never a template.
- **Technique catalogue**, grouped by the cards' device categories (`opening`, `carrying`, `explanation`, `emotion`, `humour`, `picture`, `sound`, `pacing`, `ending`, `promise`; from `transferable_devices`, `plants_and_payoffs`, `writing_craft`, `explanation_craft`, `visual_inventory`): each technique in one or two lines with the references and times it is seen at, what it does for this viewer, and how a new video could use it differently. Merge a technique seen in several members into one entry with all its sources; leave out what only one video does unless it is the best thing in it. A category the niche never uses says so.
- **The bar to beat** (from `bar_to_beat`, `creative_strengths` and `weaknesses_or_tradeoffs`): the best thing each strong member does, which a new video must match or better, and the stretches where these videos lose the viewer, with what a better video would do there.
- **Accuracy traps** (from `research_and_accuracy`): the kinds of error these videos make (a figure on screen that disagrees with the voice, a misnamed person, a picture from the wrong place or period, an unsupported study claim), so that a new video's research and pictures watch for them.
- **Keep in mind** (last, at most ten lines): what a scout, a treatment writer or the director must not forget when making a new video for this audience, each line pointing to the section above that holds its evidence.

**How long, and how it is read.** The profile is the one niche-wide digest the planning agents read instead of the cards, so it holds what they need to decide and nothing they would only skim: usually 2,500 to 4,500 words, under the headings above, in that order. Its first section stays one short paragraph, because it is handed word for word to every scout and treatment writer. Every claim points to its evidence by reference and time (`V023 12:54`) instead of copying the card, so an agent that needs more opens the card at that place. Nothing is repeated between sections, between profiles or from the niche synthesis: the synthesis compares the niches with each other, while the profile looks inside one.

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
- What it keeps from the form this audience already rewards, what it changes, and what the viewer gains from each (`distinct_from_references`: distinct is never the aim by itself).

A quiet, reflective video can be exceptional. So can a playful, energetic one. Humour, tension, an emotional beat or a question to the viewer belong where this material offers them, and nowhere because a format expects them.

The strategy then becomes the **audiovisual treatments** (as many as genuinely differ; the record takes two to four): narrator, writing voice, pacing, visual language, sound and how picture and voice relate, decided together and tried in sample moments. A blind read compares them, the director decides, and `direction-lock` fixes the choice before the script is written. How is in **10-creative-direction.md**; it is the creative director's manual, and the script stage (03) and the visual and voice stages (04, 05) work from what it locks.

## Research that supports creativity without turning into a hard documentary

For factual work, obtain primary and credible secondary sources independent of reference videos. `30-research/video-NN/sources.md` has one `### S1.` entry per source with URL/title, author/issuer, publication or revision date, primary or secondary, `- Access:` (read, indirect or snippet: how much of it was actually read), precise claims supported, counterevidence and verification status. `claims.json` lists consequential dates, numbers, quotes, geographic claims, causal assertions, dangerous instructions and contested conclusions with source IDs, confidence (confirmed, likely, disputed or legend: "Finding the subject") and the script lines that say them (`line_refs`). Cite internally in planning; final narration can flow naturally without reading footnotes aloud. `plan-check` lists `numbers_without_claim`: lines that state a date, count or distance and are tied to no claim. Each consequential one gets a claim, verified, before the part that holds it is recorded, because a wrong number found later costs a re-record. A trivial one (a count of sides, the narrator's premise) needs none. If evidence is disputed, narrate the dispute honestly, with distinct perspectives when relevant. For nonfactual/fictional stories, label the genre and keep scene logic consistent; do not falsely imply documentation. What the research looks for beyond what is true (the people, the method, the scene two levels down) is in "Opening the subject up" above.

**Voice and humanism:** Narration is written for *listening*, not silently reading. Use varied sentence length and light, well-placed conversational language. A single vivid detail can do the work of several abstract paragraphs. Use “we” sparingly and “you” only when it genuinely engages the viewer (in a how-to that is most lines). Personal warmth may be inquisitive, dry, playful or reflective; never one relentless hyped-up sales pitch. Let characters have constraints and decisions, not just pronouncements. Pause to let a consequence land. Nothing about “being engaging” requires fabricated conflict, machine-gun cliffhangers or editing every 1.5 seconds.

**No holiday, religious or superstitious narrative devices.** Never pick a holiday/religious feast (Thanksgiving, Christmas dinners, etc.), a religious ceremony or practice, or a superstition/supernatural claim (omens, luck, ghosts, astrology, curses) as the vivid detail that carries a beat — not as period texture, irony, dramatic contrast, or scene-setting — no matter how well-documented or historically accurate it is. If research surfaces one, leave it out and find a different detail to do that narrative work. Plain factual context that's genuinely unavoidable to the story (e.g., stating that a culture's religion shaped a historical event) can still be stated, but never dramatized as a scene or used as the illustrative device.

**No deities, ever (the owner, 2026-12-10).** No god or goddess of any religion or mythology is named, quoted, shown, drawn or written anywhere in a film: not in a line, a quotation, an inscription, an oath or a boast, and not as a figure, statue or image in a still, a take, a drawing or the thumbnail. This is stricter than the rule above: there is no "plain fact" or "it is only a quotation" exception. When a source's words name one, use the part that does not (the 447 gate inscription in the Byzantium film: "strong walls, put up in triumph, in less than two months", never its line about Pallas), or tell it in other words; a detail that cannot be told without one is not this film's detail. Where it stops: a planet, a month, a weekday or a place named after a god (Venus, March, Thursday, Athens) is not a deity; a church, a cleric or a crusade said plainly as history stays under the rule above (the owner kept all three in that film).

**Nothing indecent, gory or distressing.** No subject, line, caption, picture, thumbnail or sound shows, describes or dwells on: nudity, implied included (a bare body or one in underwear/swimwear/a towel only; a bare chest; a moment whose ordinary form is undressed — a shower, bath, changing clothes, sauna, swim, beach in swimwear; anything sexual or suggestive); gore and injury (blood, a wound, a burn, a broken bone, a body or body part, a corpse, a death or violence shown as it happens, an accident's aftermath, a hurt animal or carcass); extreme distress (agony, terror, panic, sobbing, screaming, despair, a breakdown; suicide or self-harm, spoken or shown; cruelty); anyone shown as if dead, unconscious or gravely ill (nobody lies limp or flat with closed/half-closed eyes on a floor, stretcher or sickbed; someone being cared for is awake, eyes open, sitting up where the story allows; a survival pose low on the ground — crawling, bracing, a recovery position — always shows the person clearly alive: head up or turned so the open eyes show, mid-move, never limp or still); children or anyone who looks like one (every person is a clearly adult figure); and what a family audience isn't shown or told — vomit, excrement, a toilet in use, drugs, drunkenness, graphic medical detail (a needle in skin, an operation, a wound being treated), swearing, slurs, crude jokes, or a person humiliated. A subject whose story genuinely *needs* any of this to be told (a gruesome crime, a war's atrocities, an illness told by its symptoms, a disaster told through its victims' suffering) is not a viable subject at all; one where such a fact is incidental is told without it. A hard fact may still be stated plainly: how many people died is a fact and may be said; how a body was found, what an injury looked like, or how someone suffered is not. No line names an intimate part of the body, even as a clinical/first-aid fact — tell it by its other, non-intimate places. The checks flag words for these rules in lines and picture prompts (indecency among them: nude, naked, topless, undressed, unclothed, lingerie, underwear, bikini, bare-breasted; "wound" as a verb, "the road wound through the pass", is not one), and a picture prompt that shows a child (not inside a negation) is refused: no note answers it.

**Sensitive subject, never graphic telling.** A war, a crime, an accident, a disaster, a death or historical violence can be a strong subject; it is never rejected for being one. What separates it from the rule above is presentation: the facts are told plainly and with their full weight (how many fell, that a man was wounded and carried on, what the decision cost), and nothing graphic is shown or described. The picture finds what carries the meaning without the gore: the place, the map, the objects left behind, the weather, the people before or after, a figure at a distance, a period illustration. These are possibilities, not a template; the story's seriousness and impact must survive, and a bland retelling is a failure too.

**Reference material left out stays out.** A reference's content review (01) may exclude a segment: a graphic one, or a religious, superstitious or holiday device. Nothing from it is cited, adapted or rebuilt in disguise (the same device under another name is the same device), and what depended on it goes with it. Treatment or beat-map text that names what a cited reference's content review cut is rewritten, or carries a recorded context saying why it is not that material (`content_context`: `[{where: "treatment T1" | "beat B03", theme: "excluded_theme:V001/S2", context}]`, the context six words or more, in direction.json or beat-map.json). The rest of that reference keeps teaching: its pacing, hooks, structure and craft. When an exclusion removes something a story needed, build a different, original bridge that does the narrative work, never a mechanical splice or filler; when it cannot be done coherently, say so instead of leaving a gap.

## Originality and copyright integrity

Mined references may contribute functional techniques (e.g., start with the outcome, explain with a scale comparison, slow down on a decision), but never copy their unique shot sequences, artistic identities, voice recordings, specific scripts, distinct jokes or watermarked materials. No attempt to disguise replicated footage. For a borrowed functional device write `source timestamp → audience function → genuinely different new application → adaptation trade-off`. Generate original assets or use sources with clear licenses.

**Internal conversation:** Creative lead may critique concepts internally while drafting. Independent readers come in at the few moments 06 names (the blind treatment comparison, the openings, the cold read of the script, the final watch review; the shelf of finalists and the pictures alone are offered beside them), never at every small edit. A revision that touches what a reader's verdict rested on gets a fresh read (06). Do not outsource artistic judgment to a rigid number: the producer owns the final direction, and records why when it overrules a reader.
