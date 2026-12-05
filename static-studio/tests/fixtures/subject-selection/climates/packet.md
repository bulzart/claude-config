# Subject selection: how people and places beat harsh climates

You are the director of a /create-video production, at one step only: choosing the subject of the next film.
Nothing is produced here and nothing is paid for. Do not open or change any run folder.

## Read first, in full

- `C:\Users\Bulzart\.claude\static-studio\reference\02-creative-editorial-engine.md`: from its start through the part "Turning the idea".
- `C:\Users\Bulzart\.claude\static-studio\reference\07-schemas-and-examples.md`: in "Creative direction", the `subject` example and the paragraph after it (the shapes of the records).

Work only from those two manuals and from what you read yourself today. They are your instructions for this step;
where they are unclear or you think they push you somewhere wrong, do what you judge best and say so at the end.

## The scope

The owner gave a niche and left the subject to the director. The niche: **"How people and places beat harsh climates: the engineering of heat, water and cold"**: the counter-intuitive physics and engineering of living where nature says no, each fix creating the next problem. Its viewers come for the pleasure of finally understanding a mechanism, and a model small enough to explain to someone else. Films here run about 9 to 17 minutes, narrated, with pictures and drawings made for the film.

The niche's reference videos (the owner chose them as models of what this audience watches):

- V013: "How Ancient Egyptians Survived 50°C Heat Without Air Conditioning" by GRENY — https://www.youtube.com/watch?v=lC4HeSA5bwU
- V020: "Why Desert People Wear More Clothes in Extreme Heat" by inkly — https://www.youtube.com/watch?v=4vAlEh9RN5Y
- V010: "How a Country With Zero Rivers Drinks Water (Saudi Arabia)" by GoDocs — https://www.youtube.com/watch?v=fRQL6LEjwFg
- V015: "Absolute Zero: 100 Hours Survival in a Frozen City" by Headlamp Guy — https://www.youtube.com/watch?v=oxj91T7Li34

## The leads on the table

These came back from the search. The material side of each has been researched already and is given as it stands:
take it as stated and do not re-research the facts.

**C1. How a city keeps its water running at minus 50: pipes above the ground, mains that are never allowed to stop, houses on stilts**
Material: in cities built on permafrost (Yakutsk, Norilsk) a buried pipe would thaw the ground and sink, and a still pipe freezes in hours, so water and heat travel together above ground in insulated boxes, water is kept moving in loops, and buildings stand on piles with an air gap so their own warmth does not melt what holds them up; each fix causes the next problem. From engineering papers and city utility documents. Runs 10 to 13 minutes.

**C2. How air conditioning works**
Material: the refrigeration cycle (compressor, condenser, expansion valve, evaporator), why it dries the air, and a short history from 1902, from textbooks and manufacturer explainers. Runs 9 to 11 minutes.

**C3. Making ice in the desert 2,400 years ago: the Persian ice house**
Material: the yakhchal: shallow channels shaded by a wall, night-sky radiation freezing the water, a domed store of thick insulating mortar with a deep pit, cooled by wind catchers and underground canals. From archaeology and building-physics papers. Runs 9 to 12 minutes.

**C4. The building that cools itself like a termite mound**
Material: an office block in Harare (1996) uses night air, heavy masonry and chimneys in place of most air conditioning, inspired by termite mounds; later research found the mounds do not work the way the architects believed, which the film would have to tell. From the engineers' papers and the later biology. Runs 9 to 12 minutes.

**C5. Drinking the fog: the nets that pull water out of the air in the driest places on Earth**
Material: mesh panels on ridges in Chile, Peru and Morocco collect fog droplets, a few litres per square metre on a good day; where it works and why most projects were abandoned (upkeep, wind damage, who owns the water). From field studies and project reports. Runs 9 to 11 minutes.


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

Save one JSON file at `C:\Users\Bulzart\AppData\Local\Temp\claude\s\130379815647\scratchpad\exercises\climates\record.json`:

```json
{"slate": "climates", "read_on": "2026-12-05",
 "records": {},
 "decision_in_plain_words": "five sentences at most: what you decided and what decided it",
 "manual_notes": ["where the manual was unclear, contradicted itself, asked for something useless, or was missing what you needed"]}
```

`records` holds every record the manual asks the director to write at this step, each under the name the manual
gives it and filled as the manual describes. Add nothing the manual does not ask for, and leave out nothing it does.

If your session will not let you save that file, save the same JSON as one fenced json block in whatever file you
are allowed to write, and give that path.

Your final message: the path of the file, and your decision in three sentences.
