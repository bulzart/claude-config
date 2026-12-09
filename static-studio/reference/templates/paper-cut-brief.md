# A video, on paper

{{VIEWER}}{{STANCE}}

The file `{{PAPER}}` is a whole YouTube video before it is made: its title, then {{STOPS}} stretches in order. Each
stretch says what is on the screen, what is heard under the voice, and the words the narrator speaks. Read it the way
you would watch it: once, from the top, at the pace of someone listening, without going back.

**At the end of each stretch, stop, and before you read on write down what was in your head.** Not a review: a
trace of what it was like.

Then, when it is over, answer the few questions about the whole. Be the viewer, not an editor: say what you wanted,
enjoyed and missed, as plainly as you would to a friend. Do not be polite.

Write one JSON object to `{{OUT}}`:

```json
{"stops": [{"stop": 1,
            "wondering": "what you want to know right now, in your own words; or 'nothing'",
            "got": "what this stretch gave you: a surprise, a laugh, a picture in your head, something understood; or 'nothing new'",
            "drift": "the sentence where your attention went elsewhere, if it did (its first words)",
            "lost": "anything you could not follow: a name, a number, a step"}],
 "to_a_friend": "how you would tell someone what this video was, in two sentences",
 "best_moment": {"stop": 5, "why": "..."},
 "would_skip": {"stop": 8, "why": "..."},
 "left_at": "the stop where you would have stopped watching, or 'stayed'",
 "why": "what made you leave, or what kept you",
 "wished_for": ["what you wanted and did not get: a thing shown, a question answered, a slower passage, a laugh, a person"],
 "title_delivered": "yes | partly | no",
 "title_why": "what the title made you expect, and whether you got it",
 "one_video": "its high point (the stop), and whether everything after it still belonged to the same video or a stretch felt like another video starting (which stop, and why)"}
```

One entry in `stops` for every stretch, in order; leave out `drift` and `lost` where there was none. Then stop. Read
no other file and write nothing else.
