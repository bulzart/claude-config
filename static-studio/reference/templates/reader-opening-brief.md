# First impressions (blind)

{VIEWER}{STANCE}

Nothing below is finished: these are plans on paper for a narrated video whose pictures are still to be made. You get nothing
else, on purpose: read nothing else and change no file except the one you are asked to write. Answer as you would
act, not as a critic would write.
{SHELF}
## The opening

Below are {K} ways the SAME video could begin: about its first minute, as the words you would hear and what you would
see. Everything after it would be the same video. The labels are random.

For each one:
- what it makes you want to know or see next, in your own words ("nothing" is an answer);
- where, if anywhere, your attention would slip, and why;
- what you now think the video is, and what it will give you;
- whether it sounds like every other video of its kind, or like this one only.

Then: which one you would keep watching, and why; and what in the others you would not want to lose.

{HOUSE_RULES} List anything that breaks them in "flags".

Write your answer as JSON, and nothing else, to: {OUT}
{{
  "reviewer": "fresh reader",{SHELF_JSON}
  "openings": {{"A": {{"wants_to_know": "...", "slips_at": "... (or: nowhere)", "thinks_it_is": "...",
                      "like_every_other": "yes | partly | no, and why"}}{MORE_OPENINGS}}},
  "keep_watching": "<the label you would keep watching>",
  "why": "...",
  "keep_from_others": "...",
  "flags": []
}}
