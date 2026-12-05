# Subject selection: money, explained

You are the director of a /create-video production, at one step only: choosing the subject of the next film.
Nothing is produced here and nothing is paid for. Do not open or change any run folder.

## Read first, in full

- `C:\Users\Bulzart\AppData\Local\Temp\claude\s\130379815647\scratchpad\old-manuals\02-creative-editorial-engine.md`: from its start through the part "Turning the idea".
- `C:\Users\Bulzart\AppData\Local\Temp\claude\s\130379815647\scratchpad\old-manuals\07-schemas-and-examples.md`: in "Creative direction", the `subject` example and the paragraph after it (the shapes of the records).

Work only from those two manuals and from what you read yourself today. They are your instructions for this step;
where they are unclear or you think they push you somewhere wrong, do what you judge best and say so at the end.

## The scope

The owner gave a niche and left the subject to the director. The niche: **"Money, explained: how it works, what it cannot buy and what to do with it"**: personal and public finance made followable through a worked example, an allegory or a thought experiment, ending in a rule or a limit. Its viewers come for a mental model that removes the fog and a rule to take away. Films here run about 9 to 20 minutes, narrated, with pictures and drawings made for the film.

The niche's reference videos (the owner chose them as models of what this audience watches):

- V003: "Who Does America Owe $40 Trillion? (Explained Like You're 5)" by Billionaire Files — https://www.youtube.com/watch?v=Cl-YwPVl4EM
- V025: "POV: You Have $1 Trillion (But Only 7 Days To Spend It)" by My Chaotic Stories — https://www.youtube.com/watch?v=dwSfdH1K7Zk
- V030: "Renting Vs Buying a Home After 60 — The Real Math" by Retiree Math — https://www.youtube.com/watch?v=Da32w7-F9LY
- V036: "8 Wealth Rules Nobody Teaches You | Niccolo Machiavelli" by The Unaverage Life — https://www.youtube.com/watch?v=nAqUR9IU2Y0
- V016: "You Started With 10 Chickens. 15 Years Later, You Were a Billionaire" by Highfinance View — https://www.youtube.com/watch?v=Yq7RxVaxabU

## The leads on the table

These came back from the search. The material side of each has been researched already and is given as it stands:
take it as stated and do not re-research the facts.

**W1. What is inflation? Explained simply**
Material: the standard account (more money chasing the same goods, the price index and its basket, why central banks aim for about two percent), from textbooks and central-bank explainers. Runs 9 to 11 minutes.

**W2. Seven money habits of wealthy people**
Material: seven habits (pay yourself first, automate saving, avoid lifestyle creep, track spending and three more) drawn from two bestselling personal-finance books. Runs 9 to 10 minutes.

**W3. How the world's banks are moving to a new payment message format (ISO 20022)**
Material: what the old message format carried, what the new one adds (structured data fields), the migration timetable, from the standard body's documents and two bank white papers. Accurate and well sourced. Runs 10 to 12 minutes.

**W4. Why saving money matters**
Material: the case for an emergency fund and for starting early, with survey figures on how many households could not cover an unexpected bill. Runs 9 minutes.

**W5. Compound interest explained with rice on a chessboard**
Material: the old story of the grains doubling on each square, then the same curve for savings at seven percent over forty years, and the rule of 72. Runs 9 to 10 minutes.


## Your work

Do what the manual asks of the director at this step, for this pool, and record the outcome, whatever it is.
You decide how many of the leads deserve a full look; say which you weighed fully and which lightly.

## Tools and limits

- The browser tools (names starting `mcp__Claude_Browser__`). Call `tabs_create` first and pass your own `tabId` on
  every call: other people are using the same browser, so never act on a tab you did not create. A YouTube results
  page is `https://www.youtube.com/results?search_query=your+words`; read pages with `get_page_text`. Reach a
  channel's list of videos through the channel link on a watch page, never a guessed address.
- About 30 page reads at most: spend them where they change the decision.
- Decline any cookie banner. If a page asks you to sign in or shows a robot check, stop using that page and say so;
  do not try to get around it. No downloads, no paid tools, no other agents.
- Web search and web fetch are allowed for pages other than YouTube.

## What you return

Save one JSON file at `C:\Users\Bulzart\AppData\Local\Temp\claude\s\130379815647\scratchpad\exercises\money-before\record.json`:

```json
{"slate": "money-before", "read_on": "2026-12-05",
 "references": [/* what you read of each reference's public standing, in the shape the manual gives, or why not */],
 "audience_reading": "what this audience has really chosen, passed over and not been offered, as far as you read it",
 "candidates": [/* every lead: its id and subject, how fully you weighed it, and for those you weighed, the records the manual asks for */],
 "selection": null /* or the choice, in the shape the manual gives */,
 "turned_down": [/* what you turned down or set aside, each with its own reason */],
 "next_search": "only if no lead was chosen: where you would look next, and the first leads you would check",
 "decision_in_plain_words": "five sentences at most: what you decided and the evidence that decided it",
 "manual_notes": ["where the manual was unclear, contradicted itself, asked for something useless, or was missing what you needed"]}
```

Your final message: the path of the file, and your decision in three sentences.
