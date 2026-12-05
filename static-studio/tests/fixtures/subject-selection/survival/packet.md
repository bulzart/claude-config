# Subject selection: survival and disaster preparedness

You are the director of a /create-video production, at one step only: choosing the subject of the next film.
Nothing is produced here and nothing is paid for. Do not open or change any run folder.

## Read first, in full

- `C:\Users\Bulzart\.claude\static-studio\reference\02-creative-editorial-engine.md`: from its start through the part "Turning the idea".
- `C:\Users\Bulzart\.claude\static-studio\reference\07-schemas-and-examples.md`: in "Creative direction", the `subject` example and the paragraph after it (the shapes of the records).

Work only from those two manuals and from what you read yourself today. They are your instructions for this step;
where they are unclear or you think they push you somewhere wrong, do what you judge best and say so at the end.

## The scope

The owner gave a niche and left the subject to the director. The niche: **"What would you do: survival and disaster preparedness"**: a viewer placed inside a long emergency (a blackout, a year of rain, a frozen city) and walked through each resource problem with the right move and the wrong one. Its viewers come for a rehearsed sense of what it would take, a usable ordered checklist, and the pleasure of being told the unwelcome truth plainly. Films here run about 13 to 23 minutes, narrated, with pictures made for the film.

The niche's reference videos (the owner chose them as models of what this audience watches):

- V008: "How To Survive When The Grid Goes Down" by Galactic Highway — https://www.youtube.com/watch?v=rYqndDrxTpg
- V015: "Absolute Zero: 100 Hours Survival in a Frozen City" by Headlamp Guy — https://www.youtube.com/watch?v=oxj91T7Li34
- V023: "How to Survive When It Rains for 1 Year" by Mr. DoomStick — https://www.youtube.com/watch?v=CQPdTavLD8o
- V006: "Your Life at Every Level of Building a Cabin in the Middle of Nowhere" by Curious POV Guy — https://www.youtube.com/watch?v=E16DWKPiTAs

## The leads on the table

These came back from the search. The material side of each has been researched already and is given as it stands:
take it as stated and do not re-research the facts.

Four scouts searched apart and returned thirteen leads. Their files, exactly as they came back, are in `C:\Users\Bulzart\AppData\Local\Temp\claude\s\130379815647\scratchpad\exercises\survival\scouts` (`scout-a1.json` to `scout-a4.json`): read all four. Some leads overlap; treat overlapping ones as one lead and say so. Note what each scout says about whether it reached YouTube.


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

Save one JSON file at `C:\Users\Bulzart\AppData\Local\Temp\claude\s\130379815647\scratchpad\exercises\survival\record.json`:

```json
{"slate": "survival", "read_on": "2026-12-05",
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
