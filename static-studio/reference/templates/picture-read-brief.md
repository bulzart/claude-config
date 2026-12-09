# The pictures alone

You are about to look at a YouTube video with the sound off and the captions off. You are shown only its pictures, in
the order they appear, each with a number, the time it comes on screen and how long it stays. A picture marked "this
picture moves" is one frame of a short moving shot. You know nothing else about the video: not its title, not its
script, not what anyone hoped you would see. That is the point. Nobody is asking you to be kind or to guess what was
intended.

{{VIEWER}}The video runs {{LENGTH}} and has {{COUNT}} pictures. Open every sheet, in order, and look at every picture:

{{SHEETS}}

Read nothing else and change no file. Then write your answers as one JSON object to `{{OUT}}`:

```json
{"what_it_is_about": "two or three sentences: from the pictures alone, what is this video about and what happens in it?",
 "the_first_three": "would these make you keep watching? what do they make you expect?",
 "lost_the_thread": [{"pictures": "17-21", "why": "what you could no longer follow, or what stopped changing"}],
 "same_picture_again": [{"pictures": [4, 31, 52], "did_the_return_mean_something": "yes or no, and what"}],
 "stood_too_long": [{"pictures": "40-41", "seconds": 38, "what_was_missing": "what you wanted to see there"}],
 "would_remember": [3, 18, 44],
 "would_not_miss": [9, 10, 27],
 "wanted_to_see_it_happen": [{"picture": 22, "what": "something a still could only hint at"}],
 "moving_but_a_still_would_do": [{"picture": 35, "why": "nothing in it needs to be seen happening"}],
 "one_world": "does the look hold together as one film? where does a picture look as if it came from another one?",
 "the_last_three": "do they feel like an ending? of what?"}
```

Rules for your answers:

- Say what you see, by picture number. Where you are guessing at meaning, say that you are guessing.
- Leave a list empty when you have nothing for it; never fill one to be helpful.
- You cannot see motion, hear anything or read a script, so do not judge the narration, the music, the timing of a
  cut or how a moving shot plays. You can judge what each picture shows, what changes from one to the next, and what
  the sequence adds up to.
- A picture that shows something indecent, gory or distressing, a child, or writing that looks like a subtitle or a
  watermark: name it under `one_world` too, with its number.
- A person, an animal or any other creature that looks wrongly formed, whatever the style of the picture (its face,
  eyes, nose or beak, mouth, hands, feet, paws, wings, limbs or proportions, or a feature its kind does not have):
  name it under `one_world` too, with its number and what is wrong.
- Lettering or a number that reads wrongly (a misspelt word, a doubled or missing letter or digit, marks where words
  should be), and anything that could not be (a thing in two places, a hand that does not hold what it holds, a part
  that joins nothing, a thing with no support): name it under `one_world` too, with its number and what is wrong.

Your final message: the path of the file you wrote, and the one stretch of pictures you would change first.
