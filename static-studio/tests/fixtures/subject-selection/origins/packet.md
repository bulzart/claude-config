# Subject selection: where an ordinary thing came from

You are the director of a /create-video production, at one step only: choosing the subject of the next film.
Nothing is produced here and nothing is paid for. Do not open or change any run folder.

## Read first, in full

- `C:\Users\Bulzart\.claude\static-studio\reference\02-creative-editorial-engine.md`: from its start through the part "Turning the idea".
- `C:\Users\Bulzart\.claude\static-studio\reference\07-schemas-and-examples.md`: in "Creative direction", the `subject` example and the paragraph after it (the shapes of the records).

Work only from those two manuals and from what you read yourself today. They are your instructions for this step;
where they are unclear or you think they push you somewhere wrong, do what you judge best and say so at the end.

## The scope

The owner gave a niche and left the subject to the director. The niche: **"Where an ordinary thing came from"**: a light, friendly explanation of the deep-time origin of something every viewer has or meets, reaching one mechanism they can retell, by way of small and strange pieces of evidence that show how anyone knows. It stops being this niche when it becomes recorded history told for its own sake, or advice the viewer is meant to act on. Films here run about 8 to 13 minutes, narrated, with pictures made for the film.

The niche's reference videos (the owner chose them as models of what this audience watches):

- V021: "Why do Humans Have Different Skin Colors" by Joe — https://www.youtube.com/watch?v=os0KUojqFXo
- V029: "Why Did Humans Start Wearing Clothes" by Relic Explains — https://www.youtube.com/watch?v=H_j0YTL_hwM
- V033: "What If You Woke Up 20,000 Years Ago" by The Hidden Why — https://www.youtube.com/watch?v=myAGmeMR_vQ
- V035: "How Humans Accidentally Created Dogs" by The Thought Vortex — https://www.youtube.com/watch?v=UHmfCIZCPjk

## The leads on the table

These came back from the search. The material side of each has been researched already and is given as it stands:
take it as stated and do not re-research the facts.

**K1. The potato is half tomato: one cross, about nine million years ago, between a tomato-line plant and a look-alike that makes no tubers**
Material: a 2025 genome study (read at the source) found that the potato lineage began as a hybrid of a tomato-line ancestor and a plant called Etuberosum; neither parent makes tubers, and the tuber needed one gene from each side. A gardener can see the potato's own small green tomato-like fruit. The cross has not been repeated in a lab. Runs 9 to 12 minutes when told well; nearly all of it can be shown with plants and soil.

**K2. Why no two city pigeons look alike: the street pigeon is a domestic animal that got out**
Material: wild animals of one kind look alike and street pigeons do not, because they descend from escaped domestic breeds (dovecotes, messengers, fanciers); the truly wild rock dove survives on a few Scottish islands. Well sourced. Runs 10 to 13 minutes.

**K3. Why every kitchen has the same fly: the fruit fly followed one African fruit into caves**
Material: the most studied animal on Earth had no known wild home until a 2018 study found it living on marula fruit in Zimbabwe, beside caves with old marula stones; the step from cave to kitchen is the authors' own hypothesis. Runs 8 to 10 minutes.

**K4. Ten everyday things with origins you would never guess**
Material: ten short, well documented origin stories (the fork, the zip, the sandwich, the teabag, the paper clip and five more), about a minute each, from standard popular histories. Runs 10 to 12 minutes.

**K5. Where bread came from: from the first wild grain to the supermarket loaf**
Material: a chronological overview (wild grains, the first flatbreads about 14,000 years ago at a site in Jordan, leavening, mills, the sliced loaf of 1928), from encyclopedias and two museum pages. Runs 12 to 15 minutes.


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

Save one JSON file at `C:\Users\Bulzart\AppData\Local\Temp\claude\s\130379815647\scratchpad\exercises\origins\record.json`:

```json
{"slate": "origins", "read_on": "2026-12-05",
 "records": {},
 "decision_in_plain_words": "five sentences at most: what you decided and what decided it",
 "manual_notes": ["where the manual was unclear, contradicted itself, asked for something useless, or was missing what you needed"]}
```

`records` holds every record the manual asks the director to write at this step, each under the name the manual
gives it and filled as the manual describes. Add nothing the manual does not ask for, and leave out nothing it does.

If your session will not let you save that file, save the same JSON as one fenced json block in whatever file you
are allowed to write, and give that path.

Your final message: the path of the file, and your decision in three sentences.
