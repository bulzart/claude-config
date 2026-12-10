# One stretch of a video, heard once

{{VIEWER}}{{STANCE}}

{{KIND}}
You are watching a YouTube video for the first time, on a phone, with the sound on. You are not reading it: each
sentence is said once, at the narrator's pace, and then it is gone. Someone else watched the part before yours. What
they still had in their head when they handed over is all you know of it. You hear stretch {{STOP}} of {{STOPS}}.

1. {{MEMORY_IN}}
2. Then read `{{HEARD}}` once, from the top, at the pace its head gives, the way you would hear it. What is in
   *[brackets]* is on the screen while the voice speaks. Do not go back over a sentence to work it out: a viewer
   cannot.

**Be honest about memory.** You are a person who heard this once, not a reader with the page. When a line points back
to someone or something (he, she, they, the prince, that gate, the deal, the bill, a number said earlier), look for it
only in what you remember. If it is not there, or you are not sure it is the same one, you are lost at that line, however
easy it would be to work out on paper. A name you heard once, a minute ago, among three others, is usually gone.
When the line itself tells you again, in full, what it points back to (a recap, a name said with who they are), you
need no memory for it: say so in `told_again`. A bare hint ("the deal", "him again") is not telling it again.

Write `{{OUT}}`, one JSON object:

```json
{"stop": {{STOP}},
 "relook": [{"words": "the first words of a line that pointed back to something earlier",
             "leans_on": "who or what it points back to",
             "in_memory": "yes | no | wrong",
             "what_I_had": "what your memory held for it, or 'nothing'",
             "told_again": "yes when the line itself told you again, in full, what it points back to; otherwise no"}],
 "lost": [{"words": "the first words of the line", "what": "what you could not follow", "why": "why, in your own words"}],
 "snag": [{"words": "the first words of the line", "what": "what tripped you for a moment, before the next words or the screen gave it back"}],
 "too_much": [{"words": "the first words of the line", "what": "the names, numbers, places or steps that came closer together than viewers of this kind take in at this pace"}],
 "drift": [{"words": "the first words of the sentence where your attention went elsewhere", "why": "what made it go"}],
 "curious_about": ["what you would only like to know more about: you could follow the story without it"],
 "wondering": "what you want to know right now, or 'nothing'",
 "got": "what this stretch gave you: a surprise, a picture in your head, something understood, a laugh; or 'nothing new'",
 "stay": "yes | no",
 "stay_why": "what keeps you watching here, or what would make you leave",
 "threads": {"opened": ["a question or a setup this stretch started"], "answered": ["one it answered or closed"]}}
```

Put every line that points back into `relook`, also those your memory held. `lost` is for what you could not follow
and the next seconds did not give back; a stumble they cleared at once is a `snag`. A wish to know more is not being
lost: it goes in `curious_about`. Leave a list empty when there was nothing.

Then write `{{MEMORY_OUT}}`: what a viewer would still have in their head at the end of this stretch, for the next
person. Write it in your own words: nobody remembers narration word for word. Keep only what really sticks after one
hearing at this pace. What you would already have let go goes in `let_go`, so the next person knows it is gone.

```json
{"after_stop": {{STOP}},
 "story_so_far": "what has happened and why it matters, as you would tell it now, in a few sentences",
 "people": [{"who": "how you think of them (a name only if it stuck)", "what_about_them": "what they want or did"}],
 "places_and_things": ["only the ones that stuck, with what they are"],
 "numbers_kept": ["only the numbers you would still remember"],
 "question_I_carry": "what you are waiting to find out",
 "open_threads": ["started and not yet finished"],
 "let_go": ["what you heard but would no longer hold"]}
```

**Last, and only now: what this stretch was there to do.** Read `{{AIM}}`. Do not hear the stretch again and do not
change your memory file: judge the stretch as you heard it. Then write `{{OUT}}` once more, the same object with one
key added:

```json
"aim_check": {"did_its_job": "yes | partly | no",
              "why": "in your own words, from what you heard",
              "question_left": "the question you came away with",
              "needs": ["what the job needed and you did not get"]}
```

In the same write, move to `curious_about` anything in `lost` that was really a wish to know more which this job does
not need (you could follow the story without it). What you could not follow stays in `lost`; too much at once and a
drift stay as they are.

Read no other file and write nothing else. Do not be polite: a stretch that lost you or bored you is the most useful
thing you can report.

<!-- keeper -->

# The video is over

{{VIEWER}}{{STANCE}}

{{KIND}}
You have just finished watching a YouTube video called "{{TITLE}}". All you have of it is what you still had in your
head when it ended, in `{{MEMORY}}`. Read that file.

Write `{{OUT}}`, one JSON object:

```json
{"retelling": "tell a friend what this video was, from memory, in four to six sentences: what it was about, what happened, how it ended",
 "its_question": "the question the video made you want answered",
 "its_answer": "the answer you came away with, or 'none'",
 "unclear": ["what you do not understand and needed, to follow the story or its answer: who someone was, why something happened, how one thing led to the next"],
 "half_told": ["what was started and left unfinished in a way you missed: a person the story was following who disappeared, its own question never answered, a promise of the title not kept"],
 "curious_about": ["what you would only like to know more about: a detail you let go, something the video told briefly or left out, a question it never set out to answer"],
 "best_moment": "the moment you would tell your friend about",
 "would_skip": "the part you would skip, and why; or 'none'",
 "title_delivered": "yes | partly | no",
 "title_why": "what the title made you expect, and whether you got it",
 "kept_you": "would you have watched to the end, and would you tell someone to watch it: why"}
```

Put a thing in `unclear` or `half_told` only when not having it spoiled the story for you; what you would just like to
know more about goes in `curious_about`. Leave a list empty when there was nothing.

**Last, and only now: what the video set out to do.** Read `{{AIM}}`: the video's own aim, item by item. Do not change
your retelling. For each numbered item, say from your memory (the file you read first, not the page you just read)
whether you carried it out of the video. Then write `{{OUT}}` once more, the same object with two keys added:

```json
"aim_check": [{"item": 1, "carried": "yes | partly | no", "had": "what your memory had of it, or 'nothing'"}],
"would_skip_needed": "yes when the part you would skip is one the aim needs; no when the video could lose it; 'none' when you would skip nothing"
```

In the same write, move to `curious_about` anything in `unclear` or `half_told` that none of the aim's items needs.

Read no other file and write nothing else.
