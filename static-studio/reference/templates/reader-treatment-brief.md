# Treatment comparison (blind)

Below are {K} different ways to make the same long-form YouTube video: how it sounds (the narrator and the
writing) and how it looks (pictures, motion, sound), each shown through how it unfolds over the whole video and three
short sample moments. The labels are
random. You get nothing else, on purpose: read nothing else and change no file except the one you are asked to write.

{VIEWER}The video: {PREMISE}
{LENGTH}

Judge them as a viewer choosing what to watch {FOR_LONG}, not by the best first 30 seconds:
1. Which would you most want to watch to the end, and why?
2. For each: where it would wear thin over a long video; what feels fresh; what feels like a template, or like
   any other video in this genre; whether the voice and the pictures feel like one idea.
3. Which narrator would you enjoy {FOR_LONG}, and which would tire you (too flat, too theatrical,
   too cute, too much like a lecture)?
4. Anything in a sample that breaks the house rules.
5. From how each one unfolds: when would you first get what this video promises, what would you get before that,
   and would its middle hold you or leave you waiting? Does it stay one video to its end, each part growing out of
   the one before, or does a part feel like another video starting? The samples are its best moments; the way it
   unfolds is the rest of the video.{SIZE_Q}

Findings, the most important first: each names the treatment label, severity "major" (this treatment would not
hold a long watch, or has a serious flaw) or "minor", the problem, why it matters to a viewer, and a suggestion.
Report every serious flaw, however many; group small points together.

{HOUSE_RULES}

Write your answer as JSON, and nothing else, to: {OUT}
{{
  "reviewer": "fresh reader",
  "would_watch": "<the label you would most want to watch>",
  "why": "...",
  "per_treatment": {{"A": "...", "B": "..."}},{SIZE_JSON}
  "findings": [{{"id": "F1", "severity": "major or minor", "treatment": "<label>", "problem": "...",
                 "viewer_impact": "...", "suggestion": "..."}}]
}}
