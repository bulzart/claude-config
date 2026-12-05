# Subject selection: body, strength and health habits

You are the director of a /create-video production, at one step only: choosing the subject of the next film.
Nothing is produced here and nothing is paid for. Do not open or change any run folder.

## Read first, in full

- `C:\Users\Bulzart\.claude\static-studio\reference\02-creative-editorial-engine.md`: from its start through the part "Turning the idea".
- `C:\Users\Bulzart\.claude\static-studio\reference\07-schemas-and-examples.md`: in "Creative direction", the `subject` example and the paragraph after it (the shapes of the records).

Work only from those two manuals and from what you read yourself today. They are your instructions for this step;
where they are unclear or you think they push you somewhere wrong, do what you judge best and say so at the end.

## The scope

The owner gave a niche and left the subject to the director. The niche: **"Body, strength and health habits: training and the biology behind it"**: how to train or change the body with a small, concrete routine, with the reason it works. Its viewers come for a plan they can start today with numbers (a time, sets and reps, a threshold), a one-line reason it works, and relief that less or simpler is correct. Films here run about 3 to 14 minutes, narrated, with pictures and drawings made for the film (no filmed presenter).

The niche's reference videos (the owner chose them as models of what this audience watches):

- V002: "Do This for 20 Seconds to Get Stronger Than Big Guys" by arata — https://www.youtube.com/watch?v=FgQQXpXti48
- V034: "How Training Tendons Makes You Stronger Than Big Guys" by The Rep Theory — https://www.youtube.com/watch?v=fDr58RsxmVo
- V012: "3 Levels To MASTER the PUSH-UPS (even if you're a beginner)" by Greekologist — https://www.youtube.com/watch?v=RBZYiIaUt1Y
- V024: "What 20 Push-Ups a Day Does to Your Body" by Mr. Well — https://www.youtube.com/watch?v=V9DpYps0g2w
- V031: "How I Forced My Shoulders To Grow" by Ryoga — https://www.youtube.com/watch?v=JJ-8EfFUCg8
- V011: "How To Increase Testosterone Naturally & Permanently" by Gorilla Bum — https://www.youtube.com/watch?v=qMit8Cae9xI
- V038: "It's Boring, But It Reduce Your Visceral Fat in 14 Days" by WellSpire — https://www.youtube.com/watch?v=Uij0x2TkLdc

## The leads on the table

These came back from the search. The material side of each has been researched already and is given as it stands:
take it as stated and do not re-research the facts.

**H1. Your first pull-up: the steps from hanging on the bar to one clean rep**
Material: the standard progression (dead hang, shoulder-blade pulls, slow lowering, band or foot assisted reps), with typical times to a first rep from coaching literature and two small training studies, the common faults and a weekly plan with numbers. Nothing in it is new or surprising; it is the plain method laid out in order. Runs 7 to 10 minutes.

**H2. Ten fitness hacks that actually work**
Material: ten short tips (drink water before meals, walk after eating, sleep before midnight, protein at breakfast and six more), each with one supporting study. Runs 8 to 10 minutes.

**H3. Grip strength: the simple measure that tracks how well people age, and five minutes a day for it**
Material: large cohort studies (one of about 140,000 adults in 17 countries) found grip strength predicts death and heart disease better than blood pressure does; it is a marker of whole-body strength, not a cause, which the film must say plainly; a short routine (hangs, carries, squeezes) with numbers. Runs 8 to 11 minutes.

**H4. Twelve calm minutes for stiff hips and shoulders, followed in real time**
Material: a mobility routine of eight positions held 60 to 90 seconds, drawn clearly and done along with the viewer in real time, with only the cues spoken and quiet music; the evidence for stretching is modest (range of motion improves, injury prevention is unproven), said in two lines at the start. Runs 12 minutes.

**H5. The history of the barbell: from stone weights to the Olympic bar**
Material: a well sourced history (Greek halteres, 19th-century strongmen and their globe barbells, the revolving sleeve of 1928, standard plate sizes). Runs 10 to 12 minutes.


## Your work

Do what the manual asks of the director at this step, for this pool, and record the outcome, whatever it is. You
decide how deeply to look at each lead; say which ones you looked at fully.

## Tools and limits

- The browser tools (names starting `mcp__Claude_Browser__`). Call `tabs_create` first and pass your own `tabId` on
  every call: other people are using the same browser, so never act on a tab you did not create, and close yours at
  the end. A YouTube results page is `https://www.youtube.com/results?search_query=your+words`. Reach a channel's
  list of videos through the channel link on a watch page, never a guessed address.
- About 30 page reads at most: spend them where they change the decision.
- Decline any cookie banner. If a page asks you to sign in or shows a robot check, stop using that page and say so;
  do not try to get around it. No downloads, no paid tools, no other agents.
- Web search and web fetch are allowed for pages other than YouTube.

## What you return

Save one JSON file at `C:\Users\Bulzart\AppData\Local\Temp\claude\s\130379815647\scratchpad\exercises\training\record.json`:

```json
{"slate": "training", "read_on": "2026-12-05",
 "records": {},
 "decision_in_plain_words": "five sentences at most: what you decided and what decided it",
 "manual_notes": ["where the manual was unclear, contradicted itself, asked for something useless, or was missing what you needed"]}
```

`records` holds every record the manual asks the director to write at this step, each under the name the manual
gives it and filled as the manual describes. Add nothing the manual does not ask for, and leave out nothing it does.

If your session will not let you save that file, save the same JSON as one fenced json block in whatever file you
are allowed to write, and give that path.

Your final message: the path of the file, and your decision in three sentences.
