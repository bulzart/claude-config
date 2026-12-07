# Three drawn pieces kept as they were rendered

Made on 2026-12-06 with `director_kit` and `draw_tool` on a copy of a film's records, each timed to the spoken
words of that film's own narration. Kept so the engine keeps drawing what a real production asked of it
(`test_draw_tool_vector.KeptPiecesTests` reads them).

- `A.json`: a drawn scene with no generated image. Four bars rise on their spoken numbers, a load comes down,
  the weakest snaps, a stronger one takes its place and the next weakest snaps. Group wipes, keys round a pivot,
  a pulse.
- `B.json`: a reference drawing of a real product built stroke by stroke, with a simplified cutaway beside it:
  layers drawn one at a time with a counter, a shock that dies in them. Shapes with fills, a counter, keys.
- `C.json`: the same reference drawing laid sharp over a painted still, in place of what the image model painted.
  One `image` element with a crop, a soft shadow and keys.
- `reference-drawings/R01.json`, `R01-cut.png`: the reference drawing itself and the cut-out `C.json` places.
- `A-sheet.jpg`, `B-sheet.jpg`, `C-sheet.jpg`: eight frames of each rendered film, to look at.

The lettering on the product is the film's own plain lettering, not the maker's letterforms; nothing here was
downloaded.
